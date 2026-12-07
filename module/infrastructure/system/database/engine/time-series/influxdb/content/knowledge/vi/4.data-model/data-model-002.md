# Point, timestamp, tag set và field set

## Mục tiêu bài học

InfluxDB thuộc nhóm cơ sở dữ liệu chuỗi thời gian, thường nhận những quan sát được gắn thời điểm như CPU của máy chủ, nhiệt độ cảm biến, trạng thái thiết bị hoặc sự kiện vận hành. Để ghi dữ liệu đúng, người học cần hiểu **một point là gì**, **timestamp định vị thời điểm nào**, **tag set mô tả ngữ cảnh gì**, và **field set chứa giá trị đo nào**. Bốn khái niệm này liên hệ trực tiếp đến khả năng truy vấn, lưu giữ, cảnh báo và hiệu năng khi dữ liệu được đưa vào bằng Telegraf.

Trong module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, bài này tập trung vào **mô hình dữ liệu** của một điểm đo. Cú pháp minh họa là **InfluxDB Line Protocol**, dùng ở nhiều thế hệ InfluxDB; tên nơi lưu trữ và ngôn ngữ truy vấn sẽ được chỉ rõ theo từng nhánh, tránh trộn lẫn InfluxDB 1/2 với InfluxDB 3.

Sau bài học, bạn có thể:

1. Tách một dòng Line Protocol thành measurement/table, tag set, field set và timestamp.
2. Giải thích **series key** khác **định danh một point** như thế nào, và khi nào hai lần ghi đụng cùng point.
3. Chọn đúng **tags** cho thông tin cần lọc/nhóm, **fields** cho giá trị đo, và kiểu dữ liệu phù hợp.
4. Ghi đúng độ chính xác của timestamp, phân biệt thời điểm xảy ra sự kiện với thời điểm server nhận dữ liệu.
5. Phân biệt hành vi ghi point trùng ở InfluxDB 1/2 và InfluxDB 3 Core, cùng các rủi ro vận hành.

## 1. Một point là đơn vị quan sát có thời gian

Xét thiết bị cảm biến `sensor-07` đặt tại `factory-a`. Lúc 00:00:00 UTC ngày 01/01/2025, nó đo nhiệt độ 27,4 °C, độ ẩm 61%, pin 3740 mV và trạng thái hoạt động bình thường. Biểu diễn một **point** bằng Line Protocol:

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_mv=3740i,ok=true 1735689600000000000
```

Tách dòng này thành bốn phần:

| Thành phần | Giá trị từ ví dụ | Vai trò |
|---|---|---|
| **Measurement / table** | `environment` | Nhóm dữ liệu cùng loại. InfluxDB 1/2 thường gọi là **measurement**; InfluxDB 3 thường gọi là **table** |
| **Tag set** | `device_id=sensor-07,site=factory-a` | Tập các cặp khóa–giá trị **chuỗi**, mô tả nguồn và ngữ cảnh quan sát; **không bắt buộc** |
| **Field set** | `temperature_c=27.4,humidity_pct=61.0,battery_mv=3740i,ok=true` | Tập các cặp khóa–giá trị đo; **bắt buộc có ít nhất một field** |
| **Timestamp** | `1735689600000000000` | Thời điểm quan sát, Unix epoch **nanosecond**; **có thể bỏ** để server gán thời gian nhận |

Giải thích cụ thể:

- **`environment`** là tên logic của nhóm quan sát, không phải tên database/bucket.
- **`device_id` và `site`** là **tag keys**; `sensor-07` và `factory-a` là **tag values**, đều được xử lý như chuỗi.
- **`temperature_c`, `humidity_pct`, `battery_mv` và `ok`** là **field keys**. Các field values lần lượt có kiểu float, float, signed integer và Boolean; hậu tố `i` đánh dấu integer.
- **Timestamp** gắn với toàn bộ point. Dù có bốn fields, đây vẫn là **một dòng ghi, một point** tại cùng thời điểm và cùng tag set.

**Không cần mỗi field một point.** Các giá trị liên quan đến cùng sự kiện đo, cùng bộ tags và cùng timestamp thường nên ghi trong **một field set**. Nếu nhiệt độ và độ ẩm đến từ hai bộ cảm biến khác nhau, hãy cân nhắc series/table khác hoặc tag phân biệt nguồn; không buộc chúng vào một quan sát giả tạo.

### Cú pháp Line Protocol tổng quát

```text
<measurement_or_table>[,<tag_key>=<tag_value>[,...]] <field_key>=<field_value>[,<field_key>=<field_value>...] [<unix_timestamp>]
```

Dấu cách **không escape đầu tiên** phân tách measurement+tags và fields. Dấu cách **không escape tiếp theo**, nếu có, phân tách fields và timestamp. Các cặp tag hoặc field được ngăn bằng dấu phẩy `,`, cặp khóa–giá trị dùng dấu `=`. Mỗi dòng kết thúc bằng LF (`\n`) biểu thị một point; nhiều dòng là một batch.

```text
# 1 point không có tag, timestamp do server gán:
cpu usage=19.5

# 1 point có hai tag, hai field, timestamp tường minh (nanosecond):
cpu,host=web-01,region=ap-southeast-1 usage=19.5,cores=8i 1735689600000000000

# 2 point cùng measurement/tag set nhưng khác thời điểm:
cpu,host=web-01 usage=19.5 1735689600000000000
cpu,host=web-01 usage=21.0 1735689660000000000
```

Các dòng bắt đầu bằng `#` là chú thích trong Line Protocol. Khi thực hành với công cụ gửi HTTP, hãy gửi các dòng dữ liệu không có comment nếu client hoặc hệ thống trung gian không xử lý comment như mong đợi.

## 2. Tag set: ngữ cảnh nhận diện và nhóm dữ liệu

**Tag set** là tập các cặp `tag_key=tag_value` được gắn với point. Tags phù hợp cho **định danh nguồn**, **nhãn phân loại tương đối ổn định** và **điều kiện lọc/nhóm thường xuyên**.

| Hệ thống | Tags hợp lý | Lý do |
|---|---|---|
| Metrics máy chủ | `host=web-01`, `region=ap-southeast-1`, `env=prod` | Lọc CPU theo host, so sánh giữa môi trường/khu vực |
| Cảm biến | `device_id=sensor-07`, `site=factory-a`, `line=line-2` | Xem lịch sử của một thiết bị hoặc khu vực |
| Sự kiện | `service=payment`, `severity=warning` | Thống kê số sự kiện theo service/mức độ |

**Tag values luôn là chuỗi**, ngay cả khi trông giống số hoặc Boolean:

```text
sensor,device_id=007,enabled=true temperature_c=26.8
```

Ở đây `007` không phải integer 7; `enabled=true` trong phần tags là **chuỗi `"true"` về mặt ngữ nghĩa**. Trái lại, `temperature_c=26.8` trong field set là **float**.

Điều cần phân biệt:

- **Tag set là tập**, nên hai cách viết `host=web-01,env=prod` và `env=prod,host=web-01` về mặt logic mang cùng khóa và giá trị; hãy **sắp thứ tự tag keys ổn định** (thường theo thứ tự chữ cái) để dễ tạo dữ liệu nhất quán và có lợi cho xử lý/nén.
- **Tag key/tag value phân biệt hoa thường**: `host` khác `Host`; `prod` khác `Prod`.
- **Tag có thể vắng mặt**; không phải point nào cũng cần đủ tags của measurement. Khi thiếu tag, không tự suy nó bằng một giá trị khác.
- **Không dùng tag value rỗng**; nếu không có giá trị, nên bỏ tag. Đừng tạo `site=` để diễn đạt “không biết địa điểm”.
- Trong InfluxDB 1/2 với bộ máy **TSM**, tags được lập chỉ mục, nên có thể lọc theo tag hiệu quả. Nhưng số tổ hợp tag quá lớn gây tăng **series cardinality** và chi phí chỉ mục/bộ nhớ. InfluxDB 3 có cấu trúc lưu trữ và tối ưu cardinality khác; đừng áp nguyên giới hạn/rủi ro index của v1/v2 cho v3.

### Tag set khác series key như thế nào?

**Series key** trong mô hình chuỗi thời gian InfluxDB TSM được xác định bởi:

```text
series_key = measurement + tập các (tag_key, tag_value)
```

Ví dụ:

```text
cpu,env=prod,host=web-01 usage=10.2 1735689600000000000
cpu,host=web-01,env=prod usage=11.4 1735689660000000000
cpu,env=prod,host=web-02 usage=15.9 1735689600000000000
```

Hai dòng đầu **cùng một series key** dù thứ tự tags bị đảo; dòng thứ ba **series khác** vì `host` khác. Một series chứa nhiều điểm theo thời gian. Với InfluxDB 3, có thể hình dung **cùng tập tags trên một table** là nhóm quan sát cùng đối tượng; **primary key của hàng** dựa trên **tag set + timestamp** (trong phạm vi table).

## 3. Field set: các đại lượng và trạng thái được ghi lại

**Field set** chứa một hoặc nhiều cặp `field_key=field_value`. Khác tags, fields cho phép các giá trị **số, chuỗi và Boolean**. Fields thường biến thiên theo thời gian; ví dụ công suất, nhiệt độ, trạng thái kết nối hoặc thông báo lỗi.

| Cách viết field | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| `temperature_c=27.4` | Float 64-bit | Số đo liên tục |
| `packets=1200i` | Signed integer 64-bit | Bộ đếm nguyên |
| `counter=1200u` | Unsigned integer 64-bit ở phiên bản hỗ trợ | Bộ đếm không âm |
| `enabled=true` | Boolean | Cờ đúng/sai |
| `state="running"` | String | Trạng thái dạng văn bản |
| `ratio=1.25e-3` | Float | Số thực dạng khoa học |

Điểm dễ sai:

- `voltage=5` **mặc định là float**, còn `voltage=5i` là signed integer. Đừng nhầm cú pháp `=5` với integer.
- `active="true"` là **string**; `active=true` mới là **Boolean**.
- `firmware="2.4.1"` là string có dấu ngoặc kép. Với phần fields, string không được bỏ dấu ngoặc kép như tag value.
- Giá trị bị thiếu **không tự biến thành 0**. Line Protocol không có literal `NULL` chung để ghi giá trị field rỗng; thông thường bỏ field tương ứng, và ở kết quả truy vấn cột có thể xuất hiện `null` tại hàng đó.
- Không được ghi point chỉ có measurement/tags mà **không có field**.

Ví dụ cùng một measurement có số lượng fields khác nhau theo từng mẫu:

```text
sensor,device_id=sensor-07 temperature_c=27.4,humidity_pct=61.0 1735689600000000000
sensor,device_id=sensor-07 temperature_c=27.7 1735689660000000000
```

Point thứ hai không chứa `humidity_pct`; điều đó có nghĩa **không ghi nhận độ ẩm ở lần đo này**, khác với “độ ẩm bằng 0” và cũng khác “giữ giá trị 61.0”. Ở kết quả dạng bảng rộng, ô tương ứng có thể là `null`.

### Chọn tag hay field?

Hãy bắt đầu từ câu hỏi **“Có thường xuyên lọc/nhóm các point theo thuộc tính này không?”**, sau đó xem tính ổn định và mức độ phân biệt giá trị:

| Thuộc tính | Khuyến nghị ban đầu | Lý do / ngoại lệ |
|---|---|---|
| `host`, `site`, `device_id` | Tag | Xác định thiết bị hay nguồn cần truy vấn |
| `temperature_c`, `cpu_usage_pct` | Field | Đại lượng liên tục thay đổi |
| `severity` trong log sự kiện | Tag nếu số nhãn ít và hay lọc | Thống kê/lọc theo mức độ |
| `message` với nội dung tự do | Field string | Đa dạng giá trị, không hữu ích làm series tag |
| `request_id`, `event_id` duy nhất | Cân nhắc kỹ theo sản phẩm | Nếu là tag, có thể tạo series cardinality rất lớn trong TSM v1/v2; nếu là field, **không phân biệt point trùng timestamp** |
| `status` của máy | Có thể tag hoặc field | Tag nếu nhóm theo trạng thái là nhu cầu chính; field nếu muốn lưu giá trị trạng thái như số liệu quan sát |

**Không có luật tuyệt đối** “ID luôn là tag” hoặc “chuỗi luôn là field”. Mô hình phù hợp phụ thuộc **cách truy vấn**, cardinality dự kiến và engine thực tế. Tránh đưa từng timestamp hay giá trị số đo liên tục vào tags.

## 4. Timestamp: thời điểm quan sát, không chỉ là một con số dài

**Timestamp** của point là thời điểm quan sát trên trục thời gian. InfluxDB lưu trữ thời điểm theo Unix epoch, tham chiếu UTC. **Một point có một timestamp** dù có nhiều fields; nó không mang timezone riêng như một thuộc tính phân biệt dữ liệu.

Ví dụ cùng một thời điểm 01/01/2025 00:00:00 UTC:

| Precision gửi | Số nguyên trong Line Protocol | Cách đọc |
|---|---:|---|
| `s` / second | `1735689600` | Unix seconds |
| `ms` / millisecond | `1735689600000` | Unix milliseconds |
| `us` / microsecond | `1735689600000000` | Unix microseconds |
| `ns` / nanosecond | `1735689600000000000` | Unix nanoseconds |

**Số chữ số không tự mang đơn vị**. Để tránh lỗi, truyền **precision cùng request**; v1/v2 write API thường mặc định `ns`, còn **native write API v3** có thể tự đoán từ độ lớn timestamp (`precision=auto`). Dùng precision tường minh vẫn an toàn hơn, đặc biệt với timestamp gần epoch hoặc dữ liệu lịch sử. Cả InfluxDB 1/2 và 3 đều biểu diễn timestamp với độ phân giải tới nanosecond, nhưng **cú pháp đặt precision trên endpoint khác nhau**.

### Timestamp tùy chọn nhưng luôn phải có trong dữ liệu đã lưu

```text
# Không ghi timestamp: server lấy thời gian tại thời điểm ghi
cpu,host=web-01 usage=15.0

# Ghi timestamp tường minh của thời điểm cảm biến đo
cpu,host=web-01 usage=15.0 1735689600000000000
```

Không ghi timestamp đặc biệt nguy hiểm với hệ thống **gửi trễ**. Ví dụ cảm biến ngoại tuyến đo lúc 09:00, đến 10:30 mới kết nối lại. Nếu point không có timestamp, database gán **10:30** theo thời điểm nhận; báo cáo sự kiện theo thời điểm đo sẽ sai. Nếu cần phân tích độ trễ, có thể thêm `ingested_at` hoặc `received_at` như **field** phù hợp, nhưng point timestamp nên phản ánh **event time** đã thống nhất trong hợp đồng dữ liệu.

Thực hành tốt:

1. Đồng bộ đồng hồ thiết bị/agent bằng NTP hoặc cơ chế phù hợp; chuẩn hóa timestamp sang UTC trước khi ghi.
2. Với Telegraf, xác nhận processor/input có giữ timestamp gốc hay để agent sinh timestamp.
3. Dùng **độ phân giải tối thiểu đủ phân biệt các sự kiện**; nanosecond giả không biến dữ liệu đo mỗi phút thành dữ liệu chính xác nanosecond.
4. Tránh **timestamp tương lai** do lệch đồng hồ, hoặc điểm quá cũ nằm ngoài retention; điều này khiến dashboard/cảnh báo tưởng dữ liệu đã mất.
5. Với v3 Core, nếu dùng timestamp lịch sử, chú ý **giới hạn phạm vi truy vấn lịch sử** của bản Core đang chạy; các ví dụ timestamp cố định ở 2025 ở bài này chỉ để hiểu dữ liệu, không bảo đảm query theo thời gian hiện tại sẽ trả chúng.

### Precision đặt ở API, không nằm trong chuỗi timestamp

Cùng một chuỗi số có thể biểu diễn thời gian rất khác:

```text
# Khi precision=s:
cpu,host=web-01 usage=21.7 1735689600

# Khi precision=ns:
cpu,host=web-01 usage=21.7 1735689600000000000
```

Trong v2, một request thường là `POST /api/v2/write?org=...&bucket=...&precision=s`. Trong **InfluxDB 3 Core**, native API là `POST /api/v3/write_lp?db=...&precision=second`; API v1/v2 tương thích có các tên precision riêng (`s`, `ms`, `us`, `ns`). Không sao chép máy móc `precision=second` từ native v3 sang endpoint v2.

## 5. Định danh point và xử lý ghi trùng

Một trong những hiểu lầm quan trọng nhất là nghĩ rằng **field key là một phần của khóa phân biệt point**. Trong logic Line Protocol, trên cùng nơi lưu trữ và measurement/table:

```text
identity_of_point = (measurement_or_table, tag_set, timestamp)

series_key          = (measurement_or_table, tag_set)
```

**Field set là nội dung của point, không phải khóa để tạo point độc lập khi timestamp trùng.** Nơi lưu trữ như database/bucket là phạm vi chứa dữ liệu và vẫn cần ghi rõ khi so sánh hai điểm thuộc môi trường khác nhau.

### Minh họa ba trường hợp

```text
# A: s-01, T0
sensor,device_id=s-01,site=a temperature_c=25.5,battery_pct=88.0 1735689600000000000

# B: s-01, T1: cùng series, point KHÁC A vì timestamp khác
sensor,device_id=s-01,site=a temperature_c=25.7 1735689660000000000

# C: s-02, T0: point KHÁC A vì tag device_id khác
sensor,device_id=s-02,site=a temperature_c=23.1 1735689600000000000

# D: s-01, T0: ĐỤNG identity của A dù field khác
sensor,site=a,device_id=s-01 humidity_pct=59.0 1735689600000000000
```

Có **hai series keys** (s-01 và s-02) và **ba định danh point khác nhau** (s-01/T0, s-01/T1, s-02/T0). Dòng D có thứ tự tag khác A nhưng **không tạo ra point thứ tư độc lập**.

### Điều quan trọng: hành vi trùng point tùy thế hệ

| Nhánh | Hai lần ghi cùng measurement/table + tag set + timestamp |
|---|---|
| **InfluxDB 1.x / 2 OSS, TSM** | Field sets được **hợp nhất**; nếu cùng field key có giá trị khác, **giá trị lần ghi mới thắng** theo semantics ghi trùng tài liệu TSM |
| **InfluxDB 3 Core** | Có thể hợp nhất field sets, nhưng **ghi đè một field trùng không xác định chắc giá trị nào được giữ**; kết quả có thể phụ thuộc buffer, flush, compaction và thứ tự xử lý |
| **Các sản phẩm InfluxDB 3 khác** | Cần kiểm tra đúng tài liệu product/phiên bản/engine; **không mặc định** “last write wins” khi di trú từ TSM |

Ví dụ xung đột:

```text
cpu,host=web-01 usage=18.0,cores=8i 1735689600000000000
cpu,host=web-01 usage=22.0 1735689600000000000
```

- Với **TSM v1/v2**, kết quả sau hai lần ghi là point tại thời điểm đó với `usage=22.0` và `cores=8i`.
- Với **InfluxDB 3 Core**, **không được đặt nghiệp vụ phụ thuộc `usage=22.0` sau ghi trùng**; có thể quan sát phiên bản khác tùy quá trình xử lý. Bổ sung một `version=2i` trong **field set** cũng không làm point trở thành duy nhất.

Đối với cảm biến/sự kiện cần bảo toàn từng cập nhật, **ưu tiên ghi append-only với timestamp khác nhau**. Nếu hai sự kiện cùng thời điểm (độ phân giải đã chọn), phải có một cách định danh phù hợp với yêu cầu đọc và đặc tính cardinality của engine. Đừng dùng cơ chế ghi trùng như một phép **UPDATE** đáng tin cậy trên InfluxDB 3 Core.

## 6. Kiểu dữ liệu, escaping và quy ước tên

Line Protocol rất gọn nhưng **nhạy với khoảng trắng và dấu phân cách**. Một lỗi escape có thể làm hỏng cách parser chia tag set/field set hoặc khiến giá trị bị hiểu sai kiểu.

### 6.1. Trường hợp đúng và sai

| Dòng dữ liệu | Phân tích |
|---|---|
| `cpu,host=web-01 usage=25.5` | Hợp lệ; tag host, field float usage, timestamp server gán |
| `cpu,host=web-01 usage=25i` | Hợp lệ; field signed integer |
| `cpu,host=web-01 state="degraded"` | Hợp lệ; field string có quote |
| `cpu,host=web-01 state=degraded` | **Sai**: field string thiếu double quotes |
| `cpu,host=web-01 active=true` | Hợp lệ; Boolean |
| `cpu,host=web-01 active="true"` | Hợp lệ về cú pháp nhưng là **string**, không phải Boolean |
| `cpu,host=web-01` | **Sai**: thiếu field set |
| `cpu,host=web-01 usage=25.5,cores=8i` | Hợp lệ; hai fields cách nhau bằng dấu phẩy, không chèn space |

Khi gửi dữ liệu, nếu tên/giá trị có **dấu cách**, **dấu phẩy** hoặc **dấu bằng**, escape bằng dấu `\` ở nơi cần:

```text
# Measurement chứa dấu cách; tag value chứa dấu cách và dấu phẩy:
room\ climate,site=building\ A,device_id=sensor\,07 temperature_c=26.1

# Field string có dấu ngoặc kép nằm trong nội dung:
device_event,device_id=s-01 message="received \"warning\" from sensor"
```

Trong **measurement**, cần escape dấu phẩy và dấu cách; trong **tag key/tag value/field key**, cần escape dấu phẩy, dấu bằng và dấu cách; trong **field string value**, escape dấu `"` và dấu `\`. Đừng đặt dấu ngoặc kép quanh tag value với ý nghĩ đó là string field: `site="factory-a"` trong phần tag có thể làm dấu `"` trở thành **một phần giá trị tag**, tạo tag khác `site=factory-a`.

**Đặt tên đơn giản để giảm lỗi:** ưu tiên tên ASCII ngắn, nhất quán như `temperature_c`, `device_id`, `cpu_usage_pct`. Tránh trùng tên tag key và field key trong một measurement/table; tránh dùng tên dành riêng cho hệ thống. Quy tắc đặt tên **có khác biệt giữa TSM v1/v2 và v3**: chẳng hạn tài liệu InfluxDB 3 Core yêu cầu tên table/tag key/field key bắt đầu bằng chữ hoặc số; các tên bắt đầu bằng `_` có thể vướng namespace hệ thống ở phiên bản cũ.

### 6.2. Kiểu field cần ổn định theo schema

```text
# Đều là field "temperature_c", nhưng hai kiểu khác nhau:
sensor,device_id=s-01 temperature_c=25.4
sensor,device_id=s-01 temperature_c="25.4"
```

Dòng thứ nhất là **float**; dòng thứ hai là **string**. Với **InfluxDB 1/2 TSM**, ghi khác type trong cùng shard có thể bị từ chối bằng lỗi `field type conflict`, trong khi khác shard có những hành vi cần kiểm tra cẩn thận. Với **InfluxDB 3**, schema columns và quy tắc type riêng của engine có thể từ chối các lần ghi không khớp kiểu. Đừng chuyển đổi field giữa chuỗi và số giữa chừng; chuẩn hóa ở đầu nguồn/Telegraf processor để đảm bảo **cùng một field key có cùng một kiểu dữ liệu**.

Nếu cần thay đổi ý nghĩa hoặc đơn vị (ví dụ độ F sang °C), nên dùng một field key mới như `temperature_c`, kèm migration/validation phù hợp; tránh âm thầm đổi đơn vị của `temperature` trên cùng series.

## 7. Cùng point khi lưu vào InfluxDB 1/2 và InfluxDB 3

**Line Protocol là định dạng ghi**, không phải ngôn ngữ truy vấn. Dòng dữ liệu tương tự có thể đến các thế hệ khác nhau, nhưng **đường HTTP, phạm vi lưu trữ và cú pháp truy vấn** khác nhau.

| Nội dung | InfluxDB 1 OSS | InfluxDB 2 OSS | InfluxDB 3 Core |
|---|---|---|---|
| Nơi chứa dữ liệu | **Database + retention policy** | **Organization + bucket** | **Database + table** |
| Tên nhóm dữ liệu | Measurement | Measurement | Table |
| Format ghi | Line Protocol | Line Protocol | Line Protocol |
| API ghi minh họa | `POST /write?db=metrics&precision=s` | `POST /api/v2/write?org=lab&bucket=metrics&precision=s` | `POST /api/v3/write_lp?db=metrics&precision=second` |
| Query chính | **InfluxQL** | **Flux**; có thể InfluxQL tương thích khi cấu hình DBRP | **SQL** / InfluxQL |
| Cách hiển thị | Hàng với `time`, tags và fields | Flux có `_time`, `_measurement`, `_field`, `_value` | SQL hàng với cột `time`, tags và fields |
| Đặc tính index/storage | TSM, series index/TSI | TSM, series index | InfluxDB 3 Core dùng Parquet, bảng dạng cột |

Ví dụ sau dùng **timestamp hiện tại do server gán** để có thể kiểm tra ngay, thay vì gửi dữ liệu mẫu 2025 và tìm trong cửa sổ “1 giờ qua”. Hãy thay URL, token, database/bucket bằng instance đang chạy; **các lệnh ở đây không tự tạo server, database hoặc bucket**.

### Ví dụ A — InfluxDB 1 OSS

```bash
# Lab v1 đã có database "metrics"; cấu hình xác thực theo server thực tế.
curl -i -X POST 'http://127.0.0.1:8086/write?db=metrics' \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=18.5,cores=8i'

# Query InfluxQL đọc các điểm gần đây:
curl -G 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=metrics' \
  --data-urlencode 'q=SELECT "usage_pct","cores" FROM "cpu" WHERE time > now() - 1h'
```

Server v1 có bật xác thực sẽ cần credential/token phù hợp; ví dụ trên **chỉ dành cho localhost lab không bật xác thực**.

### Ví dụ B — InfluxDB 2 OSS

```bash
# LAB_V2_TOKEN được lấy từ secret store và có quyền ghi/đọc bucket.
curl -i -X POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab&bucket=metrics' \
  -H "Authorization: Token $LAB_V2_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=18.5,cores=8i'
```

Truy vấn **Flux** tương ứng:

```flux
from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and r.host == "web-01"
    and r._field == "usage_pct")
```

Trong Flux, một point có hai field keys như `usage_pct` và `cores` thường có thể xuất hiện ở **hai dòng `_field`/`_value` khác nhau**, dù ban đầu chỉ gửi một dòng Line Protocol. Đừng nhầm số dòng Flux hiển thị với số lần ghi point.

### Ví dụ C — InfluxDB 3 Core

```bash
# LAB_V3_TOKEN có quyền ghi/đọc database "metrics" đã tạo.
curl -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=metrics&accept_partial=false' \
  -H "Authorization: Bearer $LAB_V3_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=18.5,cores=8i'

# SQL qua API v3:
curl -G 'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $LAB_V3_TOKEN" \
  --data-urlencode 'db=metrics' \
  --data-urlencode "q=SELECT time, host, env, usage_pct, cores FROM cpu WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 10"
```

InfluxDB 3 Core sử dụng **table `cpu`** với các cột tag/field tương ứng. `accept_partial=false` trong ví dụ v3 yêu cầu từ chối toàn bộ batch nếu có dòng không hợp lệ; mặc định native API v3 có thể **ghi những dòng hợp lệ và trả lỗi partial write**. Đây là điểm quan trọng khi kiểm tra batch gồm nhiều points.

Với **Cloud Serverless, Cloud (TSM), Cloud Dedicated hoặc Enterprise**, hãy tra endpoint/auth/precision của **đúng sản phẩm**; không coi ví dụ Core là API chung cho mọi InfluxDB.

## 8. Ba kiểu dữ liệu thực tế và cách thiết kế point

### 8.1. CPU metrics: một point cho mỗi chu kỳ đo/host

```text
cpu,env=prod,host=web-01,region=ap-southeast-1 usage_user=17.4,usage_system=5.8,cores=8i
```

Tags giúp lọc theo host/region và nhóm trong dashboard; fields là số cần thống kê. Vì Telegraf thường sinh đều đặn mỗi 10 giây, dùng timestamp của mẫu để tính trung bình theo cửa sổ 1 phút. Nếu cần cảnh báo CPU vượt ngưỡng, điều kiện tính trên `usage_user` hoặc tổng giá trị phù hợp, **không** phân loại `usage_user` thành tag.

### 8.2. Cảm biến: phân biệt thời điểm đo và thời điểm gửi

```text
environment,device_id=sensor-07,site=factory-a temperature_c=27.4,humidity_pct=61.0,battery_mv=3740i 1735689600000000000
```

Khi thiết bị offline và gửi lại, giữ timestamp gốc cho đúng trục thời gian. Không lạm dụng việc bỏ timestamp trong luồng backfill. Nếu có nhiều phép đo với tần suất khác nhau, chỉ ghép chúng cùng một point khi thật sự cùng thời điểm/ngữ cảnh quan sát.

### 8.3. Sự kiện: tránh vô tình gộp hai sự kiện

```text
device_event,device_id=sensor-07,severity=warning code="LOW_BATTERY",battery_mv=3400i 1735689600000000000
device_event,device_id=sensor-07,severity=warning code="DISCONNECTED",battery_mv=3400i 1735689600000000000
```

Hai dòng có **cùng measurement, tag set và timestamp**. Vì vậy chúng là **ghi trùng point**, dù `code` là hai field strings khác nhau. Nếu cần lưu **hai sự kiện độc lập**, bảo đảm key/timestamp phân biệt: có thể dùng timestamp chính xác và duy nhất, hoặc bổ sung tag nhận diện sự kiện **sau khi đánh giá ảnh hưởng cardinality** (đặc biệt trên InfluxDB 1/2 TSM). Đưa `event_id` vào **field** mà không đổi tag/timestamp **không giải quyết được** xung đột định danh point.

## 9. Bài tập phân tích một batch nhỏ

Giả sử có các dòng sau (timestamp đều là nanosecond):

```text
room,site=a,device_id=s-01 temp_c=25.5,ok=true 1735689600000000000
room,device_id=s-01,site=a temp_c=25.8 1735689660000000000
room,site=a,device_id=s-02 temp_c=23.1 1735689600000000000
room,device_id=s-01,site=a humidity_pct=59.0 1735689600000000000
```

Tự trả lời trước khi xem lời giải:

1. Có bao nhiêu **dòng Line Protocol**, bao nhiêu **series keys**, bao nhiêu **định danh point**?
2. Dòng nào có **cùng point identity** dù thứ tự tags khác nhau?
3. `temp_c=25.5` là kiểu gì? `ok=true` là kiểu gì? `site=a` có phải là field không?
4. Nếu thay `humidity_pct=59.0` bằng `temp_c=27.0` ở dòng cuối thì có thể kết luận chắc giá trị cuối trong **InfluxDB 3 Core** không?

**Lời giải:**

- Có **4 dòng ghi**, **2 series keys** (`s-01` và `s-02`) và **3 định danh point** (s-01 lúc T0; s-01 lúc T1; s-02 lúc T0).
- Dòng 1 và dòng 4 có **cùng measurement/table, tag set và timestamp**, nên là ghi vào cùng định danh point. Field set không làm chúng khác nhau.
- `temp_c=25.5` là float; `ok=true` là Boolean; `site=a` là tag key/value chuỗi.
- Trong **InfluxDB 3 Core**, **không được coi giá trị của lần ghi sau là kết quả chắc chắn** khi ghi trùng cùng field. Dùng append-only/định danh khác phù hợp với yêu cầu dữ liệu.

## 10. Checklist kiểm tra khi point không xuất hiện hoặc sai dữ liệu

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Server báo lỗi parse line protocol | Thiếu field, chèn space sai vị trí, quên escape `,` hoặc `=` | Tách lần lượt measurement+tags, fields, timestamp; gửi một dòng tối giản |
| Query thiếu dữ liệu hoặc sai giờ | Precision sai, timestamp từ epoch sai, lệch timezone/đồng hồ, retention đã xóa | Ghi rõ `precision`; đổi epoch sang UTC và so với cửa sổ query |
| Bộ đếm ra kiểu float | Quên hậu tố `i`; chuyển type giữa các lần ghi | Kiểm tra dữ liệu gốc và schema của field |
| Hai sự kiện biến thành một | Cùng measurement, tag set, timestamp | Phân biệt định danh; không dùng field khác làm key |
| Một tag không lọc được | Khác hoa/thường, escape sai hoặc thiếu tag | Truy vấn tag keys/values thực tế; đối chiếu byte của Line Protocol |
| TSM tăng memory/cardinality | Đưa request_id/timestamp vào tag | Đánh giá cardinality theo measurement/tag keys; phân loại fields/tags lại |
| Ghi batch v3 báo lỗi nhưng vẫn có vài point | Native v3 `accept_partial=true` mặc định | Đọc lỗi từng dòng; cân nhắc `accept_partial=false` khi muốn atomic validation |
| SQL thấy cột `null` | Point không gửi field ấy | Phân biệt missing với 0/false; đừng tự điền dữ liệu nếu chưa có quy tắc |

**Quy tắc ghi nhớ:** một **point** gồm measurement/table, **tag set** tùy chọn, **field set** bắt buộc và **timestamp**. **Series key = measurement/table + tags**; **point identity = series key + timestamp** trong phạm vi database/bucket. Chọn tags cho chiều lọc/nhóm, fields cho số đo/trạng thái, timestamp cho thời điểm thực sự quan sát; luôn ghi rõ semantics theo phiên bản InfluxDB khi phải xử lý dữ liệu trùng.

## Tài liệu chính thức để đối chiếu

Nội dung và khác biệt phiên bản được đối chiếu với tài liệu InfluxData; chọn trang tương ứng với phiên bản/sản phẩm đang dùng:

1. [InfluxDB 1 OSS — Line Protocol Reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) và [Key Concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — cú pháp point, series, field và timestamp trong TSM v1.
2. [InfluxDB 2 OSS — Data Elements](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/) và [Line Protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — tag set, field set, series key, kiểu dữ liệu và duplicate point trong v2.
3. [InfluxDB 3 Core — Line Protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — cú pháp, type, quote/escape và **giới hạn overwrite không xác định** ở v3 Core.
4. [InfluxDB 3 Core — Schema Design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — primary key gồm tags và timestamp, sự khác biệt cardinality so với TSM.
5. [InfluxDB 3 Core — Write HTTP API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — `precision` theo endpoint, `accept_partial` và trạng thái trả về.

Học chắc bốn thành phần này là nền để đi tiếp sang cách dùng Telegraf, thiết kế schema, truy vấn Flux/SQL/InfluxQL, retention và cảnh báo trong hệ thống đo đạc chuỗi thời gian.
