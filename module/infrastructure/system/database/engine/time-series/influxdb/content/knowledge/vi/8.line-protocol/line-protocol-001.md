# Cấu trúc measurement, tag set, field set và timestamp

> **Chương:** Line Protocol  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn; thực hành thu thập bằng Telegraf, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Line Protocol là gì, dùng lúc nào?

**InfluxDB Line Protocol (LP)** là định dạng văn bản để **ghi một điểm dữ liệu chuỗi thời gian (point)**. Nó mô tả tên measurement (ở InfluxDB 1.x/2.x), hay table (ở InfluxDB 3), các nhãn định danh **tags**, các giá trị quan sát **fields** và **timestamp**. Một dòng văn bản tương ứng với một point; nhiều dòng ngăn cách bằng ký tự xuống dòng `\n` tạo thành một batch.

Thay vì gửi JSON có nhiều tầng, một phép đo môi trường có thể biểu diễn bằng một dòng:

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0,active=true 1735689600000000000
```

Đây là điểm được đo tại **2025-01-01T00:00:00Z**, với:

- **measurement/table:** `environment`;
- **tag set:** `site=hn`, `room=A`, `device=s1`;
- **field set:** `temperature_c=24.5`, `humidity_pct=61.0`, `active=true`;
- **timestamp:** `1735689600000000000` nếu đơn vị là **nanosecond**.

Line Protocol là **định dạng ghi**, không phải ngôn ngữ để `SELECT`/`WHERE`. Khi đã lưu, bạn truy vấn bằng **InfluxQL (1.x), Flux (2.x), SQL hoặc InfluxQL (3 Core)** theo engine và API tương ứng. Cùng cú pháp line protocol cơ bản được dùng qua nhiều thế hệ InfluxDB nhưng **mô hình lưu trữ, quy tắc schema và trùng point có khác biệt**. <sup>[1]–[3]</sup>

Sau bài này bạn có thể tự viết, đọc, kiểm tra và gửi một point không nhầm lẫn giữa measurement, tags, fields và timestamp; hiểu các lỗi parser và precision thường làm hỏng dữ liệu; biết khi nào nên đổi schema hay thời điểm ghi để bảo toàn quan sát.

## 2. Ngữ pháp: một point là một dòng, có hai dấu cách phân cách

Cấu trúc tổng quát:

```text
<measurement>[,<tag_key>=<tag_value>[,<tag_key>=<tag_value>]...]
  <field_key>=<field_value>[,<field_key>=<field_value>]...
  [<unix_timestamp>]
```

**Lưu ý:** ba hàng trên chỉ để nhìn rõ các phần. Khi **ghi một point thực**, chúng **nằm trên cùng một dòng** và được ngăn bằng khoảng trắng, không dùng newline như cách định dạng trên.

```text
measurement[,tag_key=tag_value,...] field_key=field_value[,field_key=field_value,...] [timestamp]
|------ nhóm measurement + tags ----| |---- field set ---------|  |- time -|
                      khoảng trắng 1                khoảng trắng 2 (nếu có)
```

| Phần | Bắt buộc? | Định dạng | Vai trò |
| --- | :---: | --- | --- |
| Measurement/table | **Có** | Một tên (string, theo quy tắc đặt tên) | Nhóm dữ liệu; `cpu`, `environment`, `job_event` |
| Tag set | Không | Các cặp `key=value` nối bằng dấu phẩy, ngay sau measurement | Dimension để lọc/nhóm, phân biệt point |
| Field set | **Có** | Một hoặc nhiều cặp `key=value`, nối dấu phẩy | Giá trị có kiểu (float/int/uint/string/bool) |
| Timestamp | Không | Số nguyên epoch Unix, đơn vị theo write API/precision | Thời điểm của point; nếu bỏ thì server dùng đồng hồ server UTC |

Đọc dòng mẫu từ **trái sang phải**:

```text
environment,site=hn,room=A temperature_c=24.5,ok=true 1735689600000000000
-----------|-------------| --------------------------| -------------------
measurement   tag set                  field set                 timestamp
```

**Dấu phẩy** phân tách các cặp tags hoặc các cặp fields **trong từng nhóm**. **Dấu cách không escape đầu tiên** ngăn measurement/tags với field set; dấu cách không escape tiếp theo ngăn field set với timestamp. Không có dấu phẩy trước field set, không có dấu phẩy sau timestamp. Trong line protocol chuẩn, **không thêm dấu cách xung quanh dấu bằng hoặc dấu phẩy**.

### Một số dạng hợp lệ

```text
# Không có tag, có timestamp
power watts=320.5 1735689600000000000

# Có tag và nhiều field, có timestamp
power,device=pdu1,rack=R01 watts=320.5,amps=1.46,healthy=true 1735689600000000000

# Có tag, không ghi timestamp: server gán giờ nhận
power,device=pdu1 watts=320.5
```

Các dòng mở đầu bằng `#` là **chú thích trong minh họa** (theo reference, comment ở đầu dòng được bỏ qua). Khi gửi qua ứng dụng hoặc client không chắc hỗ trợ comments, nên truyền chỉ những dòng dữ liệu. Một dòng chứa measurement nhưng **không có bất kỳ field nào** là không hợp lệ.

### Line Protocol không phải CSV, JSON hay SQL

- `environment,site=hn` **không** phải hai cột CSV: dấu phẩy ở đây nằm trong phần measurement/tag set.
- `temperature_c=24.5` **không** là `WHERE`, `SET` hay `INSERT`; đó là cặp field key/value theo cú pháp LP.
- `"sensor started"` là **field string** nếu xuất hiện sau field key; không viết object JSON như `{"temperature_c":24.5}` vào line protocol.
- `\n` chia **hai point**. Newline không được dùng bên trong tag value hoặc field string value.

## 3. Measurement (hoặc table): tên nhóm phép đo

Trong InfluxDB **1.x/2.x**, `measurement` là tập những point có cùng loại phép đo, tương tự khái niệm tên bảng nhưng không đồng nhất với một relational table. Trong **InfluxDB 3 Core/Enterprise**, tài liệu gọi phần đầu dòng là **table**; khi ghi line protocol, tên table nằm đúng chỗ tên measurement như trước.

```text
cpu,host=app01 usage_idle=92.3 1735689600000000000
disk,host=app01,device=sda free_bytes=4294967296i 1735689600000000000
environment,site=hn,room=A temperature_c=24.5 1735689600000000000
```

Ba dòng trên thuộc **ba measurement/table khác nhau**: `cpu`, `disk` và `environment`. Hãy chọn tên phản ánh **loại phép đo** và cấu trúc cột, không gắn timestamp hoặc tên từng thiết bị vào tên measurement:

| Không nên | Nên dùng | Tại sao? |
| --- | --- | --- |
| `cpu_app01`, `cpu_app02` | `cpu,host=app01` / `cpu,host=app02` | Có thể query tất cả hosts trong cùng measurement |
| `temp_2025_01_01` | `environment,site=hn temperature_c=...` | Thời gian thuộc timestamp và retention, không thuộc tên table |
| `all_metrics` cho CPU, nhiệt độ, mạng | `cpu`, `environment`, `net_interface` khi field sets khác nhau | Tránh table quá rộng, thưa; query dễ hiểu |

Tên measurement/table **phân biệt hoa thường**: `cpu` và `CPU` khác tên. Không mặc định measurement sẽ được tạo ở mọi phiên bản theo cùng quy tắc: InfluxDB 3 Core thường **implicit schema** khi ghi lần đầu, trong khi Enterprise có chế độ **explicit schema** buộc khai báo table và columns trước; nếu tên chưa được phép, write bị từ chối.

**Đặt tên tương thích:** dùng `snake_case`, chữ/số và dấu gạch dưới. InfluxDB 3 Core có ràng buộc tên table, tag key, field key bắt đầu bằng chữ/số và chỉ dùng các ký tự chữ/số, `-`, `_`. Các bản InfluxDB cũ có thể cho phép tên chứa ký tự đặc biệt nếu escape, nhưng **hợp lệ cú pháp LP không bảo đảm hợp lệ schema InfluxDB 3**. Tránh tên lẫn đơn vị tùy tiện và tránh trùng tên cột hệ thống như `time`.

## 4. Tag set: ngữ cảnh lọc và định danh point

**Tag** là cặp `key=value`, trong đó **cả key và value là chuỗi**. Các tag nằm **liền sau measurement**, ngăn bằng dấu phẩy:

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5 1735689600000000000
             |------ tag set ------|
```

Đọc thành: measurement `environment`, site `hn`, room `A`, device `s1`. Giá trị tag `room=A` là string `"A"` về mặt dữ liệu, nhưng **không bọc dấu ngoặc kép trong LP**: `room=A` là cú pháp chuẩn.

### 4.1. Tag set có thể vắng mặt

```text
electricity price_usd_per_kwh=0.14 1735689600000000000
```

Dòng này vẫn là point hợp lệ: measurement `electricity`, field `price_usd_per_kwh`, timestamp đầy đủ. Tuy nhiên, với metrics nhiều nguồn, thiếu tag định danh `device` hoặc `host` có thể khiến các point ở **cùng timestamp** trở nên không phân biệt được.

### 4.2. Tag khác field ở điều gì?

| Tag | Field |
| --- | --- |
| Dùng để mô tả nguồn, nơi đặt, nhóm phân loại; `site=hn` | Dùng để lưu số đo, sự kiện, trạng thái; `temperature_c=24.5` |
| Giá trị **luôn là string** | Giá trị có kiểu: float, signed/unsigned int, bool, string |
| Tham gia **khóa định danh point** cùng measurement/table và timestamp | **Không** tham gia khóa định danh point |
| Thường dùng lọc/nhóm `WHERE site='hn'` / `GROUP BY site` | Thường dùng `AVG`, `SUM`, `MAX`, cảnh báo vượt ngưỡng |
| Tag thay đổi có thể tạo series/key khác | Field value thay đổi tại cùng key/time có thể thành ghi trùng |
| Tag values quá phân tán có thể tăng cardinality trong TSM | Field liên tục như nhiệt độ không nên biến thành tag |

Trong InfluxDB 1.x/2.x TSM, các tag values có cardinality cực cao (`request_id` mới cho mỗi request) làm tăng số series và chi phí index. InfluxDB 3 xử lý cardinality tốt hơn, nhưng nhiều **tag columns**, quá nhiều table hoặc nhiều group giá trị vẫn có chi phí; hãy thiết kế theo truy vấn thực tế. `device=s1` là tag hợp lý để tránh trùng nguồn. `temperature_c=24.5` nên là field vì đây là số đo cần tính toán.

### 4.3. Thứ tự tag và point identity

```text
environment,site=hn,device=s1 temperature_c=24.5 1735689600000000000
environment,device=s1,site=hn humidity_pct=61.0 1735689600000000000
```

Hai dòng có **cùng measurement, cùng tập tag cặp key/value, cùng timestamp** dù thứ tự viết tags ngược nhau, nên là **điểm trùng khóa**; thêm field không làm point mới. Trong TSM 1.x/2.x, field sets được hợp nhất và nếu trùng field key thì giá trị của lần ghi mới thắng. Ở 3 Core, field sets được hợp nhất nhưng **nếu trùng field key, hệ thống không cam kết lần ghi sau thắng**; nên dùng append-only với timestamp/sự kiện khác khi cần giữ lịch sử. <sup>[1]–[3]</sup>

Lưu ý **thứ tự tag vật lý** lại là vấn đề khác: trong InfluxDB 3, thứ tự tag khi tạo table/first write có ý nghĩa với sort key. Đổi thứ tự tag ở point sau **không** thay đổi sort key table; vì vậy cần phối hợp tag ordering từ trước khi ingest và không dùng mẹo “đảo thứ tự tag” để tạo point mới.

## 5. Field set: dữ liệu có kiểu, phải có ít nhất một field

Phần sau **khoảng trắng đầu tiên** là field set. Mỗi field gồm `field_key=field_value`; nhiều fields ngăn bằng dấu phẩy **không có space**:

```text
environment,site=hn temperature_c=24.5,humidity_pct=61.0,is_online=true,battery_pct=95i 1735689600000000000
                    |--------------- field set ----------------------------|
```

Không được viết `environment,site=hn 1735689600000000000` vì parser sẽ thấy timestamp ở nơi phải có **ít nhất một cặp field**. Một point có thể có nhiều field nếu chúng cùng một quan sát/time và nguồn; điều này giúp giữ các giá trị có liên quan trong một point.

### 5.1. Các kiểu field và hậu tố nhận diện

| Loại | LP ví dụ | Cách hiểu | Ví dụ ứng dụng |
| --- | --- | --- | --- |
| **Float64** | `temperature_c=24.5`, `ratio=1`, `load=1.2e3` | **Mặc định** đối với số không có hậu tố; `1` là float, không phải int | Nhiệt độ, CPU usage, latency thống kê |
| **Int64 có dấu** | `count=42i`, `delta=-8i` | Hậu tố **`i`** sau số | Bộ đếm ký số, số lượng hàng đợi |
| **UInt64 không dấu** | `rx_bytes=4294967296u` | Hậu tố **`u`**; chỉ các giá trị không âm | Bộ đếm mạng/dung lượng rất lớn |
| **Bool** | `connected=true`, `ok=t`, `fault=FALSE` | `true/false`, `t/f` và các biến thể hoa thường được hỗ trợ | Trạng thái sensor/health |
| **String** | `state="running"`, `message="door opened"` | Giá trị string **phải bọc ngoặc kép** `"..."` | Trạng thái, thông điệp sự kiện |

```text
# Các ví dụ field set độc lập
metric temperature_c=25.0 1735689600000000000
metric count=25i 1735689600000000000
metric bytes_total=25u 1735689600000000000
metric healthy=true 1735689600000000000
metric status="active" 1735689600000000000
```

Những dòng ví dụ bên trên dùng cùng measurement và time **để minh họa cú pháp mỗi kiểu**; không nên gửi đồng loạt như một bài kiểm thử kiểu cột chưa lên kế hoạch, vì chúng có chung key point và sẽ hợp nhất fields. Nếu kiểm tra từng kiểu trên schema InfluxDB 3, dùng riêng table thử hoặc một dòng chứa toàn bộ fields.

### 5.2. Bốn lỗi kiểu thường gặp

**Lỗi 1 — bỏ hậu tố `i`:** `count=25` là **float64**, `count=25i` mới là **int64**. Điều này quan trọng với counters và schema đã cố định. `25u` là uint64 và không được dùng cho số âm.

**Lỗi 2 — trích dẫn số/bool như string:** `temperature_c="25.0"` và `healthy="true"` là **strings**, không phải float và boolean. Khi đó phép `AVG` hoặc so sánh số có thể bị từ chối hoặc cho kết quả không mong muốn. **String luôn dùng dấu ngoặc kép; số/bool thì không**.

**Lỗi 3 — dùng dấu nháy đơn cho string:** `status='running'` **không** phải cách viết field string hợp lệ; viết `status="running"`. Dấu nháy đơn/dấu nháy kép đặt quanh measurement/tag key/tag value có thể bị hiểu như **ký tự thuộc tên/giá trị**, gây lỗi tên lạ hoặc query sai. Không dùng dấu ngoặc kép kiểu CSV quanh tag.

**Lỗi 4 — tự đổi type field sau khi đã ghi:** `temperature_c=25.0` rồi sau đó `temperature_c=25i` là chuyển float sang int. Ở TSM 1.x/2.x việc đổi kiểu trong cùng shard có thể gây **field type conflict**; ở InfluxDB 3, một cột field đã có kiểu thì ghi kiểu khác bị từ chối. Chốt kiểu/đơn vị từ khi thiết kế.

### 5.3. Kiểu field không chứa thời gian của point

Bạn có thể ghi một string mô tả ngày (`note="2025-01-01"`), nhưng đó vẫn chỉ là **field string**, không tự động trở thành timestamp. Thời điểm chính của point phải nằm ở **phần timestamp cuối dòng**; nếu cần lưu một thời gian thứ hai như `ingested_at` hoặc `deadline`, phải quyết định kiểu/đơn vị trong schema và query một cách nhất quán.

## 6. Timestamp: số nguyên epoch, không phải chuỗi ngày ISO

Timestamp ở cuối dòng là **số nguyên epoch Unix** đại diện thời điểm theo UTC. Nó có thể bị bỏ qua; khi đó InfluxDB tự gán **thời gian hệ thống của máy chủ khi nhận/ghi**. Nếu metrics được cảm biến đo trước khi mạng đưa dữ liệu đến server, nên **ghi event time** từ nguồn vào timestamp để phản ánh đúng thời gian quan sát.

### 6.1. Cùng một thời điểm, bốn đơn vị thường gặp

Mốc **2025-01-01T00:00:00Z** có biểu diễn:

| Precision | Timestamp số nguyên | Độ phân giải |
| --- | ---: | --- |
| `s` — second | `1735689600` | 1 giây |
| `ms` — millisecond | `1735689600000` | 1 mili giây |
| `us` hoặc `u` — microsecond | `1735689600000000` | 1 micro giây |
| `ns` — nanosecond | `1735689600000000000` | 1 nano giây |

Các giá trị trên chỉ tương đương khi **write API được thông báo đúng precision**. Chỉ copy `1735689600` và ghi vào endpoint mặc định **nanosecond** của InfluxDB 1.x/2.x sẽ dẫn tới một timestamp **gần Unix epoch 1970**, không phải năm 2025; kết quả query “hôm nay” trống dù parser chấp nhận dòng.

Ví dụ line protocol với timestamp **giây**:

```text
environment,site=hn temperature_c=24.5 1735689600
```

Muốn point ở năm 2025 phải chọn **precision=s** khi ghi qua endpoint hỗ trợ. Còn với nanosecond:

```text
environment,site=hn temperature_c=24.5 1735689600000000000
```

chọn **precision=ns**. Đối với InfluxDB 3 Core, endpoint native `/api/v3/write_lp` mặc định có thể **auto-detect** precision từ **độ lớn số**; trong khi endpoints tương thích `/write` và `/api/v2/write` mặc định nanosecond và **không auto-detect**. Khi yêu cầu chính xác, nên gửi explicit precision thay vì dựa vào đoán độ dài. <sup>[3], [4]</sup>

### 6.2. Độ chính xác, thời gian địa phương và dữ liệu đến muộn

**Unix epoch là trục thời gian UTC**, nên không cộng 7 giờ vào timestamp chỉ vì cảm biến ở Hà Nội. Khi người dùng hỏi “ngày 01/01 tại Việt Nam”, hãy chuyển khoảng ngày địa phương `Asia/Ho_Chi_Minh` sang UTC để query. Ví dụ ngày 01/01/2025 (giờ Việt Nam) tương ứng khoảng **`[2024-12-31T17:00:00Z, 2025-01-01T17:00:00Z)`**.

Nếu Telegraf đo lúc 10:00:00 nhưng mất mạng đến 10:00:30 mới gửi, việc **không có timestamp** có thể khiến server ghi point tại 10:00:30, làm sai biểu đồ và cửa sổ cảnh báo. Khi nguồn có event time hợp lệ, giữ nguyên mốc đó qua buffering và retry; nếu một nguồn không cung cấp timestamp, cần ghi rõ số đo là **thời điểm collector nhận**, không giả vờ đó là thời điểm sự kiện xảy ra.

Đừng làm tròn timestamp xuống giây trong khi cảm biến gửi nhiều mẫu mỗi giây: nhiều point có cùng measurement/tags/giây sẽ trở thành **trùng khóa**, gây mất tính độc lập của quan sát. Đừng tự cộng thêm 1 nano giây để tránh trùng mà không đánh giá việc thay đổi thời điểm nghiệp vụ.

### 6.3. Ký hiệu `[start, end)` khi query

Các cửa sổ nửa mở giúp dữ liệu tại mốc chia chỉ thuộc một cửa sổ:

```text
[00:00, 00:05)   -> lấy đúng 00:00, loại đúng 00:05
[00:05, 00:10)   -> lấy đúng 00:05, loại đúng 00:10
```

Vì vậy phần timestamp của point 00:05 ảnh hưởng trực tiếp `COUNT`, `MEAN` và cảnh báo. Viết `time >= start AND time < end` trong InfluxQL/SQL hoặc `range(start:..., stop:...)` trong Flux. Không thay `< end` bằng `<= end - 1ms` nếu source có nano giây.

## 7. Escaping và dấu nháy: khác nhau theo vị trí của ký tự

Line Protocol là **whitespace-sensitive**. Một dấu phẩy, bằng hoặc khoảng trắng không được escape đúng có thể đổi cấu trúc parser; một dấu nháy bọc sai vị trí có thể biến **giá trị số** thành **string** hoặc biến **tên field** thành một tên khác. Không có một quy tắc escape chung cho mọi phần dòng.

| Vị trí | Ký tự phải escape bằng `\` | Ví dụ ngắn | Chú ý |
| --- | --- | --- | --- |
| Measurement (các đời LP cho phép) | Dấu phẩy `,`; khoảng trắng | `room\ temp` | V3 có **ràng buộc tên** nghiêm hơn; nên tránh tên chứa dấu cách |
| Tag key | Dấu phẩy `,`, bằng `=`, khoảng trắng | `sensor\ id=s1` | Chọn khóa `sensor_id` để tương thích v3 |
| Tag value | Dấu phẩy `,`, bằng `=`, khoảng trắng | `site=Ha\ Noi` | Không dùng ngoặc kép để “gom” tag value |
| Field key | Dấu phẩy `,`, bằng `=`, khoảng trắng | `motor\ speed=250i` | Tên `motor_speed` đơn giản hơn |
| **Field string value** | Dấu ngoặc kép `"` và backslash `\` | `note="say \"hello\""` | Chuỗi vốn đã bọc bởi `"..."` |
| Field dạng số hoặc bool | Không bọc ngoặc kép | `temperature_c=25.0` | Bọc `"25.0"` sẽ thành string |
| Timestamp | Không bọc ngoặc kép | `1735689600000000000` | Không là chuỗi RFC3339 |

Trong bảng ở trên, `\` dùng để chỉ **ký tự backslash đặt ngay trước ký tự cần escape**. Ví dụ:

```text
# Một tag value có khoảng trắng; nhãn sau parse là "Ha Noi":
environment,site=Ha\ Noi temperature_c=25.0 1735689600000000000

# Tag value có dấu phẩy và bằng:
environment,site=hn,location=building\,2\=east temperature_c=25.0 1735689600000000000

# Dấu ngoặc kép BÊN TRONG field string và đường dẫn chứa backslash:
device_event,device=s1 message="Sensor said \"alarm\"",path="C:\\logs" 1735689600000000000
```

Các dòng có backslash minh họa đúng **ký tự của line protocol**. Nếu bạn tạo payload từ một chuỗi trong Python, JavaScript, PowerShell, TOML hoặc JSON, mỗi ngôn ngữ có **lớp escaping riêng**. Ví dụ ký tự `\` trong JavaScript string literal có thể cần viết `\\` trước khi dữ liệu trở thành payload LP. Đừng trộn escape JSON với escape LP trong cùng một phép biến đổi, kẻo server nhận sai dữ liệu.

### 7.1. Tag value và field string value không giống nhau

So sánh hai dòng:

```text
system_state,device=s1,status=active count=1i 1735689600000000000
system_state,device=s1 status="active",count=1i 1735689600000000000
```

Ở dòng 1, `status=active` là **tag** vì nó nằm trước khoảng trắng đầu tiên. Ở dòng 2, `status="active"` là **field string** vì nằm sau khoảng trắng ấy. Bạn không thể chỉ đổi dấu nháy mà biến tag thành field: phải **đặt đúng vị trí**.

Trường hợp không nên:

```text
# Sai ý đồ: dấu nháy có thể trở thành một phần của tag value
system_state,device="s1" status="active" 1735689600000000000

# Sai ý đồ: temperature_c trở thành field STRING, không phải FLOAT
environment,site=hn temperature_c="25.0" 1735689600000000000
```

Tài liệu 1.x/2.x cho biết dấu nháy quanh measurement/tag keys/tag values không hoạt động như CSV; nó được xem như **ký tự trong tên/giá trị**. Ở 3.x, ràng buộc đặt tên có thể khiến một số ký tự thậm chí bị từ chối. Cách viết bền vững nhất là giữ identifier đơn giản và chỉ bọc **field string values**.

### 7.2. Không nhét newline vào một giá trị

```text
# Mỗi dòng sau đại diện một POINT khác nhau:
environment,site=hn temperature_c=24.5 1735689600000000000
environment,site=hn temperature_c=24.8 1735689660000000000
```

Newline `\n` phân tách point, không phải một ký tự có thể nhét nguyên xi vào giữa tag value hoặc field string. Nếu message từ sensor có nhiều dòng, hãy chuẩn hóa thành một dòng biểu diễn (ví dụ dùng chuỗi `"\\n"` để lưu ký hiệu xuống dòng nếu nghiệp vụ chấp nhận) hoặc tách thông tin ra nhiều trường/sự kiện, có kiểm chứng cách producer và consumer diễn giải. Nên gửi payload encoded UTF-8 và dùng LF (`0x0A`) nhất quán; không dựa vào việc các API xử lý CRLF hay newline khác theo cùng một cách.

## 8. Phân tích một dòng đầy đủ từng bước

Xét một point kết hợp **metrics, cảm biến và tình trạng thiết bị**:

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0,battery_pct=95i,is_online=true,status="normal" 1735689600000000000
```

### Bước 1 — Cắt tại dấu cách không escape đầu tiên

Phần trước dấu cách:

```text
environment,site=hn,room=A,device=s1
```

Trong phần này, token trước dấu phẩy đầu là measurement `environment`; ba token sau là tags:

| Tag key | Tag value |
| --- | --- |
| `site` | `hn` |
| `room` | `A` |
| `device` | `s1` |

Tags mang cùng tập giá trị dù chúng được liệt kê theo thứ tự khác; **thay tag value** mới thay key logic. Vì vậy, điểm cùng time nhưng `device=s2` là **điểm riêng**.

### Bước 2 — Cắt tại dấu cách không escape kế tiếp

Phần giữa hai dấu cách:

```text
temperature_c=24.5,humidity_pct=61.0,battery_pct=95i,is_online=true,status="normal"
```

Parser phân tích các cặp field:

| Field key | Giá trị sau parse | Kiểu |
| --- | --- | --- |
| `temperature_c` | 24.5 | Float64 |
| `humidity_pct` | 61.0 | Float64 |
| `battery_pct` | 95 | Int64 |
| `is_online` | true | Boolean |
| `status` | normal | String |

Nếu bạn gửi `battery_pct=95` thay vì `95i`, số 95 vẫn chính xác về số học nhưng **kiểu schema sẽ là Float64**. Nếu phần mềm quản trị yêu cầu một field integer, nên sửa producer trước khi table được tạo, thay vì để hai producer ghi không đồng nhất.

### Bước 3 — Diễn giải timestamp theo precision của write API

```text
1735689600000000000
```

Nếu precision=ns, đây là **2025-01-01T00:00:00Z**. Nếu timestamp không được gửi, server sẽ tự chọn thời điểm nhận. Không suy timestamp từ ký tự `device=s1` hoặc thứ tự dòng trong batch.

### Bước 4 — Xác định điều kiện trùng point

Identity nội bộ (giản lược, trong cùng nơi lưu trữ):

```text
key = (measurement/table,
       {site=hn, room=A, device=s1},
       2025-01-01T00:00:00Z)
```

Field set **không tham gia** identity. Hai dòng có thể trùng key dù field set khác nhau; quy tắc merge/overwrite cần áp dụng **đúng phiên bản**. Không dựa vào timestamp đến sau của **request** để kết luận nó là point mới nếu timestamp LP giống nhau.

## 9. Ví dụ theo ba bài toán: metrics, cảm biến, sự kiện

### 9.1. Metrics: CPU sử dụng và bộ đếm

```text
cpu,host=app01,region=ap-southeast-1 usage_user=18.7,usage_system=4.2 1735689600000000000
net_interface,host=app01,interface=eth0 rx_bytes=4294967296u,tx_bytes=123456789u 1735689600000000000
```

`usage_user`/`usage_system` là float percentages để lấy `AVG`/`MAX`. `rx_bytes`/`tx_bytes` là unsigned counters và nên tính tốc độ bằng hiệu giữa các mẫu theo thời gian, chú ý **counter reset** khi host restart. Host và interface là tags để không gộp các nguồn khác nhau. Thay `rx_bytes` bằng tag sẽ làm mỗi giá trị bộ đếm tạo tag value/series mới, không phù hợp cho aggregation.

### 9.2. Cảm biến: nhiệt độ và độ ẩm cùng một lần đo

```text
environment,site=hn,room=A,device=s1 temperature_c=24.5,humidity_pct=61.0,battery_pct=95i 1735689600000000000
environment,site=hn,room=A,device=s1 temperature_c=24.7,humidity_pct=60.5,battery_pct=95i 1735689660000000000
```

Hai dòng có tags giống nhưng timestamp cách nhau **60 giây** nên là hai quan sát khác nhau. Đưa các field đồng thời của một phép đo vào **cùng point** làm query biểu đồ dễ hơn, nhưng không có nghĩa các field không thay đổi giữa hai phép đo phải bị bỏ: nếu cần theo dõi freshness, phải tiếp tục ghi mẫu hoặc có cơ chế heartbeat rõ ràng.

### 9.3. Sự kiện: cảnh báo cửa mở

```text
door_event,site=hn,door=front type="opened",duration_ms=120i,severity="info" 1735689600000000000
door_event,site=hn,door=front type="closed",duration_ms=95i,severity="info" 1735689660000000000
```

`door` là tag phân loại/định danh cửa; `type`, `severity` là field string khi dùng để mô tả sự kiện. Nếu hai sự kiện thực có **cùng timestamp, cùng tags** thì có thể **trùng khóa**, khiến chỉ còn một point logic. Với event streams cần lưu tất cả sự kiện và lịch sử chỉnh sửa, chọn định danh sự kiện ổn định trong tag set hoặc một event store phù hợp; cân nhắc **cardinality** ở hệ 1.x/2.x TSM. Không tạo tag ngẫu nhiên ở **mỗi lần retry**, vì retry cùng sự kiện sẽ không còn cùng key và đếm trùng.

### 9.4. Đặc trưng khác nhau khi ghi trùng

Giả sử có hai request:

```text
environment,site=hn,device=s1 temperature_c=24.5,humidity_pct=61.0 1735689600000000000
environment,site=hn,device=s1 temperature_c=25.0,battery_pct=95i 1735689600000000000
```

| Engine | Kết quả với point cùng measurement/tags/time |
| --- | --- |
| **InfluxDB 1.x/2.x OSS (TSM)** | Hợp field set; `humidity_pct=61.0` từ lần đầu, `battery_pct=95` từ lần sau, **`temperature_c=25.0` của lần ghi mới thắng** khi field key trùng |
| **InfluxDB 3 Core** | Hợp field set; nhưng **không có bảo đảm `temperature_c=25.0` thắng**; có thể thấy 24.5 hoặc 25.0 tùy quá trình xử lý/snapshot/compaction |

Nội dung này ảnh hưởng trực tiếp đến logic **alert và latest-state**. Đặc biệt ở InfluxDB 3 Core, không dùng hai lần ghi cùng timestamp để cập nhật trạng thái rồi tin vào `last write wins`. Dùng **append-only** với timestamp mới, hoặc kiến trúc lưu revision thích hợp nếu cần lịch sử. <sup>[3]</sup>

## 10. Một định dạng LP, các endpoint ghi và precision khác nhau

Line Protocol **không phải một HTTP endpoint duy nhất**. Tùy phiên bản và dịch vụ, cùng nội dung text được gửi đến các API khác nhau, nơi lưu có tên **database** hoặc **bucket**, cùng cơ chế token/username khác nhau.

### 10.1. InfluxDB 1.x OSS: `/write` và database

Giả sử database `lab_metrics` đã được tạo trên server 1.x, và auth phù hợp đã được cấu hình. Lệnh minh họa Bash (lab local không có auth):

```bash
curl --request POST \
  "http://127.0.0.1:8086/write?db=lab_metrics&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary 'environment,site=hn,room=A temperature_c=24.5 1735689600000000000'
```

URL này dùng tham số **`db`** để chọn database và **`precision=ns`** để đọc timestamp nanosecond. Nếu database chưa tồn tại, InfluxDB 1.x có thể trả lỗi không tìm thấy database. Cơ chế xác thực 1.x khác token tổ chức của 2.x; **không** gửi mật khẩu thật vào ví dụ hoặc command được commit lên repo.

### 10.2. InfluxDB 2.x OSS: `/api/v2/write` và bucket

Ví dụ với organization `ops`, bucket `lab_metrics`, token ghi được:

```bash
curl --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=ops&bucket=lab_metrics&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'environment,site=hn,room=A temperature_c=24.5 1735689600000000000'
```

Các giá trị `ops`/`lab_metrics` chỉ là minh họa. Trong môi trường thực dùng token **write** có quyền trên đúng bucket, không đặt secret trực tiếp trong Markdown, command history hoặc ảnh terminal.

### 10.3. InfluxDB 3 Core: native `/api/v3/write_lp`

Ví dụ khi database `lab_metrics` đã tồn tại trong InfluxDB 3 Core, server tại localhost `8181`, bearer token được cấp quyền ghi:

```bash
curl --request POST \
  "http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'environment,site=hn,room=A temperature_c=24.5 1735689600000000000'
```

**Cần phân biệt ba API trên cùng InfluxDB 3 Core:**

| Endpoint InfluxDB 3 | Tên tham số nơi lưu | Precision mặc định | Ghi chú |
| --- | --- | --- | --- |
| `/write` (v1 compatible) | `db` | Nanosecond | Tương thích **ghi** với client v1 |
| `/api/v2/write` (v2 compatible) | `bucket` (được ánh xạ sang database) | Nanosecond | Tương thích **ghi** với client v2/Telegraf |
| `/api/v3/write_lp` (native) | `db` | **Auto** theo độ lớn timestamp | Có `accept_partial`; đặt precision rõ khi cần |

Mặc định native v3 `accept_partial=true` có thể **ghi các dòng hợp lệ và từ chối dòng lỗi trong cùng batch** rồi trả mã HTTP báo lỗi. Đặt `accept_partial=false` trong lab khi muốn **một dòng sai làm cả batch bị từ chối**, dễ đối soát số point đã thực sự ghi. API v2-compatible không hỗ trợ partial write theo cách native v3. Không suy từ mã 400 rằng **không dòng nào được lưu** nếu dùng native v3 với partial enabled. <sup>[4]</sup>

Đây là cú pháp **Bash**; với Windows PowerShell cần chú ý `curl` có thể là alias của `Invoke-WebRequest` ở một số bản Windows PowerShell, nên sử dụng `curl.exe` hoặc `Invoke-RestMethod` với tham số đúng thay vì copy nguyên cú pháp Bash. Không cần chạy thử trên production để học parser.

### 10.4. Telegraf: agent tạo LP, output quyết định write API

Telegraf thu thập metrics định kỳ từ plugin input, tạo measurement, tags, fields và timestamp của metrics, rồi gửi qua output được cấu hình. Ví dụ input CPU đơn giản:

```toml
[[inputs.cpu]]
  percpu = false
  totalcpu = true
```

Các output tương ứng với sản phẩm:

| Đích | Output Telegraf thường dùng | Nơi lưu và auth |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | Database, user/password nếu có |
| InfluxDB 2.x OSS | `[[outputs.influxdb_v2]]` | Organization, bucket, token |
| InfluxDB 3 Core/Enterprise, Telegraf bản hỗ trợ | `[[outputs.influxdb_v3]]` | Database, token và native v3 API |
| InfluxDB 3 qua API write compatible v2 | `[[outputs.influxdb_v2]]` với cấu hình tương thích | `bucket` ở config ánh xạ sang database |

Trong Telegraf, đặt `precision`, `interval`, tên measurements/tags và kiểu field nhất quán để không tự gây collision ở timestamp. `telegraf --test` chủ yếu kiểm tra **input xuất metrics**, không chứng minh output đã gửi/ghi thành công; phải kiểm tra logs output, HTTP response và query kết quả từ database/bucket.

## 11. Truy vấn kiểm chứng point vừa ghi theo từng phiên bản

Giả sử database hoặc bucket đã có point `environment,site=hn,room=A temperature_c=24.5 1735689600000000000`. Dùng khoảng thời gian cố định **[00:00, 00:01) ngày 01/01/2025 UTC** để tránh query dữ liệu ngoài khoảng vì timestamp của ví dụ là lịch sử.

**InfluxDB 1.x OSS — InfluxQL:**

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
  AND "site" = 'hn'
  AND "room" = 'A'
```

**InfluxDB 2.x OSS — Flux:**

```flux
from(bucket: "lab_metrics")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.room == "A")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> keep(columns: ["_time", "_value"])
```

**InfluxDB 3 Core — SQL:**

```sql
SELECT time, site, room, temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:01:00Z'
  AND site = 'hn'
  AND room = 'A'
ORDER BY time;
```

**Khác nhau trong query không đổi định dạng ghi LP.** Ở 2.x Flux field name xuất hiện trong cột `_field`, field value trong `_value`. Ở 3 Core SQL các field và tags xuất hiện như **cột table**. Ở 1.x InfluxQL query trông như SQL nhưng dùng cú pháp/time functions riêng. Một query không trả hàng có thể do retention đã xóa dữ liệu 2025, chưa ingest, nhầm database/bucket hoặc dùng sai precision, **không phải** lập tức do thiếu field.

## 12. Bảng chẩn đoán lỗi Line Protocol ngoài thực tế

| Dòng dữ liệu hoặc hiện tượng | Nguyên nhân gốc | Cách sửa |
| --- | --- | --- |
| `environment,site=hn temperature_c=25.0 1735689600000000000` | **Hợp lệ**, field float và timestamp ns | Kiểm tra query range và retention nếu không thấy dữ liệu |
| `environment,site=hn 1735689600000000000` | Thiếu `field_key=field_value`; timestamp nằm ở vị trí field | Thêm field bắt buộc |
| `environment,site=hn temperature_c=25.0, humidity_pct=61.0 1735689600000000000` | Có dấu cách sau dấu phẩy giữa hai fields | Bỏ space: `...,humidity_pct=61.0` |
| `environment,site=Ha Noi temperature_c=25.0 ...` | Space trong tag value chưa escape, cắt nhầm vùng tag | Dùng `site=Ha\ Noi` hoặc chuẩn hóa giá trị `ha_noi` |
| `environment,site="hn" temperature_c=25.0 ...` | Dấu ngoặc kép không phải cách bọc tag value | Dùng `site=hn`; kiểm tag có vô tình chứa dấu `"` không |
| `environment count=25` rồi mong int64 | Số không có hậu tố `i` là float64 | Gửi `count=25i` từ đầu (nếu chưa cố định schema khác) |
| `environment ok="true"` | Field `ok` là string | Dùng `ok=true` để có boolean |
| `environment state='ready'` | Field string không dùng dấu nháy đơn | Dùng `state="ready"` |
| `environment ... temperature_c=25i` nhưng cột đang float | Xung đột kiểu field đã tồn tại | Gửi `temperature_c=25.0` hoặc migrate schema đúng |
| Ghi timestamp `1735689600` vào `precision=ns` | Gắn sai đơn vị, point gần 1970 | Ghi `precision=s` hoặc timestamp ns tương ứng |
| Ghi 100 samples nhưng query chỉ thấy 1 point/time | Measurement/tags/timestamp bị trùng do làm tròn hoặc thiếu dimension nguồn | Tăng precision đúng với quan sát; thêm tag định danh ổn định |
| API v3 trả 400 nhưng có một phần dữ liệu | `accept_partial=true` chấp nhận các dòng hợp lệ | Đọc response lỗi; dùng `accept_partial=false` khi cần all-or-nothing |
| 3 Core query cho giá trị khác lần ghi cuối | Ghi **trùng key và field name**, overwrite không tất định | Không overwrite cùng key; dùng append-only |
| Data vào đúng bảng nhưng dashboard không có số | Sai `bucket/db`, field name, tags, time window hoặc retention | Query thử đúng timestamp và kiểm logs write |

Các lỗi **parse** được phát hiện trước khi tạo điểm có thể gây cả batch lỗi. Các lỗi **kiểu cột/schema** phụ thuộc database đã tồn tại và cấu hình (InfluxDB 3 implicit/explicit). Khi có nhiều dòng trong request, luôn đọc thông điệp lỗi kèm số dòng/line được từ chối và kiểm API có cho phép partial write hay không.

### Quy trình debug theo thứ tự ưu tiên

1. **Kiểm text payload thật sự** trước khi HTTP gửi: một point đúng một dòng, đủ space, tag/field separators và kí tự escape.
2. **Chọn write API đúng phiên bản**: `/write`, `/api/v2/write` hay `/api/v3/write_lp`; kiểm `db` hoặc `org`/`bucket`.
3. **Xác định precision** theo nguồn; không đoán từ số chữ số nếu có thể đặt explicit.
4. **Kiểm schema**: field mới có kiểu đã mong muốn chưa? V3 có cho tạo table/column ngầm không? Có tên key bị nhầm chữ hoa?
5. **Đọc response và log**: HTTP 204 thường nghĩa là ghi thành công; HTTP 400/422/401/403 cần phân biệt lỗi syntax/schema/token/quyền.
6. **Query lại bằng thời gian tuyệt đối** và lọc đúng measurement/table, tag và field. Nếu còn rỗng, kiểm retention và lỗi ingest từ pipeline.
7. **So sánh số quan sát thực** với số point đã lưu: retry, point trùng key hoặc đổi kiểu đều có thể khiến hai số không giống nhau.

## 13. Bài thực hành tự kiểm tra có đáp án

Cho bộ dữ liệu giả lập trong database/bucket `lab_metrics` (tất cả timestamp dùng nanosecond):

```text
environment,site=hn,room=A,device=s1 temperature_c=20.0,humidity_pct=60.0 1735689600000000000
environment,site=hn,room=A,device=s2 temperature_c=21.0,humidity_pct=61.0 1735689600000000000
environment,site=hn,room=A,device=s1 temperature_c=24.0,humidity_pct=59.0 1735689660000000000
environment,site=hn,room=B,device=s3 temperature_c=27.0,humidity_pct=56.0 1735689660000000000
door_event,site=hn,door=main type="opened",severity="info" 1735689660000000000
```

**Câu 1 — Phân tách point.** Dòng đầu có bao nhiêu measurement, tags, fields và timestamp?  
**Đáp án:** Một measurement `environment`; ba tags `site`, `room`, `device`; hai fields `temperature_c` và `humidity_pct` (đều float); một timestamp `2025-01-01T00:00:00Z`.

**Câu 2 — Identity.** Dòng 1 và dòng 2 trùng point không?  
**Đáp án:** **Không**. Cùng measurement và timestamp nhưng tag `device` khác (`s1`/`s2`). Chúng là hai point riêng cho hai cảm biến trong phòng A.

**Câu 3 — Tổng hợp.** Mean của `temperature_c` cho phòng A ở khoảng `[00:00,00:01)` là bao nhiêu?  
**Đáp án:** Có 20.0 từ s1 và 21.0 từ s2, mean **20.5°C**. Point ở đúng 00:01 không thuộc khoảng này.

**Câu 4 — Dòng sai.** Xem dòng sau:

```text
environment,room=A,device=s1 temperature_c="25.0",healthy="true" 1735689720000000000
```

**Đáp án:** Cú pháp có thể được parser chấp nhận nhưng `temperature_c` và `healthy` đều là **string**. Nếu schema cần Float64/Boolean, sửa thành `temperature_c=25.0,healthy=true`. Đây là lỗi ngữ nghĩa/kiểu dữ liệu, không chỉ lỗi dấu cách.

**Câu 5 — Thiếu tag.** Nhiều thiết bị ở cùng `room=A` gửi point có measurement `environment`, chỉ tag `room=A` và timestamp được làm tròn đến giây. Rủi ro?  
**Đáp án:** Các mẫu từ thiết bị khác nhau có thể có cùng identity, bị hợp nhất/gây tranh chấp field. Thêm tag `device` ổn định và gửi timestamp phù hợp độ phân giải đo thực tế.

**Câu 6 — Precision.** Mốc `1735689600000` với `precision=ms` và `1735689600000000000` với `precision=ns` có phải một thời điểm không?  
**Đáp án:** **Có**, đều là **2025-01-01T00:00:00Z**. Khi một trong hai bị khai báo sai precision, kết quả khác hoặc ngoài phạm vi timestamp hỗ trợ.

**Câu 7 — Escape.** Viết point `environment`, tag `site` mang giá trị `Ha Noi`, field string `message` bằng câu `Sensor said "alarm"` ở timestamp `1735689600000000000`.  
**Đáp án:**

```text
environment,site=Ha\ Noi message="Sensor said \"alarm\"" 1735689600000000000
```

**Câu 8 — Đời InfluxDB.** Hai lần ghi cùng `environment` + `site=hn,device=s1` + timestamp, lần đầu `temperature_c=20.0`, lần sau `temperature_c=25.0`. Có thể nói chắc lần sau thắng ở InfluxDB 3 Core không?  
**Đáp án:** **Không**. 1.x/2.x OSS TSM có hành vi field mới thắng khi trùng key; InfluxDB 3 Core không bảo đảm kết quả ghi đè tất định. Nếu cần quan sát hai thay đổi, dùng timestamp mới hoặc event identity thích hợp, không phụ thuộc thứ tự HTTP requests.

**Câu 9 — Phân biệt LP và query.** Khi query với Flux 2.x, muốn lấy `temperature_c` của `environment`, lọc thế nào?  
**Đáp án:** Lọc `_measurement == "environment"` và `_field == "temperature_c"` trong phạm vi `range()`, thêm tag filters `site`/`room` nếu cần. Trong InfluxDB 3 SQL, `temperature_c` là cột riêng trong table `environment`.

**Câu 10 — Telegraf.** `telegraf --test` in ra metrics CPU nhưng SQL của database trống. Có thể khẳng định Telegraf đã ghi point không?  
**Đáp án:** **Không**. Chế độ test chứng minh input đọc được metrics, không đủ chứng minh output gửi thành công. Cần kiểm token/database/endpoint, logs write, timestamp, retention và query đúng table.

## 14. Checklist trước khi ghi dữ liệu production

1. **Một dòng = một point.** Tên measurement/table và ít nhất một field phải có; tags và timestamp tùy chọn.
2. **Rõ hai khoảng trắng phân tách.** Không để dấu cách thừa bên trong tag/field lists, không ghép nhiều points thành một dòng.
3. **Tags là strings** để định danh/lọc; fields là typed values để tính toán hoặc ghi trạng thái. Chọn tags đủ phân biệt các nguồn quan sát.
4. **Chốt kiểu field:** float mặc định, `i` cho int64, `u` cho uint64, bool không quotes, string dùng dấu `"..."`.
5. **Escape theo vị trí:** dấu phẩy/bằng/khoảng trắng trong tag identifiers/values, ngoặc kép và backslash trong string field; ưu tiên identifiers đơn giản, hợp lệ với sản phẩm đích.
6. **Timestamp là epoch Unix.** Chỉ rõ precision và giữ event time từ nguồn nếu cần; không phụ thuộc đồng hồ của request khi tái gửi.
7. **Không tin overwrite trên InfluxDB 3 Core.** Dùng append-only hoặc revision/event identity khi cần lịch sử và latest-state tất định.
8. **Kiểm write API và nơi lưu** theo InfluxDB 1.x (database), 2.x (org/bucket), 3 Core (database/table). Query với ngôn ngữ phù hợp sau ingest.
9. **Phân biệt một request với một point đã lưu.** Batch, retry, partial write, collision và retention có thể làm số request khác số points.
10. **Thực hành an toàn:** dùng bucket/database lab và timestamps còn trong retention; tránh ghi dữ liệu giả vào measurement phục vụ cảnh báo thật.

### Tài liệu tham khảo chính thức

1. **[1]** [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): cú pháp measurement, tag/field sets, timestamp, escape và kiểu dữ liệu.
2. **[2]** [InfluxDB 2 OSS — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): định dạng LP, type suffixes, comments, quotes và khác biệt query.
3. **[3]** [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): table name, hạn chế tên, type, timestamp, duplicate point và overwrite không tất định.
4. **[4]** [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): endpoints tương thích v1/v2, native `/api/v3/write_lp`, precision default/auto và `accept_partial`.
5. [InfluxDB 2 OSS — Write data](https://docs.influxdata.com/influxdb/v2/get-started/write/): ghi point vào bucket và truy vấn kiểm tra.
6. [InfluxDB 3 Core — Get started with write](https://docs.influxdata.com/influxdb3/core/get-started/write/): thực hành line protocol trên database/table.
7. [InfluxDB 3 Enterprise — Line protocol](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/): cú pháp LP trong Enterprise và các giới hạn schema có liên quan.

**Tóm tắt:** Nhìn một dòng Line Protocol từ **trái sang phải**: *measurement/table* xác định nhóm dữ liệu; *tag set* mô tả và phân biệt nguồn; *field set* chứa ít nhất một giá trị đo có kiểu; *timestamp* xác định thời điểm. Viết đúng **dấu cách, escape, kiểu field và precision** sẽ ngăn phần lớn lỗi ingest. Đọc đúng **phiên bản InfluxDB và write endpoint** sẽ ngăn lỗi logic nghiêm trọng như mất số đo do trùng khóa hoặc ghi timestamp sai thời điểm.
