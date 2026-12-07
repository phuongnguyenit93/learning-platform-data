# Khóa chính và quy tắc schema của table trong InfluxDB 3

> **Chương:** Mô hình dữ liệu  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** InfluxDB 3 Core, có chỉ rõ khác biệt với InfluxDB 3 Enterprise khi cần. Nội dung tập trung vào table, khóa chính, cột tag/field/time, quy tắc schema và tác động tới ingest, truy vấn, giám sát, IoT, phân tích sự kiện.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Giải thích vì sao khóa định danh một điểm trong InfluxDB 3 là **table + tập tag + timestamp**, và vì sao **field không thuộc khóa**.
2. Chọn tag, field và kiểu dữ liệu cho metrics, cảm biến và sự kiện; dự đoán hành vi khi thiếu cột hoặc ghi trùng khóa.
3. Hiểu **schema-on-write** ở InfluxDB 3 Core, thứ tự tag khi tạo bảng, giới hạn số cột, các lỗi schema và cách xử lý thay đổi cấu trúc.
4. Tạo bảng chủ động bằng CLI hoặc để server sinh bảng khi ghi, kiểm tra cấu trúc bằng SQL và đọc dữ liệu mà không nhầm cú pháp của InfluxDB 1.x/2.x.
5. Nhận biết chỗ nào cần chuẩn hóa dữ liệu trước Telegraf/gateway, retention và alerting để hệ thống hoạt động ổn định.

## 2. Đặt InfluxDB 3 trong bối cảnh mô hình dữ liệu

InfluxDB 3 là cơ sở dữ liệu chuỗi thời gian: thông tin cốt lõi của một phép đo là **điều gì được đo, đo tại đối tượng nào và đo lúc nào**. Cấu trúc logic cơ bản:

```mermaid
flowchart TB
    DB["Database: telemetry_lab"]
    T1["Table: sensor_readings"]
    T2["Table: service_metrics"]
    DB --> T1
    DB --> T2
    T1 --> K["Khóa: các cột tag + time"]
    T1 --> F["Field: temperature_c, pressure_bar, online"]
    T1 --> TM["time: timestamp UTC"]
```

| Thành phần | Cách hiểu trong InfluxDB 3 | Ví dụ |
| --- | --- | --- |
| `database` | Không gian tổ chức dữ liệu, gần với `bucket` của InfluxDB 2.x | `telemetry_lab` |
| `table` | Nhóm quan sát cùng cấu trúc; tương đương ý niệm `measurement` của 1.x/2.x | `sensor_readings` |
| `tag` | Cột nhãn/định danh ngữ cảnh, giá trị **chuỗi**; là thành phần của khóa chính | `site=hn01`, `device_id=pump07` |
| `field` | Cột giá trị đo/trạng thái để tính toán; có kiểu dữ liệu | `temperature_c=38.4`, `online=true` |
| `time` | Cột thời gian bắt buộc, được lưu/biểu diễn theo thời gian Unix UTC với độ chính xác tới nano giây | `1735689600000000000` ns = 2025-01-01 00:00:00 UTC |

InfluxDB 3 dùng các cột để biểu diễn cả tag và field. Một hàng có thể không có giá trị ở một số cột, nên dữ liệu nhìn như bảng SQL; tuy vậy, **quy tắc nhận diện điểm** và cách tiến hóa schema chịu ảnh hưởng trực tiếp từ line protocol, khác với bảng quan hệ có `PRIMARY KEY` do người dùng khai báo trong DDL SQL.

Ví dụ một điểm:

```text
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600000000000
```

Đọc từ trái sang phải: `sensor_readings` là table; `site` và `device_id` là **tag**; ba giá trị sau khoảng trắng đầu tiên là **field**; số nguyên sau khoảng trắng thứ hai là **timestamp**. Định dạng tổng quát:

```text
<table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Line protocol yêu cầu ít nhất **một field** trên điểm; tag và timestamp trong payload là tùy chọn. Nếu bỏ timestamp, máy chủ gắn thời gian tại thời điểm ghi; với IoT cần xác định chính xác thời gian cảm biến đo thì nên gửi timestamp từ gateway/thiết bị. Với điểm có thời gian theo giây hoặc mili giây, luôn chỉ rõ `precision` khi ghi để tránh hiểu sai đơn vị.

## 3. Khóa chính của một điểm là gì?

**Trong phạm vi một table, khóa chính được tạo từ tập tag và timestamp**. Nói đầy đủ về danh tính điểm, cần biết cả **tên table**:

```text
Danh tính điểm = (table, tag set, timestamp)

Ví dụ trong sensor_readings:
PK = (site="hn01", device_id="pump07", time=1735689600000000000)
```

- Các **tag key và tag value** là thành phần khóa; tag không có giá trị (null/không hiện diện) không nằm trong tag set của hàng đó.
- **`time` không được null**, là phần thời gian trong khóa.
- **Field không tạo ra điểm mới** nếu tag và timestamp giữ nguyên. `temperature_c`, `pressure_bar`, `online`, `event_id` dưới dạng field đều là nội dung của hàng.
- Hai hàng có cùng time nhưng **khác tag** là hai điểm khác nhau; hai hàng khác time nhưng cùng tag cũng là hai điểm khác nhau.
- Trong InfluxDB 3, tập tag có **thứ tự cột** để sắp xếp dữ liệu vật lý; một lần ghi với thứ tự cột khác không phải một cách để “đổi” danh tính logic của cùng tập tag.

Xét dữ liệu minh họa:

```text
# A: pump07 tại thời điểm T
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4 1735689600000000000
# B: pump08, cùng thời điểm T -> khóa khác A
sensor_readings,site=hn01,device_id=pump08 temperature_c=32.1 1735689600000000000
# C: pump07, thời điểm T+5s -> khóa khác A
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.9 1735689605000000000
```

| Điểm | Table | Tag `site` | Tag `device_id` | Time | Có cùng khóa với A? |
| --- | --- | --- | --- | --- | --- |
| A | `sensor_readings` | `hn01` | `pump07` | `T` | Có (chính nó) |
| B | `sensor_readings` | `hn01` | `pump08` | `T` | Không: khác `device_id` |
| C | `sensor_readings` | `hn01` | `pump07` | `T+5s` | Không: khác `time` |
| D | `device_events` | `hn01` | `pump07` | `T` | Không: khác **table** |

**Hệ quả cho giám sát/IoT:** nếu gateway làm tròn thời gian tới giây, hai mẫu của một thiết bị trong cùng giây có thể có **cùng khóa**. Độ chính xác của timestamp là quyết định về danh tính, không đơn thuần là cách định dạng ngày giờ.

### 3.1. Ghi trùng khóa: không dùng như UPDATE

Hai lần ghi sau có cùng table, tag set và timestamp, dù field `temperature_c` khác nhau:

```text
# Phản ví dụ, không dùng để quản lý trạng thái mới nhất
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4 1735689600000000000
sensor_readings,site=hn01,device_id=pump07 temperature_c=99.9,attempt=2i 1735689600000000000
```

InfluxDB có cơ chế xử lý điểm trùng khóa và hợp nhất tập field, nhưng **không nên dựa vào việc ghi lại cùng khóa để bảo đảm giá trị mới nhất thắng**. Tài liệu InfluxDB 3 Core cảnh báo kết quả ghi đè có thể phụ thuộc phiên bản và thời điểm flush/compaction; những thay đổi ở các bản phát hành gần đây không biến ghi trùng thành cơ chế cập nhật trạng thái có bảo đảm giao dịch như `UPDATE` trong RDBMS. Field mới `attempt` cũng **không** làm khóa khác đi.

Muốn theo dõi trạng thái thiết bị theo thời gian, hãy ghi **điểm mới với timestamp mới**:

```text
device_status,device_id=pump07 status="running" 1735689600000000000
device_status,device_id=pump07 status="stopped" 1735689660000000000
```

Rồi truy vấn lần quan sát gần nhất:

```sql
SELECT time, device_id, status
FROM device_status
WHERE device_id = 'pump07'
ORDER BY time DESC
LIMIT 1;
```

Đối với audit/event sourcing, cần cân nhắc thêm kho sự kiện nguồn và quy tắc idempotency: InfluxDB không tự cung cấp “mỗi event_id là một khóa duy nhất” nếu `event_id` chỉ là field.

## 4. Quy tắc schema của table

### 4.1. Ba loại cột và kiểu dữ liệu

| Vai trò | Kiểu dữ liệu trong InfluxDB 3 | Giá trị line protocol hợp lệ | Ghi chú |
| --- | --- | --- | --- |
| Tag | Chuỗi được mã hóa kiểu dictionary | `site=hn01`, `device_id=pump07` | Dùng cho nhãn/định danh; không thêm dấu nháy kép kiểu field |
| Field float | `float64` | `temperature_c=38.4` hoặc `temperature_c=38` | Số không có hậu tố `i`/`u` được hiểu là float |
| Field signed integer | `int64` | `error_count=3i` | Hậu tố `i` phân biệt với float |
| Field unsigned integer | `uint64` | `packet_count=3u` | Hậu tố `u`, không chứa số âm |
| Field Boolean | `bool` | `online=true` | `"true"` là **chuỗi**, khác `true` |
| Field chuỗi | `utf8` | `status="running"` | String field cần dấu nháy kép |
| Time | Timestamp, độ chính xác tới nano giây | `1735689600000000000` | Cột `time` không null |

Mỗi table có đúng một tên cột `time` dành cho timestamp. Không dùng cùng tên cho một tag và một field trong table. Ví dụ `site` từng được tạo là tag thì không gửi `site="hn01"` dưới dạng field trong các lần ghi sau: vai trò cột không tương thích, dẫn tới lỗi schema. Tương tự, khi `temperature_c` đã là `float64`, không đổi thành `"38.4"` (string) hoặc `38i` (integer) trong cùng cột; hãy **chuẩn hóa kiểu trước khi ghi** hoặc dùng tên cột/table mới theo kế hoạch migration.

**Lưu ý về null:** tại lớp truy vấn, các cột field/tag có thể hiển thị `NULL` trên những hàng không mang giá trị tương ứng. Line protocol không có cú pháp ghi field `null` như một kiểu giá trị; một điểm vẫn phải có ít nhất một field thực. Tag không có giá trị không đóng góp vào tag set của khóa hàng đó.

### 4.2. Schema-on-write trong InfluxDB 3 Core

Với **InfluxDB 3 Core**, database sử dụng chế độ schema **`implicit`**: server tự tạo table và cột khi nhận line protocol hợp lệ lần đầu. Đây là **schema-on-write**, tức cột được nhận diện và gắn kiểu tại thời điểm ghi; không phải schema-free để cùng tên cột có thể tự do mang mọi kiểu.

Ví dụ ghi đầu tiên vào một table chưa tồn tại:

```text
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4,online=true 1735689600000000000
```

Server tạo table `sensor_readings` với các cột `time`, `site`, `device_id`, `temperature_c`, `online`. Kiểu của `temperature_c` là float, `online` là bool. Ghi tiếp một field mới `pressure_bar` cùng kiểu nhất quán có thể làm schema mở rộng; các hàng cũ sẽ không có giá trị cho field mới (hiển thị `NULL`).

**Chế độ `explicit`:** từ nhánh InfluxDB 3.12, **Enterprise** hỗ trợ bắt buộc khai báo table/cột trước, và từ chối ghi tới cột chưa khai báo. Tài liệu hiện hành của **Core** ghi rõ Core **chỉ dùng `implicit`**; lệnh tạo database Core với `--schema-mode explicit` bị từ chối. Đừng lấy ví dụ “explicit schema mode” của Enterprise rồi áp cho Core. Kể cả khi dùng `implicit`, vẫn nên chủ động xác định schema đầu vào để tránh các tiến hóa ngoài ý muốn.

### 4.3. Thứ tự tag trong khóa và tác động tới hiệu năng

Trong InfluxDB 3, các **tag nằm trong khóa chính có thứ tự** phục vụ sắp xếp dữ liệu ở tầng lưu trữ Parquet. Thứ tự đó được định hình khi table được tạo hoặc có lần ghi đầu tiên. Tài liệu khuyến nghị đặt tag **thường xuyên lọc ở điều kiện truy vấn** lên trước; tag thêm về sau được gắn vào cuối thứ tự cột tag và không thể đơn giản sắp xếp lại bảng cũ bằng cách đổi thứ tự ở một payload tiếp theo.

Giả sử phần lớn dashboard hỏi “Thiết bị nào ở site Hà Nội bị nóng?”; cấu trúc đầu tiên nên cân nhắc:

```text
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4 1735689600000000000
                 ^^^^^^^ ^^^^^^^^^^^^^^^^^
                 lọc site, sau đó định danh thiết bị
```

Nếu ứng dụng hầu như luôn đọc một thiết bị riêng lẻ và ít lọc theo site, thứ tự `device_id` trước `site` có thể hợp lý hơn. Không có một thứ tự đúng cho mọi hệ thống; phải dựa vào workload thực, xem xét việc một số tag mới xuất hiện muộn và số tag tham gia khóa. **Thứ tự cột vật lý phục vụ tối ưu truy vấn**; khi đọc kết quả SQL, luôn dùng `ORDER BY` nếu cần bảo đảm thứ tự hàng hiển thị.

### 4.4. Giới hạn và tính nhất quán của schema

Theo tài liệu hiện hành, **InfluxDB 3 Core giới hạn 500 cột mỗi table**, bao gồm **1 cột `time`** và tối đa **499 cột tag + field**. Ghi làm vượt giới hạn sẽ lỗi. Hạn mức khác của Enterprise hoặc phiên bản khác cần kiểm tra tài liệu riêng; 500 là giá trị áp dụng cho **Core** trong bài này.

Các quy tắc nên kiểm tra trước khi bật collector:

1. **Một tên cột, một vai trò:** không dùng tên `status` khi thì tag, khi thì field; không tái sử dụng `time` cho dữ liệu khác.
2. **Một tên field, một kiểu nhất quán:** `latency_ms=13.2` và `latency_ms="13.2"` không tương thích; số nguyên có `i`, unsigned có `u`.
3. **Tên đơn giản, nhất quán:** khuyến nghị chữ ASCII, số, `_` hoặc `-`, bắt đầu bằng chữ/số; tên có phân biệt hoa thường. Tên lạ/đặc biệt có thể yêu cầu escape trong line protocol hoặc dấu nháy kép khi truy vấn SQL.
4. **Không tạo table quá rộng:** nhiều metric độc lập thành hàng trăm cột làm tăng chi phí lưu/truy vấn và dễ vượt hạn mức.
5. **Hạn chế schema thưa (sparse):** các hàng của một table nên mang những tập tag/field tương đối giống nhau; dữ liệu không liên quan thì cân nhắc tách table.
6. **Chọn tag có mục đích:** InfluxDB 3 có cơ chế xử lý cardinality tốt hơn InfluxDB 1.x/2.x, nhưng thêm quá nhiều tag vẫn làm khóa dài, tăng công việc sắp xếp và phức tạp truy vấn.

## 5. Schema tiến hóa ra sao khi dữ liệu được ghi liên tục?

| Tình huống | Ở Core với schema `implicit` | Hướng xử lý |
| --- | --- | --- |
| Table chưa tồn tại | Có thể được tự tạo bởi lần ghi line protocol đầu tiên | Thống nhất tên và tag/field trước lần ghi đầu |
| Ghi thêm field mới | Schema có thể mở rộng; các hàng cũ có `NULL` tại cột mới | Rà soát rollout; tránh hàng chục field tùy ý |
| Ghi thêm tag mới | Có thể thêm cột tag, thường ở cuối thứ tự tag đã được định hình | Xem lại tác động của khóa và ý nghĩa hàng cũ thiếu tag |
| Ghi thiếu một field đã biết | Hàng có giá trị `NULL` ở field đó | Đừng tự hiểu `NULL = 0` |
| Ghi field cùng tên nhưng khác kiểu | Gặp lỗi type conflict/schema | Chuẩn hóa kiểu hoặc tách cột/table khi cần migration |
| Đổi cột đã là tag thành field (hoặc ngược lại) | Gặp xung đột vai trò/cột | Thiết kế cột/table mới; chuyển dữ liệu có kế hoạch |
| Tên trùng giữa tag và field | Lỗi column conflict | Đặt tên phân biệt |
| Vượt 500 cột/table ở Core | Ghi thất bại | Tách table hoặc điều chỉnh mô hình dữ liệu |
| Ghi table/cột chưa khai báo ở Enterprise `explicit` | Bị từ chối | Khai báo trước bằng CLI/API rồi mới ingest |

Việc bổ sung cột bằng lệnh `influxdb3 update table --tags ... --fields ...` đã được tài liệu release notes ghi nhận trong nhánh **3.12+**; thao tác này **chỉ thêm cột**, không chuyển kiểu cột đang có. Trên bản Core cũ hơn, cách an toàn là để schema-on-write tự bổ sung cột hợp lệ và kiểm tra hướng dẫn đúng phiên bản. Không dựa vào SQL `ALTER TABLE` kiểu PostgreSQL để “đổi tag thành field” tại chỗ.

### 5.1. Tác hại của table quá thưa

Nếu một table `device_readings` chứa hai loại bản tin không đồng nhất:

```text
device_readings,site=hn01,device_id=pump07 temperature_c=38.4,pressure_bar=2.1 1735689600000000000
device_readings,site=hn01,device_id=door03 door_open=true,battery_pct=80i 1735689605000000000
```

thì hàng máy bơm thiếu `door_open`, `battery_pct`, còn hàng cửa không có `temperature_c`, `pressure_bar`. SQL vẫn truy vấn được nhưng nhiều ô `NULL`, query phức tạp và khó thống nhất ý nghĩa. Thường nên tách thành `pump_telemetry` và `door_state` hoặc chuẩn hóa theo một cấu trúc chung có chủ đích.

Thêm một tình huống: thiết bị báo nhiệt độ lúc `T` và áp suất lúc `T+1ms`. Vì timestamp khác, đó là **hai hàng**, không phải tự động một hàng có đủ hai field. Nếu hai phép đo thực sự cùng thời điểm và cùng thiết bị, hãy gom chúng vào một điểm với cùng timestamp trước khi gửi; đừng “ép” hai lần ghi độc lập vào cùng khóa để mô phỏng cập nhật.

## 6. Thiết kế khóa cho metrics, IoT và sự kiện

| Kịch bản | Table | Tag gợi ý | Field gợi ý | Điểm cần suy nghĩ |
| --- | --- | --- | --- | --- |
| Giám sát dịch vụ | `service_metrics` | `service`, `region`, `instance` | `latency_ms`, `error_count`, `cpu_pct` | Dùng timestamp thời điểm lấy mẫu; counter phải xử lý reset |
| Thiết bị IoT | `sensor_readings` | `site`, `device_id` | `temperature_c`, `pressure_bar`, `online` | Mỗi thiết bị + thời điểm là một điểm; tránh làm tròn timestamp quá thô |
| Phân tích sự kiện | `payment_events` | `service`, `result`, `region` | `duration_ms`, `amount`, `event_id` | `event_id` là field sẽ **không** bảo đảm duy nhất; có thể cần khóa/luồng dedup riêng |
| Phát hiện mất dữ liệu | `device_heartbeat` | `site`, `device_id` | `alive=true` | Query thời gian nhận gần nhất; không coi thiếu mẫu là giá trị 0 |

### Tag cardinality trong InfluxDB 3: đừng mang nguyên nỗi lo của 1.x/2.x

Ở các bản InfluxDB dùng động cơ TSM thế hệ cũ, tag có quá nhiều giá trị phân biệt có thể gây áp lực lớn lên series index. Động cơ InfluxDB 3 được thiết kế để hỗ trợ tag-value và series cardinality rất cao, nên **`device_id` hoặc `trace_id` có thể là tag hợp lý nếu cần lọc/định danh**. Điều đó không có nghĩa “thêm bao nhiêu tag cũng miễn phí”: nhiều cột tag làm khóa chính dài hơn, tăng khối lượng sort/scan và dễ tạo schema rộng. Chọn tag từ truy vấn thực tế, số lượng nhãn và mục đích phân biệt điểm, không theo một quy tắc cứng nhắc “mã nào có nhiều giá trị thì bắt buộc là field”.

Với sự kiện kinh doanh cần mỗi event là bản ghi bất biến, có thể có nhiều sự kiện cùng `timestamp` của một `service`. Nếu dùng `event_id` làm **field** thì không ngăn trùng khóa; nếu dùng làm **tag** thì định danh được thêm một chiều nhưng cũng làm primary key dài và tăng số giá trị tag. Cần tính toán cụ thể khả năng ingest, truy vấn và chiến lược dedup phía nguồn. Nếu hệ thống yêu cầu giao dịch, cập nhật có điều kiện và lịch sử tuyệt đối, hãy lưu event gốc ở kho chuyên dụng và đưa metric/summary sang InfluxDB.

## 7. Thực hành: tạo table chủ động, ghi điểm và khám phá schema

Bài lab sau dùng **InfluxDB 3 Core**, CLI `influxdb3`, server mặc định `http://127.0.0.1:8181` và token có đủ quyền. Các lệnh PowerShell minh họa; chỉ chạy với **database thử nghiệm** `telemetry_schema_lab`. Token ở ví dụ chỉ là placeholder, không ghi token thật vào tài liệu hoặc repository.

### Bước 1 — Chuẩn bị database

```powershell
# Thay placeholder bằng token có quyền phù hợp trong môi trường lab.
$env:INFLUXDB3_AUTH_TOKEN = '<TOKEN_CUA_LAB>'
$env:INFLUX_TOKEN = $env:INFLUXDB3_AUTH_TOKEN

# Tạo một lần; nếu database đã tồn tại thì dùng lại, không tạo lại.
influxdb3 create database telemetry_schema_lab
```

InfluxDB 3 Core tự dùng schema mode `implicit`. Việc tạo bảng bằng CLI ở bước sau là **chủ động định nghĩa cột và thứ tự tag**, không phải yêu cầu bắt buộc để viết dữ liệu như ở Enterprise `explicit`.

### Bước 2 — Khai báo table và thứ tự khóa

```powershell
influxdb3 create table --database telemetry_schema_lab --tags site,device_id --fields temperature_c:float64,pressure_bar:float64,online:bool sensor_readings
```

Lệnh khai báo:

- Table `sensor_readings` có tag `site` đứng **trước** `device_id` trong thứ tự cột tag.
- Field `temperature_c` và `pressure_bar` cố định kiểu `float64`; `online` là `bool`.
- `time` được hệ thống quản lý. Không đưa `time` vào danh sách `--tags`/`--fields`.

Lệnh này tạo schema chủ động trước khi ghi. Nếu triển khai khác chọn schema-on-write hoàn toàn, có thể bỏ bước tạo table rồi ghi dòng dữ liệu đầu tiên theo tag/field chuẩn đã thiết kế; thứ tự tag ở lần tạo đầu sẽ rất quan trọng.

### Bước 3 — Ghi ba điểm có khóa khác nhau

```powershell
# PowerShell here-string đưa trực tiếp line protocol qua stdin, không cần tạo file dữ liệu.
@'
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.4,pressure_bar=2.1,online=true 1735689600000000000
sensor_readings,site=hn01,device_id=pump07 temperature_c=38.9,pressure_bar=2.3,online=true 1735689605000000000
sensor_readings,site=hn01,device_id=pump08 temperature_c=34.1,pressure_bar=1.8,online=true 1735689600000000000
'@ | influxdb3 write --database telemetry_schema_lab --precision ns
```

Các timestamp ở **đầu năm 2025** để bài lab có kết quả tái lập được, khác với thời gian hiện tại. Không chạy truy vấn lọc `now() - 15 minutes` để kiểm tra dữ liệu lịch sử này: có thể trả về rỗng dù ghi thành công. Cả ba điểm có khóa khác nhau: hai điểm `pump07` khác thời gian, còn `pump08` khác tag.

### Bước 4 — Xem schema và đọc các hàng

```powershell
influxdb3 query --database telemetry_schema_lab "SHOW TABLES"
influxdb3 query --database telemetry_schema_lab "SHOW COLUMNS IN sensor_readings"
influxdb3 query --database telemetry_schema_lab "SELECT time, site, device_id, temperature_c, pressure_bar, online FROM sensor_readings ORDER BY time, device_id LIMIT 20"
```

`SHOW COLUMNS IN sensor_readings` giúp xác minh tên và kiểu cột. Trong kết quả, tag thường có kiểu biểu diễn như `Dictionary(Int32, Utf8)`; field float là `Float64` và time là `Timestamp(Nanosecond, None)`. Tên hiển thị chính xác phụ thuộc engine/CLI và phiên bản. Với SQL, có thể đọc metadata chi tiết từ `information_schema.columns`:

```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'sensor_readings'
ORDER BY column_name;
```

Hai truy vấn trên đọc schema; chúng **không** sửa dữ liệu. SQL là một ngôn ngữ truy vấn chính thức của InfluxDB 3 Core (cùng InfluxQL); **Flux của InfluxDB 2.x không chạy trên InfluxDB 3 Core**.

### Bước 5 — Thử suy luận lỗi, không cần phá bảng thực hành

**Ví dụ lỗi 1: biến một field float thành string**

```text
# Không ghi vào table demo đang dùng: temperature_c đã là float64.
sensor_readings,site=hn01,device_id=pump07 temperature_c="38.4" 1735689610000000000
```

**Ví dụ lỗi 2: dùng trùng tên cho tag và field**

```text
# Không ghi: site đã là một tag trong cùng table.
sensor_readings,site=hn01,device_id=pump07 site="hn01" 1735689610000000000
```

**Ví dụ lỗi 3: field không làm khóa khác đi**

```text
# Không dựa vào việc thêm seq để tạo hai hàng khác nhau:
sensor_readings,site=hn01,device_id=pump07 seq=1i 1735689620000000000
sensor_readings,site=hn01,device_id=pump07 seq=2i 1735689620000000000
```

Hai dòng cuối dùng cùng table/tag/time nên là **điểm trùng khóa** dù giá trị `seq` khác. Nếu cần ghi hai lần đo độc lập, dùng **hai timestamp chính xác** hoặc mô hình danh tính khác đã đánh giá. Không dùng thử nghiệm ghi trùng này để suy ra server nào cũng giữ giá trị `2i`.

### Bước 6 — Kết nối mô hình với Telegraf

Trong ứng dụng thực tế, Telegraf có thể thu CPU, RAM, HTTP metric hoặc cảm biến từ MQTT; các plugin chuyển chúng thành tên table, tag, field và timestamp khi ghi InfluxDB. Nếu viết vào **InfluxDB 3 Core**, cần chọn output phù hợp với phiên bản Telegraf: plugin `outputs.influxdb_v3` khả dụng từ **Telegraf 1.38+** (hoặc output v1/v2 qua API tương thích nếu đã kiểm chứng cấu hình). Ví dụ phần output:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telemetry_schema_lab"
```

Đoạn này chỉ là **output**; còn cần input hợp lệ và biến môi trường `INFLUX_TOKEN`. Nếu có cấu hình tạo bảng trước, phải đồng bộ tên tag/field và **kiểu field** với dữ liệu mà plugin đầu vào thực sự xuất ra. Thử thu thập bằng `telegraf --test`, kiểm tra tên field và kiểu số trước khi đưa đầu ghi vào hoạt động thường xuyên; ở mode kiểm tra, không kỳ vọng dữ liệu được ghi liên tục.

## 8. Quan sát lỗi schema trong vận hành

| Dấu hiệu | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Có lỗi type conflict khi ghi từ cảm biến | Lần đầu field là float, batch sau đổi thành integer hoặc string | Chuẩn hóa ở gateway/Telegraf; kiểm tra hậu tố `i`/`u` và dấu nháy kép |
| Ingest báo lỗi cột đã tồn tại | Tag và field trùng tên, hoặc đổi vai trò cột | Giữ tên/role bất biến; đổi tên cột mới hoặc chuyển table |
| Đột ngột tăng nhiều cột, query khó | JSON có key động, nhiều loại bản tin gộp một table | Chuẩn hóa keys; tách table theo nguồn có cấu trúc khác nhau |
| Số sự kiện thấp hơn số bản tin | Cùng time+tag, field `event_id` không tạo khóa khác | Kiểm tra timestamp precision, cơ chế retry/dedup upstream |
| Dữ liệu cũ có nhiều `NULL` | Schema được mở rộng hoặc các mẫu ghi thiếu field | Phân biệt dữ liệu thiếu với 0; quyết định backfill/downsampling |
| Dashboard lọc `WHERE site=...` chậm | Tag thứ tự ít phù hợp, query quá rộng, table quá nhiều cột | Kiểm tra workload, time filter, schema/rollup; tạo table mới khi cần tái tổ chức khóa |
| Ghi một cột mới lỗi dù kiểu đúng | Core đã đạt hạn mức cột; hoặc Enterprise explicit chưa khai báo | Kiểm tra `SHOW COLUMNS`, hạn mức edition và chế độ schema |
| Lệnh có `--schema-mode explicit` lỗi trên Core | Chế độ explicit chỉ dành cho Enterprise | Dùng Core implicit hoặc chọn Enterprise nếu cần enforce schema |

### Kiểm tra nhanh trước khi thiết kế một table mới

1. Đặt câu hỏi truy vấn: chủ yếu lọc theo `site`, `device_id`, `service` hay trường khác?
2. Viết ra **khóa mong muốn**: “một thiết bị tại một thời điểm” hay “một sự kiện riêng biệt”? Xác định rủi ro đụng timestamp.
3. Liệt kê tag và **thứ tự ưu tiên truy vấn**, field và **kiểu ổn định**, đơn vị đo, timestamp precision.
4. Ước tính số cột và tỷ lệ field bị null; chia table nếu các dòng rất khác cấu trúc.
5. Viết ba ví dụ line protocol: bản bình thường, bản thiếu field, bản type-conflict; biết trước kết quả mong muốn.
6. Chốt pipeline thu thập, retention, truy vấn SQL/InfluxQL, phát hiện mất dữ liệu và kiểm tra ingest error.

## 9. Bài tập tình huống

Đội IoT có 20.000 máy bơm. Mỗi máy phát nhiệt độ và áp suất mỗi 5 giây. Gateway có thể gửi lại bản tin khi mất mạng; thiết bị A đôi khi xuất `temperature_c` dưới dạng chuỗi `"42.1"`, còn thiết bị B xuất số float `42.1`. Mỗi thiết bị có `site`, `device_id`, `model`; dashboard lọc theo `site` trước, sau đó theo `device_id`.

**Câu hỏi:**

1. Thiết kế table, thứ tự tag và các field. Giải thích vì sao `temperature_c` phải cố định là `float64` và `device_id` nên ở tag.
2. Một thiết bị có **2 bản tin cùng timestamp nanosecond**, khác `temperature_c`. Hệ thống sẽ nhận diện bao nhiêu khóa? Có thể dựa vào “bản gửi lại sau cùng” để cập nhật không?
3. Cần làm gì để xử lý dữ liệu `"42.1"` mà không gây xung đột schema? Nếu nhiệt độ không có mặt trong một bản tin, giá trị `NULL` có khác `0` không?
4. Nếu thêm tag `firmware_version` sau hai tháng, điều gì xảy ra với các hàng cũ và thứ tự tag? Khi nào cần tạo table mới?
5. Một người đề xuất thêm `event_id` làm field cho tất cả điểm để tránh bị gộp. Hãy chỉ ra điều gì sai trong lập luận dựa trên khóa chính.
6. Muốn **bắt buộc** người thu thập chỉ ghi table/cột đã khai báo: InfluxDB 3 **Core** có hỗ trợ database `explicit` không? Edition nào có tính năng đó trong nhánh 3.12+?

**Gợi ý kiểm tra:** một đáp án tốt sẽ diễn giải được khóa `(site, device_id, model, time)` theo cấu hình đã chọn, tách “định danh điểm” khỏi “giá trị đo”, không đánh đồng timestamp thời gian nhận với thời gian cảm biến đo, và có biện pháp chuẩn hóa schema **trước khi** dữ liệu sai kiểu đi vào database.

## 10. Tài liệu chính thức để kiểm chứng theo phiên bản

1. [InfluxDB 3 Core – Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): khóa chính, thứ tự tag, schema rộng/thưa, cardinality và xung đột cột.
2. [InfluxDB 3 Core – Data model / Get started](https://docs.influxdata.com/influxdb3/core/get-started/): database, table, tag, field, time và khóa chính.
3. [InfluxDB 3 Core – Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): cú pháp, kiểu dữ liệu, timestamp và điểm trùng khóa.
4. [InfluxDB 3 Core – Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/) và [`influxdb3 create table`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/table/): khai báo tag/field và thứ tự tag bằng CLI.
5. [InfluxDB 3 Core – Explore schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/): `SHOW TABLES`, `SHOW COLUMNS`, `information_schema.columns`.
6. [InfluxDB 3 Core – Database/column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) và [`influxdb3 create database`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/database/): giới hạn 500 cột, chế độ `implicit` và giới hạn của `explicit`.
7. [InfluxDB 3 Core – Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): xác định tính năng thêm cột và explicit schema ở **3.12**, cũng như những thay đổi theo phiên bản liên quan đến ghi trùng.
8. [InfluxDB 3 Core – Write with Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): cấu hình output native v3.

**Điểm cần nhớ:** trong một table InfluxDB 3, **tag set và `time` định danh điểm**, còn field là nội dung được đo. Quyết định đầu tiên về **thứ tự tag, kiểu field, độ chính xác timestamp và cấu trúc table** ảnh hưởng lâu dài tới dữ liệu, hiệu năng và độ tin cậy của hệ thống giám sát hoặc IoT. Với InfluxDB 3 Core, hãy tổ chức schema-on-write có kiểm soát; không nhầm với chế độ schema `explicit` của Enterprise.
