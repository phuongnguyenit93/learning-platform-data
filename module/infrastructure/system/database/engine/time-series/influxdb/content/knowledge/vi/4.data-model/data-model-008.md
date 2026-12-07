# Điểm trùng khóa: hợp nhất field, ghi đè và khác biệt theo phiên bản

> **Chương:** Mô hình dữ liệu  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB phục vụ metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, thế hệ InfluxDB và ngôn ngữ truy vấn; sử dụng Telegraf, retention, cảnh báo và tối ưu vận hành.

## 1. Vấn đề: gửi hai lần có tạo hai điểm không?

Giả sử cảm biến nhiệt độ gửi mẫu lúc 00:00:00. Một phút sau, dịch vụ bổ sung độ ẩm cho đúng thời điểm đó; đồng thời nguồn đã điều chỉnh giá trị nhiệt độ ban đầu. Trong một hệ thống lưu từng bản ghi theo ID tự tăng, ta có thể tưởng tượng đây là hai bản ghi. **InfluxDB không vận hành như vậy đối với các point trùng khóa.**

Một point trong line protocol mang bốn nhóm thông tin:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Measurement (1.x/2.x), table (3.x) | `environment` | Tên nhóm dữ liệu đo |
| Tag set | `site=hn,device=s1` | Bối cảnh, thường để lọc và nhóm theo nguồn |
| Field set | `temperature_c=23.5,humidity_pct=60i` | Giá trị đo và kiểu giá trị |
| Timestamp | `1735689600000000000` | Thời điểm quan sát (2025-01-01T00:00:00Z khi dùng nanosecond) |

**Khóa định danh point trong cùng nơi lưu trữ** gồm **measurement/table + toàn bộ tag set + timestamp**. **Field key và field value không tham gia quyết định hai point có cùng khóa hay không.** Hai lần gửi khác field vẫn đụng cùng point khi ba thành phần định danh giống hệt nhau. Việc có ghi đè được field hay không và field nào được giữ là **hành vi phụ thuộc phiên bản**.

Chẳng hạn có ba lần ghi line protocol theo đúng thứ tự:

```text
# A: lần ghi đầu
environment,site=hn,device=s1 temperature_c=23.5,humidity_pct=60i 1735689600000000000

# B: gửi bổ sung thông tin và cập nhật nhiệt độ, cùng khóa
environment,site=hn,device=s1 temperature_c=25.0,battery_pct=91i 1735689600000000000

# C: cảm biến tiếp tục đo ở mốc mới, khác khóa
environment,site=hn,device=s1 temperature_c=25.6,humidity_pct=59i 1735689660000000000
```

Các dòng `# ...` chỉ là chú thích minh họa. Khi kiểm chứng qua API ghi, có thể gửi từng dòng dữ liệu riêng, bỏ dòng chú thích để không phụ thuộc cơ chế xử lý comment của client. Hai timestamp trên lần lượt ứng với **00:00** và **00:01 UTC ngày 01/01/2025**. Đây là dữ liệu lịch sử giả lập, nên cần một retention chứa các mốc ấy hoặc thay bằng mốc hiện tại khi thực hành.

**A và B trùng khóa; C khác khóa do timestamp thay đổi.** Trong InfluxDB 1.x/2.x OSS dùng TSM, dữ liệu quan sát ở 00:00 sau A rồi B là **một point**, có ba field:

```text
environment,site=hn,device=s1 temperature_c=25.0,humidity_pct=60i,battery_pct=91i 1735689600000000000
```

Field `temperature_c` của B **ghi đè** 23.5 thành 25.0; `humidity_pct` chỉ có trong A vẫn được giữ; `battery_pct` từ B được bổ sung. **Nhưng đối với InfluxDB 3 Core, không được khẳng định kết quả nhiệt độ chắc chắn bằng 25.0**, vì việc chọn giá trị từ các lần ghi trùng khóa không bảo đảm theo thứ tự gửi. Sự khác nhau này là trọng tâm của bài. <sup>[1], [2], [3]</sup>

## 2. Xác định đúng khóa: điều kiện “trùng” là gì?

Mô hình khái niệm:

```text
identity(point) = (
  namespace lưu trữ,
  measurement / table,
  set {tag_key = tag_value},
  timestamp
)

fields(point) = {field_key -> typed_field_value}
```

Tên **namespace lưu trữ** ở đây nhấn mạnh hai database hoặc hai bucket độc lập không tự xung đột với nhau; còn ba thành phần dùng để nhận diện point *bên trong* namespace là measurement/table, tag set và timestamp. Không gọi toàn bộ field set là một phần của khóa point.

Những trường hợp dễ nhầm:

| Lần ghi thứ nhất | Lần ghi thứ hai | Cùng khóa? | Vì sao? |
| --- | --- | :---: | --- |
| `environment,site=hn,device=s1` @ 00:00 | Cùng tags và timestamp, chỉ đổi `temperature_c` | **Có** | Field không tạo point mới |
| `environment,site=hn,device=s1` @ 00:00 | `environment,device=s1,site=hn` @ 00:00 | **Có** | Thứ tự khai báo tags không làm thay đổi tập cặp khóa–giá trị |
| `environment,site=hn,device=s1` @ 00:00 | `environment,site=hn,device=s2` @ 00:00 | Không | Tag value khác |
| `environment,site=hn,device=s1` @ 00:00 | `environment,site=hn,device=s1,source=gateway` @ 00:00 | Không | Thêm tag đồng nghĩa thay tag set |
| `environment` với tags như nhau @ 00:00 | `device_state` cùng tags @ 00:00 | Không | Measurement/table khác |
| `environment` cùng tags @ 00:00:00.000 | `environment` cùng tags @ 00:00:00.001 | Không | Timestamp khác (1 ms) |
| Cùng measurement/tags/time trong bucket `building_a` | Trong bucket `building_b` | Không tương tác | Hai nơi lưu trữ độc lập |

Tập tag không phụ thuộc thứ tự nhưng nên **sắp tag keys nhất quán** để giảm công việc parse/index và tránh khó đọc. Các chuỗi tag **phân biệt chữ hoa/chữ thường**: `site=hn` và `site=HN` là giá trị khác nhau. Không giả định `room=A` và `room=a` cùng một phòng.

### Timestamp phải được hiểu đúng precision

InfluxDB lưu timestamp gắn với thời gian, không lưu độ chính xác do người dùng *nghĩ* đã gửi. Ví dụ:

```text
1735689600          (nếu precision = s)  = 2025-01-01T00:00:00Z
1735689600000       (nếu precision = ms) = 2025-01-01T00:00:00Z
1735689600000000000 (nếu precision = ns) = 2025-01-01T00:00:00Z
```

Nếu hai tiến trình gửi cùng timestamp theo giây và theo nanosecond **với precision được khai báo đúng**, các giá trị trên đại diện cùng thời điểm nên có thể trùng point. Ngược lại, nếu một API được cấu hình là nanosecond nhưng nhận giá trị tính theo giây, dữ liệu có thể nằm ở thời điểm sai hoặc bị từ chối; đây là lỗi precision, không phải một cách tránh trùng khóa.

**Theo API:** các endpoint v1/v2 của InfluxDB 3 nhận precision được chỉ định (`s`, `ms`, `ns` và các dạng được hỗ trợ); endpoint viết native `/api/v3/write_lp` mặc định có thể tự suy precision theo độ lớn số, nhưng nên truyền rõ khi nguồn có chuẩn cố định. Cùng một điểm được ghi qua endpoint tương thích v1/v2 và native v3 vẫn được xử lý theo **hành vi lưu trữ InfluxDB 3**, không mang lại bảo đảm ghi đè kiểu TSM. <sup>[3], [4]</sup>

## 3. TSM 1.x/2.x: hợp nhất field set và “field mới thắng”

Trong InfluxDB 1.x OSS và InfluxDB 2.x OSS dùng **TSM (Time-Structured Merge Tree)**, tài liệu InfluxData mô tả thuật toán logic của trường hợp trùng khóa như sau:

1. Tìm point đã có cùng measurement, tag set và timestamp.
2. Hợp nhất tập field cũ và tập field mới (union).
3. Nếu field key xuất hiện ở cả hai bên, giá trị được ghi ở **point mới** thay giá trị tương ứng của point cũ.
4. Nếu một field cũ **không có** trong lần ghi mới, field ấy **không bị xóa** chỉ vì vắng mặt.

Ta có thể hình dung phép biến đổi trên dữ liệu mẫu:

```text
F_A = {temperature_c: 23.5, humidity_pct: 60}
F_B = {temperature_c: 25.0, battery_pct: 91}

F_A union (B thắng nếu trùng field key)
    = {temperature_c: 25.0, humidity_pct: 60, battery_pct: 91}
```

Đây là hành vi **cập nhật có chọn lọc field** trong cùng point; đừng nhầm nó với cơ chế xóa bản ghi, ghi đè cả hàng như `UPDATE ... SET ...` trong cơ sở dữ liệu quan hệ, hoặc với lưu hai phiên bản giá trị nhiệt độ để tra lịch sử. Sau khi hợp nhất, query thông thường chỉ trả về một giá trị `temperature_c` tại 00:00 cho cặp tags đó. <sup>[1], [2]</sup>

| Field | Point A | Point B | Kết quả cuối với TSM 1.x/2.x |
| --- | ---: | ---: | ---: |
| `temperature_c` | 23.5 | 25.0 | **25.0** (B thắng khi trùng tên field) |
| `humidity_pct` | 60i | Không gửi | **60i** (giữ giá trị từ A) |
| `battery_pct` | Không gửi | 91i | **91i** (field mới) |

### 3.1. Ba hiểu lầm cần loại bỏ

**“Không gửi field nghĩa là đặt field đó thành NULL.”** Sai. Field vắng mặt trong lần ghi sau không có nghĩa xóa field cũ. Giá trị **0** cũng khác field không được gửi; không thể dùng 0 như một thao tác xóa có ngữ nghĩa chung.

**“Gửi field với cùng tên tạo ra chuỗi độc lập.”** Sai nếu measurement/tags/time trùng. Các cặp `temperature_c=23.5` và `temperature_c=25.0` ở cùng khóa là tranh chấp trên **một field**, không phải hai điểm thời gian độc lập.

**“Ghi đè luôn hợp lệ dù đổi kiểu.”** Sai. TSM quản lý kiểu field theo shard; nếu một field trước đó là float nhưng lần ghi sau chuyển thành string hoặc integer không tương thích, hệ thống có thể từ chối ghi với lỗi xung đột kiểu, thay vì coi đó là cập nhật bình thường. InfluxDB 3 có kiểu cột/schema cần tuân thủ. Luôn giữ loại dữ liệu và đơn vị nhất quán. Ví dụ `temperature_c=25.0` là float, `temperature_c=25i` là integer; không nên thay phiên dùng hai định dạng cho cùng trường.

### 3.2. Ghi nhiều field của cùng timestamp có nên tách thành nhiều request?

InfluxDB chấp nhận một point có **nhiều field** ngay trong một dòng:

```text
environment,site=hn,device=s1 temperature_c=25.0,humidity_pct=60i,battery_pct=91i 1735689600000000000
```

Khi các giá trị cùng xuất phát từ một lần quan sát, **ghi một point đầy đủ** thường dễ hiểu và ít gây tranh chấp hơn việc tách thành nhiều request rồi dựa vào phép merge. Nếu mỗi field được đo tại thời điểm thực sự khác nhau, hãy cân nhắc dùng timestamp quan sát riêng cho từng lần đo; không ép hai phép đo khác thời điểm thành một point để chúng tự hợp nhất.

Trên TSM, việc nhận lại một point hoàn toàn giống vì retry thường vẫn cho cùng giá trị cuối của khóa đó; nhưng **mức độ an toàn của retry phụ thuộc nội dung**. Nếu cùng request được tạo mới với giá trị khác hoặc đồng thời có tiến trình khác ghi cùng khóa, bạn đã tạo một thao tác ghi đè có thể che khuất một quan sát cần giữ lịch sử. Tính “at least once delivery” của collector không tự động tương đương “exactly once event” ở tầng nghiệp vụ.

## 4. InfluxDB 3 Core: hợp nhất vẫn có, nhưng ghi đè không tất định

**InfluxDB 3 Core** dùng table, tag columns, field columns và time; line protocol vẫn nhận diện point bằng **table + tag set + timestamp**. Tài liệu chính thức mô tả việc gộp các field của những lần ghi trùng khóa thành một point, **nhưng không bảo đảm giá trị nào được giữ khi trùng tên field**.

Trong bộ dữ liệu A và B ở mục 1:

| Thành phần của point 00:00 | Có thể kết luận trong InfluxDB 3 Core? |
| --- | --- |
| Tags vẫn là `site=hn,device=s1`, timestamp 00:00 | **Có** — đây là cùng identity |
| `humidity_pct` chỉ được ghi ở A | **Có** — field riêng của A tham gia hợp nhất |
| `battery_pct` chỉ được ghi ở B | **Có** — field riêng của B tham gia hợp nhất |
| `temperature_c` trùng ở A=23.5 và B=25.0 | **Không thể khẳng định 25.0 thắng**; có thể thấy một trong các giá trị |
| Chờ vài giây rồi ghi B thì chắc B thắng | **Không** — chờ không tạo bảo đảm thứ tự ghi đè |

Điểm khác biệt không đơn thuần là “giá trị cũ có thể xuất hiện thoáng qua trước khi ghi xong”. InfluxDB 3 Core có bộ đệm ghi, snapshot, lưu file Parquet và compaction; **kết quả truy vấn lẫn phiên bản được lưu bền vững đều có thể chịu ảnh hưởng của thứ tự xử lý nội bộ**. Bởi vậy một truy vấn có thể đọc 23.5 hoặc 25.0 tùy thời điểm/trạng thái xử lý, và sau compaction không nhất thiết giữ lần ghi đến sau. Không đặt logic đúng sai nghiệp vụ lên một giả định “last write wins” ở InfluxDB 3 Core. <sup>[3]</sup>

### Những cách “cứu” ghi đè nhưng không có tác dụng

```text
# Sai khi muốn giữ trạng thái mới nhất bằng overwrite trên InfluxDB 3:
device_state,device=s1 status="active",revision=1i 1735689600000000000
device_state,device=s1 status="inactive",revision=2i 1735689600000000000
```

**`revision` là field**, nên thêm nó không tạo ra identity mới. `status` vẫn tranh chấp và `revision` cũng tranh chấp vì cùng khóa; không thể suy luận trạng thái “inactive” thắng chỉ vì revision lớn hơn. Chạy chậm hơn, tách thành hai lần POST, gửi cùng node hoặc đợi một khoảng trước khi ghi **không tạo cam kết thứ tự** cho InfluxDB 3 Core.

Ngay cả khi một lần kiểm tra SQL cho kết quả đúng như mong muốn, điều đó chỉ là kết quả **quan sát của lần kiểm tra**, không chứng minh hành vi tất định trong mọi lần ingest/compaction. Các biến thể thuộc họ InfluxDB 3 (Cloud Dedicated, Clustered, Enterprise) có tài liệu và ràng buộc vận hành riêng; khi triển khai biến thể khác Core, đối chiếu chính tài liệu phiên bản đó thay vì suy đoán từ TSM.

## 5. Đối chiếu phiên bản và cách truy vấn

| Thuộc tính | InfluxDB 1.x OSS (TSM) | InfluxDB 2.x OSS (TSM) | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Nơi lưu | `database` + retention policy | `organization` + `bucket` | `database` |
| Tên nhóm point | Measurement | Measurement | Table |
| Identity của point | Measurement + tags + time | Measurement + tags + time | Table + tags + time |
| Field set trùng khóa | **Union** | **Union** | **Union** |
| Trùng field key, khác value | **Value của point mới ghi thắng** | **Value của point mới ghi thắng** | **Không bảo đảm value nào thắng** |
| Ngôn ngữ query minh họa | InfluxQL | Flux | SQL (hoặc InfluxQL) |
| Mục đích ưu tiên | Metrics và phép đo theo thời gian | Metrics và phép đo theo thời gian | Metrics, events, analytics theo thời gian; cần tránh overwrites |

Để kiểm chứng hành vi, hãy ghi dữ liệu mẫu A, B, C vào **môi trường riêng của từng phiên bản**. Các truy vấn dưới đây chỉ đọc điểm vào **2025-01-01T00:00:00Z**, với tags `site=hn` và `device=s1`. Trên 1.x/2.x bạn có thể kiểm chứng kết quả hợp nhất xác định. Trên 3 Core, **không** đưa điều kiện `temperature_c=25.0` vào bài kiểm thử thành công; kiểm tra field hợp nhất và ghi nhận giá trị thực tế thu được.

### 5.1. InfluxDB 1.x: InfluxQL

Giả sử đã chọn database `building` và retention policy giữ dữ liệu:

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "environment"
WHERE time = '2025-01-01T00:00:00Z'
  AND "site" = 'hn'
  AND "device" = 's1'
```

Kết quả kỳ vọng sau A và B: một hàng có `temperature_c=25.0`, `humidity_pct=60`, `battery_pct=91`. Query InfluxQL hiển thị tags như giá trị phân biệt series; không phải phép `INSERT` vào bảng quan hệ.

### 5.2. InfluxDB 2.x OSS: Flux

Giả sử bucket `building` đã tồn tại:

```flux
from(bucket: "building")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:00:01Z)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.device == "s1")
  |> filter(fn: (r) => r._field == "temperature_c"
                    or r._field == "humidity_pct"
                    or r._field == "battery_pct")
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> keep(columns: ["_time", "site", "device", "temperature_c", "humidity_pct", "battery_pct"])
```

Flux thường trả dữ liệu theo `_field` và `_value`. Ở đây `pivot()` giúp nhìn một point như một hàng nhiều cột. Kết quả kỳ vọng vẫn là 25.0, 60, 91 ở cùng một timestamp. Cận trên `stop` của `range()` **bị loại trừ**; khoảng `[00:00:00,00:00:01)` đủ để chứa đúng mốc 00:00 mà không cần truy vấn toàn bộ bucket.

### 5.3. InfluxDB 3 Core: SQL

Giả sử database `building` có table `environment`:

```sql
SELECT time, site, device, temperature_c, humidity_pct, battery_pct
FROM environment
WHERE time = TIMESTAMP '2025-01-01T00:00:00Z'
  AND site = 'hn'
  AND device = 's1'
ORDER BY time;
```

Ở dạng bảng theo cột của InfluxDB 3, field `temperature_c` có thể là **23.5 hoặc 25.0** khi dữ liệu được ghi trùng khóa như ví dụ. Nếu cần thử lại để minh họa, ghi vào bảng thử nghiệm riêng hoặc với mốc thời gian mới; không làm hỏng chuỗi metrics đang phục vụ dashboard bằng cách cố tình ghi đè.

## 6. Điểm trùng khóa thường xuất hiện vì đâu?

Không phải mọi point trùng khóa đều do lỗi lập trình. Nhiều luồng metrics chủ động dùng cùng timestamp cho các trường của một quan sát, nhưng cũng có trường hợp dữ liệu bị đánh mất do hai nguồn vô tình dùng chung identity.

### 6.1. Retry khi mạng hoặc output không ổn định

Pipeline `source → Telegraf/SDK → HTTP write → InfluxDB` có thể mất kết nối **sau khi server đã nhận** nhưng **trước khi client nhận được xác nhận**. Client không biết lần ghi đã thành công hay chưa và gửi lại. Nếu payload giống y hệt và mang timestamp cố định từ nguồn, retry sẽ dùng cùng khóa.

- Với InfluxDB 1.x/2.x TSM, cùng field values được ghi lại sẽ không phát sinh một điểm mới cho timestamp đó; đây là kiểu retry tương đối an toàn cho metrics thuần túy.
- Với InfluxDB 3 Core, viết **cùng payload** lặp lại không phải ý đồ cập nhật giá trị. Tuy nhiên, nếu có **hai payload khác nhau** cho cùng khóa (ví dụ tiến trình điều chỉnh số đo) thì không được dựa vào thứ tự retry để chọn cái nào “mới hơn”.
- Nếu mỗi lần retry tự sinh timestamp ở thời điểm gửi lại, retry có **thể tạo point mới**, làm tăng `COUNT` hoặc làm sai biểu đồ. Timestamp nên được đóng băng theo quan sát ban đầu, hoặc dùng cơ chế event ID/dedup phù hợp.

Tính chất **gộp point trùng khóa** chỉ giải quyết identity ở tầng time-series database; không chứng minh toàn bộ ứng dụng hỗ trợ **exactly-once processing** khi còn queue, downstream export hay thông báo cảnh báo.

### 6.2. Timestamp bị làm tròn quá thô

Giả sử thiết bị đo tại:

```text
2025-01-01T00:00:00.100Z  ->  temperature_c=23.5
2025-01-01T00:00:00.800Z  ->  temperature_c=23.7
```

Nếu collector làm tròn **cả hai** về `2025-01-01T00:00:00Z` rồi ghi cùng measurement/tags, chúng trở thành hai lần ghi **cùng khóa**. Trong TSM, giá trị sau có thể ghi đè giá trị trước; trong 3 Core, giá trị giữ lại khi field trùng không tất định. Không thể sửa sai chỉ bằng query vì hai thời điểm thực đã bị mất thông tin.

**Cách phòng ngừa:** gửi timestamp với độ phân giải phản ánh thiết bị thực sự đo được (ví dụ millisecond) và đặt precision tương ứng ở write API. Không tự tăng mỗi timestamp thêm 1 nanosecond như một mẹo mặc định nếu việc sửa đó làm sai thời điểm nghiệp vụ.

### 6.3. Hai nguồn khác nhau nhưng thiếu tag phân biệt

```text
# Hai cảm biến thực tế khác nhau, nhưng schema chỉ có room:
environment,room=A temperature_c=23.5 1735689600000000000
environment,room=A temperature_c=28.0 1735689600000000000
```

Nếu cả hai cùng gửi một measurement, chỉ có `room=A` và timestamp bằng nhau, InfluxDB không thể tự biết chúng thuộc **hai thiết bị**. Khi cần phân biệt nguồn, gắn tag định danh ổn định như `device=s1` và `device=s2`. Đây là **dimension có ý nghĩa** nên thường phù hợp làm tag. Ngược lại, tạo tag `request_id` hoàn toàn ngẫu nhiên cho từng mẫu ở hệ TSM có thể làm số series tăng rất mạnh.

### 6.4. Nhiều bộ xử lý cùng “cập nhật” một timestamp

Một tiến trình ghi `temperature_c` và tiến trình khác ghi `humidity_pct` cho cùng timestamp có thể tạo phép hợp nhất field như mong muốn. Nhưng nếu cả hai đều ghi `quality_flag` hoặc dùng cùng field `status` với giá trị trái nhau, chúng tranh chấp. Bản ghi kết quả có thể là một **tổ hợp trường từ các lần thu thập khác nhau**, không còn là snapshot đồng nhất của một thời điểm. Nếu cần tính nhất quán giữa nhiều phép đo, hãy phối hợp tạo **một point hoàn chỉnh** ở nơi thu thập trước khi ghi.

## 7. Chọn chiến lược lưu trữ theo ý nghĩa nghiệp vụ

Điểm quan trọng không phải “làm sao ghi đè cho được”, mà là **có thực sự muốn thay giá trị hay cần giữ lịch sử?**

| Nhu cầu | Cách thiết kế | Điểm cần lưu ý |
| --- | --- | --- |
| Collector retry cùng một mẫu không đổi | Dùng cùng timestamp/tags/field values, bảo toàn payload qua retry | Hạn chế phát sinh mẫu trùng logic; kiểm tra pipeline end-to-end |
| Metrics có nhiều field cùng mốc đo | Gom các field của cùng lần quan sát vào một point | Tránh việc hai writer vô tình cùng chỉnh một field |
| Hai phép đo thực xảy ra ở hai thời điểm | Ghi **hai timestamp thật khác nhau** | Precision đủ để không làm tròn thành trùng |
| Hai thiết bị gửi cùng timestamp | Thêm tag nguồn ổn định, ví dụ `device` | Kiểm soát cardinality trong TSM |
| Cần lịch sử thay đổi trạng thái | Ghi **append-only** với timestamp mới cho mỗi lần thay đổi | Truy vấn trạng thái mới nhất theo `time` |
| Cần giữ cả bản cũ và bản sửa cho cùng thời điểm quan sát | Tách **event time** và **revision/change time**, lưu mỗi sửa đổi thành point mới | Query theo lần sửa mới nhất; không dùng field `revision` trên cùng point key |
| Cần hai sự kiện khác nhau thực sự trùng event time | Dùng định danh sự kiện ổn định trong tag set hoặc hệ thống event/log chuyên dụng | Tag ID duy nhất có thể tăng cardinality lớn ở 1.x/2.x |

### 7.1. Append-only cho trạng thái thiết bị trong InfluxDB 3 Core

Thay vì gửi `status` đè lên cùng timestamp, hãy lưu mỗi **lần thay đổi** bằng point mới:

```text
device_state,device=s1 status="active",temperature_c=23.5 1735689600000000000
device_state,device=s1 status="inactive",temperature_c=25.0 1735689660000000000
device_state,device=s1 status="active",temperature_c=24.0 1735689720000000000
```

Mỗi dòng có timestamp khác, nên là **ba point riêng** dù `device=s1` không đổi. Dữ liệu lưu được cả đường đi trạng thái, thời lượng giữa các trạng thái và thời điểm gần nhất.

SQL của InfluxDB 3 Core lấy trạng thái gần nhất tại thời điểm truy vấn:

```sql
SELECT time, device, status, temperature_c
FROM device_state
WHERE device = 's1'
ORDER BY time DESC
LIMIT 1;
```

Theo dữ liệu mẫu, trạng thái hiện hành trong ba quan sát là `active` tại `2025-01-01T00:02:00Z`. “Hiện hành” ở đây nghĩa là **mẫu mới nhất trong dữ liệu đã lưu**, không bảo đảm thiết bị còn đang hoạt động ở thời điểm thực tế nếu dòng ingest đã ngưng. Cần thêm kiểm tra **freshness** (`NOW() - MAX(time)` hoặc logic tương đương) trước khi xem nó là trạng thái đang sống.

Khi một thiết bị phát nhiều sự kiện khác nhau vào cùng nanosecond, tăng timestamp **chỉ khi hợp lệ về nghĩa thời gian và độ phân giải**; nếu tất cả thực sự cùng mốc, dùng khóa phân biệt sự kiện ổn định. Nhưng field `event_id` **không** làm identity khác nhau; chỉ tag `event_id` mới tham gia tag set. Với hệ TSM có lượng event lớn, chọn event store khác có thể hợp lý hơn việc tạo tag cardinality không giới hạn.

### 7.2. Giữ lịch sử chỉnh sửa một quan sát mà không làm mất event time

Một cảm biến phát phép đo tại 00:00, kỹ thuật viên phát hiện giá trị bị lỗi và sửa lúc 00:05. Có hai thời điểm phải phân biệt:

- **`observed_at`:** khi phép đo ban đầu xảy ra (`00:00`).
- **`changed_at` / thời điểm ghi revision:** khi bản sửa được phát hành (`00:05`).

Thiết kế một table revision append-only với **`time` = thời điểm revision**, kèm field timestamp gốc:

```text
observation_revision,device=s1 observed_at_ns=1735689600000000000i,temperature_c=23.5,revision=1i 1735689600000000000
observation_revision,device=s1 observed_at_ns=1735689600000000000i,temperature_c=25.0,revision=2i 1735689900000000000
```

Ở đây hai point có `time` khác nhau nên không xung đột dù `observed_at_ns` giống nhau; `observed_at_ns` là **field lưu metadata nguồn**, không tham gia identity. Với **một thiết bị và một thời điểm đo**, có thể tìm bản sửa cuối bằng SQL:

```sql
SELECT time AS changed_at, observed_at_ns, temperature_c, revision
FROM observation_revision
WHERE device = 's1'
  AND observed_at_ns = 1735689600000000000
ORDER BY time DESC, revision DESC
LIMIT 1;
```

Kết quả cho `temperature_c=25.0` và `revision=2`, đồng thời vẫn tra được bản gốc `revision=1`. Khi áp dụng thực tế, hệ thống tạo revision cần đảm bảo timestamp thay đổi đủ phân biệt và thứ tự version rõ ràng. Nếu hai revision có cùng `time` và tag set, field `revision` tự nó **không** tránh trùng point; cần tránh collision bằng một disambiguator ổn định hoặc chuyển sang event store có khóa revision riêng.

### 7.3. Khi nào dùng tag ID để phân biệt?

Tài liệu InfluxDB 2.x có ví dụ giữ cả hai point bằng cách thêm tag duy nhất hoặc tăng timestamp. Về kỹ thuật, tag `event_id=e1` và `event_id=e2` làm khác tag set ngay cả khi time giống nhau:

```text
job_event,service=billing,event_id=e1 duration_ms=120i 1735689600000000000
job_event,service=billing,event_id=e2 duration_ms=200i 1735689600000000000
```

Tuy nhiên mỗi `event_id` mới có thể tạo series key mới trong InfluxDB 1.x/2.x TSM; nếu có hàng triệu sự kiện, cân nhắc chi phí bộ nhớ/chỉ mục, retention và query theo thực thể. **Không thêm tag ngẫu nhiên ở mỗi lần retry**: cùng một sự kiện nhưng ID thay đổi sẽ tạo point khác, làm mất idempotency. ID cần **ổn định đối với cùng sự kiện**, và **khác nhau đối với những sự kiện khác biệt**. <sup>[2]</sup>

## 8. Thu thập qua Telegraf: dedup là bước tiền xử lý, không phải ghi đè chắc chắn

Trong module này, Telegraf là agent thu thập dữ liệu từ host, cảm biến, message queue hoặc endpoint và đẩy tới InfluxDB. Telegraf có plugin `processors.dedup` để **bỏ bớt các metric có field values lặp lại y hệt** trong một thời gian cấu hình:

```toml
# Chỉ là khối processor minh họa; thêm vào cấu hình Telegraf đã có input/output
[[processors.dedup]]
  dedup_interval = "600s"
```

Ý nghĩa: một metric có các field values không đổi có thể bị suppress trước khi gửi, giảm lưu lượng và chi phí ingest. Đây **không** phải là thuật toán “lấy bản ghi mới nhất” khi hai payload có field values khác nhau ở cùng khóa. Plugin cũng **không bảo đảm exactly-once end-to-end**, không thay thế bộ nhận diện event ID, và có thể **làm mất các sample định kỳ có giá trị không đổi** nếu nghiệp vụ cần đếm từng lần quan sát.

Ví dụ: cảm biến giữ nhiệt độ 25.0°C suốt 10 phút. Nếu bài toán chỉ cần biết **lần thay đổi gần nhất**, lọc các sample giống nhau có thể chấp nhận được, với điều kiện có heartbeat. Nếu bài toán là “bao nhiêu lần cảm biến đã gửi đúng lịch?” hoặc tính freshness dựa trên **điểm mới nhất trong InfluxDB**, suppress data lặp lại có thể làm dashboard hiểu lầm cảm biến đang im lặng. Hãy xác định mục tiêu trước khi bật `processors.dedup`. <sup>[5]</sup>

Telegraf output cũng phải chọn đúng phiên bản: `outputs.influxdb` dành cho InfluxDB 1.x, `outputs.influxdb_v2` cho InfluxDB 2.x OSS, `outputs.influxdb_v3` cho InfluxDB 3 Core với bản Telegraf hỗ trợ plugin đó. Dù dùng API tương thích v1/v2 của InfluxDB 3 Core, **quy tắc giải quyết field trùng vẫn là của InfluxDB 3 Core**. Không coi việc giữ plugin output cũ là cách giữ lại hành vi “ghi sau thắng”.

## 9. Tác động đến truy vấn, retention và cảnh báo

### 9.1. `COUNT`, `MEAN` và biểu đồ có thể che mất dữ liệu bị ghi đè

Giả sử cảm biến phát hai giá trị nhiệt độ **tại cùng một timestamp**. Sau khi gộp point, truy vấn `MEAN(temperature_c)` trên đúng timestamp đó chỉ tính **giá trị cuối được lưu** tại khóa ấy, không tính trung bình của hai lần gửi. Với TSM là 25.0 trong ví dụ A/B; với 3 Core có thể là 23.5 hoặc 25.0. Nếu muốn thống kê **hai quan sát khác nhau**, phải lưu chúng với identity khác nhau ngay từ ingestion.

Khi đếm, cũng cần xác định **đếm point, đếm mẫu field, hay đếm event nghiệp vụ**:

- InfluxQL `COUNT("temperature_c")` đếm các giá trị field tương ứng có trong query range.
- Flux `count()` chạy trên luồng `_field` đã lọc; nếu không lọc `_field`, kết quả có thể được chia theo các field khác nhau, không đồng nghĩa số point gốc.
- SQL InfluxDB 3 `COUNT(*)` đếm các hàng trả về từ table trong query; nếu dữ liệu được deduplicate thành một point, không thể suy từ count đó ra số request gửi mạng ban đầu.

Ví dụ hệ thống gửi 1.000 request retry cho 100 quan sát giống nhau; số point lưu được **không nhất thiết bằng số request**. Hãy đặt metrics riêng ở client/collector để giám sát tổng lần thử, lần lỗi và lần retry, thay vì dùng `COUNT` của point lưu trữ để suy ngược số request.

### 9.2. Retention không “hồi sinh” giá trị cũ đã bị ghi đè

Retention xác định **dữ liệu được giữ bao lâu**: 1.x dùng retention policy, 2.x dùng bucket retention, 3 Core dùng database retention. Khi hai field values tranh chấp cùng một point key và một value không còn ở kết quả, kéo dài retention **không** làm xuất hiện lại lịch sử field đã bị ghi đè. Nếu cần lịch sử chỉnh sửa, phải thiết kế append-only/track revisions ngay khi ghi.

### 9.3. Cảnh báo mất an toàn nếu nguồn dùng overwrite

Rule “nếu `temperature_c > 30`, gửi cảnh báo” phải dựa vào giá trị quan sát có ngữ nghĩa rõ. Nếu hai writer gửi 25.0 và 35.0 vào cùng khóa, kết quả không tất định của InfluxDB 3 Core có thể khiến cảnh báo lúc đúng, lúc sai. Với TSM, giá trị mới có thể che giá trị trước, gây mất dấu một đỉnh nhiệt độ quan trọng. Khi kiểm soát an toàn hoặc cần audit, lưu **mọi lần quan sát/sửa đổi** thành event có identity riêng; xử lý alert dựa trên luồng hoặc dữ liệu append-only phù hợp.

## 10. Thực hành kiểm chứng có kiểm soát

Hãy dùng database/bucket thử nghiệm với **retention đủ dài**, không chạy thử ghi đè trên measurement phục vụ dashboard. Mốc 2025 trong ví dụ có thể đã hết hạn lưu giữ; khi chạy thật, chọn một timestamp mới được cố định theo nanosecond và dùng **cùng timestamp** cho hai lần ghi A/B.

1. **Ghi A:** một point với `temperature_c=23.5,humidity_pct=60i` ở `site=hn,device=s1`.
2. **Ghi B:** cùng measurement/tags/timestamp, nhưng `temperature_c=25.0,battery_pct=91i`.
3. **Truy vấn đúng mốc** bằng InfluxQL (1.x), Flux + `pivot` (2.x) hoặc SQL (3 Core). Ghi lại số hàng, các field xuất hiện và giá trị nhiệt độ.
4. **Ghi C ở timestamp mới:** kiểm tra query lấy được point của phút tiếp theo riêng biệt.
5. **Đổi tag `device=s2` nhưng giữ time:** kiểm tra đây là nguồn khác, một identity khác.
6. **Lặp lại A/B với dữ liệu và bảng thử mới** nếu muốn quan sát 3 Core: ghi chú rằng một vài lần thấy 25.0 **không** chứng minh “last write wins”.

Gợi ý form ghi kết quả để so sánh:

| Điều cần kiểm tra | TSM 1.x/2.x | InfluxDB 3 Core |
| --- | --- | --- |
| A và B có cùng identity không? | Có | Có |
| Field `humidity_pct` từ A còn không? | Có | Field set được hợp nhất |
| Field `battery_pct` từ B có không? | Có | Field set được hợp nhất |
| `temperature_c` cuối chắc là 25.0 không? | **Có**, theo hành vi ghi field mới thắng | **Không** |
| C ở timestamp khác có tạo point riêng không? | Có | Có |
| Thêm tag `device=s2` có tạo identity riêng không? | Có | Có |

### Chẩn đoán khi kết quả không đúng kỳ vọng

Nếu không có điểm nào: xác minh bucket/database, retention, token, write response, precision và khoảng query. Nếu vẫn có hai hàng: kiểm tra **mọi tag** có thật sự giống nhau, measurement/table có đúng không, timestamp có cùng precision không. Nếu trường nhiệt độ bị thiếu, kiểm tra field name (phân biệt chữ hoa), kiểu dữ liệu và write errors. Nếu trong 3 Core giá trị trùng field khác kỳ vọng, đó có thể là hành vi ghi đè không tất định **đã được tài liệu cảnh báo**, không phải bằng chứng query sai.

## 11. Câu hỏi ôn tập có đáp án

**Câu 1.** Hai point có measurement `environment`, tags và timestamp giống hệt, một point ghi `temperature_c=20`, point kia ghi `humidity_pct=55`. Trùng khóa không?  
**Đáp án:** Có. Chúng có cùng identity vì field không tham gia khóa; field sets được hợp nhất. Số field khác nhau không tự tạo hai point.

**Câu 2.** Trong InfluxDB 2.x OSS TSM, ghi `temperature_c=20.0`, rồi `temperature_c=25.0` với cùng identity. Kết quả?  
**Đáp án:** 25.0 thắng vì field mới ghi thay giá trị field cũ; nếu có field khác không ghi lại thì field ấy vẫn được giữ.

**Câu 3.** Trong InfluxDB 3 Core, thêm `revision=2i` như **field** vào point có time/tags cũ có giữ chắc `status` mới?  
**Đáp án:** Không. Identity không đổi; cả `status` và `revision` có thể tranh chấp khi overwrite trùng khóa. Chọn append-only có timestamp mới hoặc disambiguator thực sự trong tag set.

**Câu 4.** Vì sao hai phép đo tại 00:00:00.1 và 00:00:00.8 dễ mất dữ liệu khi collector chỉ ghi timestamp đến giây?  
**Đáp án:** Chúng bị làm tròn về cùng `00:00:00`; nếu measurement/tags giống nhau thì trùng khóa, gây ghi đè hoặc kết quả không tất định.

**Câu 5.** Có nên thêm tag request UUID ngẫu nhiên cho từng lần retry?  
**Đáp án:** Không. Retry của cùng event phải tái sử dụng **ID ổn định**; UUID mới tạo identity mới, đồng thời làm cardinality rất lớn trên TSM. Cần xem mục tiêu dữ liệu trước khi thêm tag ID.

**Câu 6.** Đã bật `processors.dedup` trong Telegraf mà dashboard báo lâu không có point mới, dù cảm biến hoạt động. Vì sao?  
**Đáp án:** Processor có thể đã lọc các metric liên tiếp có field values không đổi; cần kiểm tra quy tắc freshness, heartbeat và mục tiêu có cần mỗi mẫu định kỳ hay không.

**Câu 7.** Có thể xem `COUNT(*)` của table trong InfluxDB 3 là số lần HTTP POST đã gửi không?  
**Đáp án:** Không. Một request có thể chứa nhiều point; các request retry có thể trùng key; một số point không được ghi vì lỗi; và dedup làm số hàng không tương ứng số request.

## 12. Checklist thiết kế dữ liệu tránh mất lịch sử

- Quy định **measurement/table, tags và timestamp** từ câu hỏi truy vấn; chọn đủ tag nguồn để hai thiết bị thực không dùng chung identity.
- Xác định **event time**, write precision và chính sách đồng bộ clock; giữ timestamp gốc cố định qua retry.
- Nếu cần **một snapshot hoàn chỉnh**, gom fields có liên hệ trước khi ghi; kiểm soát writer nào có quyền cập nhật field nào.
- Nếu cần **lịch sử các thay đổi**, lưu append-only và truy vấn latest theo thứ tự thời gian/phiên bản; không dùng overwrite trong InfluxDB 3 Core làm state store.
- Nếu cần **giữ hai sự kiện cùng thời điểm**, chọn disambiguator ổn định và đánh giá cardinality hoặc hệ thống lưu event chuyên dụng.
- Kiểm tra retention, lỗi kiểu dữ liệu, lỗi write/partial write và độ trễ ingest; đặt cảnh báo về **mất dữ liệu** riêng với cảnh báo **giá trị đo vượt ngưỡng**.

## Tài liệu tham khảo chính thức

1. **[1]** [InfluxDB 1 OSS — Frequently asked questions: duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/). Xác nhận identity và phép hợp field, field mới thắng.
2. **[2]** [InfluxDB 2 OSS — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/). Ví dụ union field set và cách giữ hai điểm bằng tag hoặc timestamp khác.
3. **[3]** [InfluxDB 3 Core — Line protocol reference: duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/). Xác nhận overwrite không tất định, chống thiết kế latest-value bằng cách ghi đè và khuyến nghị append-only.
4. **[4]** [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/). Cơ chế chọn precision của write API native và các endpoint tương thích.
5. **[5]** [Telegraf — Dedup Processor Plugin](https://docs.influxdata.com/telegraf/v1/processor-plugins/dedup/). Phạm vi lọc những metrics có field values lặp lại và `dedup_interval`.
6. [InfluxDB 2 OSS — Line protocol syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/). Measurement, tag set, field set, timestamp và field type.
7. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/). Truy vấn dữ liệu table qua `WHERE`, `ORDER BY` và `LIMIT`.
