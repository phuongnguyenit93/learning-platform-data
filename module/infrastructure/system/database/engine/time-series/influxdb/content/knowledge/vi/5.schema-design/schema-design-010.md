# Xử lý thuộc tính tùy chọn và thay đổi kiểu mà vẫn giữ dữ liệu lịch sử

> **Chương:** Thiết kế schema  
> **Phạm vi:** Thiết kế dữ liệu chuỗi thời gian trên InfluxDB cho metrics, cảm biến và sự kiện. Bài học tập trung vào thuộc tính xuất hiện không đều, bổ sung trường theo thời gian, thay đổi kiểu dữ liệu, đọc dữ liệu cũ và triển khai chuyển đổi an toàn. Các điểm khác nhau giữa **InfluxDB 1.x, InfluxDB 2.x (TSM)** và **InfluxDB 3 Core/Enterprise** được nêu rõ để tránh dùng lẫn quy tắc lưu trữ, ngôn ngữ truy vấn và API.

## 1. Bài toán: Schema biến đổi, dữ liệu lịch sử phải còn nguyên ý nghĩa

Một công ty vận hành cảm biến nhiệt độ tại nhiều nhà xưởng. Firmware được nâng cấp qua ba giai đoạn:

| Giai đoạn | Dữ liệu thiết bị có thể gửi | Thay đổi |
| --- | --- | --- |
| V1 | `temperature_c` | Cảm biến đời cũ chỉ có nhiệt độ |
| V2 | `temperature_c`, `humidity_pct` | Thiết bị mới bổ sung độ ẩm |
| V3 | `temperature_c`, `humidity_pct`, `battery_pct`, `quality` | Bổ sung pin và trạng thái chất lượng |

Trong mỗi giai đoạn, không phải thiết bị nào cũng được nâng firmware đồng thời. Có thiết bị đời V3 vẫn tạm thời **không gửi được `battery_pct`** khi lỗi đọc pin. Về sau, một nguồn dữ liệu lại gửi `battery_pct=93i` (integer), trong khi bộ xử lý mới phát ra `battery_pct=93.0` (float). Nếu cùng tên field với kiểu không nhất quán, hệ thống có thể trả lỗi **field type conflict**.

Nhóm phát triển cần đồng thời thỏa mãn bốn yêu cầu:

1. **Không mất dữ liệu cũ:** đồ thị nhiệt độ năm trước vẫn đúng dù thiết bị khi đó chưa đo độ ẩm/pin.
2. **Thêm thông tin mới:** một measurement/table chứa được điểm cũ và điểm mới nếu hình dạng dữ liệu còn hợp lý.
3. **Không đánh tráo ý nghĩa:** `battery_pct` không tồn tại khác với `battery_pct=0`; nhiệt độ °C khác °F.
4. **Không ngừng ingest khi nâng cấp:** dữ liệu đến qua Telegraf, gateway và SDK phải tuân theo hợp đồng kiểu và khả năng tương thích.

Đây là bài toán **schema evolution**: schema mở rộng theo thời gian và ứng dụng vẫn đọc được dữ liệu trước khi mở rộng. “Giữ dữ liệu lịch sử” còn có nghĩa **giữ nguyên ngữ nghĩa lịch sử**: không tự điền giá trị chưa từng quan sát, không ngầm sửa đơn vị hay lấy dữ liệu gửi lại làm một quan sát mới.

### Mục tiêu học tập

Sau bài, bạn có thể xác định trường nào nên **optional**, biểu diễn **missing/null/zero** đúng, thiết kế field có **kiểu ổn định**, xử lý thay đổi kiểu bằng **chuẩn hóa hoặc versioning**, viết truy vấn lịch sử tương ứng với InfluxQL/Flux/SQL và lập kế hoạch **backfill/cutover/rollback** không làm mất dữ liệu cũ.

---

## 2. Quy tắc nền tảng của line protocol và điểm đo

InfluxDB 1.x/2.x/3.x đều có thể nhận **line protocol**, dù mô hình lưu trữ và API khác nhau:

```text
<measurement-or-table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

Ví dụ:

```text
environment,device_id=s01,site=hcm temperature_c=24.5,humidity_pct=61.2,battery_pct=93i 1704067200000000000
```

| Thành phần | Vai trò | Lưu ý khi schema thay đổi |
| --- | --- | --- |
| `environment` | Measurement (1.x/2.x), table (3.x) | Nên đại diện một loại quan sát tương đối đồng nhất |
| `device_id=s01` | Tag định danh nguồn đo | Đổi/thêm tag có thể tạo danh tính series/point khác |
| `site=hcm` | Tag dùng để lọc, nhóm | Tránh đổi quy ước viết giữa các nguồn |
| `temperature_c=24.5` | Field float | Thích hợp tính trung bình, max, min |
| `humidity_pct=61.2` | Field float | Có thể vắng mặt ở firmware cũ |
| `battery_pct=93i` | Field integer | Hậu tố `i` là một phần của cú pháp kiểu |
| `1704067200000000000` | Unix timestamp nanosecond, UTC | Dùng thời điểm quan sát; không ghi bừa thời gian hiện tại |

**Một điểm phải có ít nhất một field hợp lệ.** Không thể dùng riêng measurement/tags/timestamp để lưu một “point rỗng” theo line protocol. Nếu tất cả phép đo đều thất bại, cần quyết định có **sự kiện trạng thái thực** (chẳng hạn `ingest_ok=false`) cần ghi, hay chỉ ghi metric lỗi tại pipeline. Không tạo field giả để lách yêu cầu tối thiểu.

### 2.1. Thiếu field không đồng nghĩa gửi giá trị `null`

Line protocol **không có cú pháp literal `null` để ghi một field có giá trị NULL**. Muốn biểu diễn “không quan sát được pin”, hãy **bỏ field pin** khỏi point và vẫn ghi các fields đo được:

```text
# Đúng: có đo nhiệt độ, chưa có thông tin pin
environment,device_id=s01 temperature_c=24.5 1704067200000000000

# Đúng: đo nhiệt độ và pin bằng 0 phần trăm
environment,device_id=s01 temperature_c=24.5,battery_pct=0i 1704067260000000000

# Sai với ý định ghi null: "null" không phải một kiểu null trong line protocol
environment,device_id=s01 temperature_c=24.5,battery_pct=null 1704067320000000000

# Không phải null: đây là string "null", không phải pin bị thiếu
environment,device_id=s01 temperature_c=24.5,battery_pct="null" 1704067380000000000
```

Các dòng bắt đầu bằng `#` là chú thích trong ví dụ, không phải point cần gửi. Bản ghi thứ ba có field không hợp lệ; bản ghi thứ tư dùng sai **kiểu** và sai **ngữ nghĩa** nếu `battery_pct` là số.

| Trạng thái trong thế giới thực | Biểu diễn gợi ý | Vì sao |
| --- | --- | --- |
| Thiết bị không hỗ trợ cảm biến pin | Bỏ `battery_pct` | Chưa từng có giá trị pin |
| Có đo pin và nhận `0%` | `battery_pct=0i` | Zero là một phép đo hợp lệ |
| Giá trị `false` được đo thật | `alarm=false` | False khác với missing |
| Cảm biến pin bị lỗi đọc | Không ghi `battery_pct`, có thể thêm `battery_read_ok=false` | Phân biệt “không có mẫu” với “mẫu bằng 0” |
| Thông tin không áp dụng cho loại thiết bị | Bỏ field; mô tả trong metadata/schema version | Không phát minh giá trị số |
| Chưa có dữ liệu vì mất mạng | Không có point tương ứng; theo dõi số mẫu dự kiến | Một trường thiếu trên point khác với không có point |

**Cẩn trọng khi ghi lại cùng timestamp:** Với InfluxDB **1.x/2.x TSM**, ghi lại một point nhưng **bỏ** một field cũ **không xóa field đó**; field set được hợp nhất. Do đó không thể dùng cách “ghi lại point mà không có `battery_pct`” để đánh dấu một field cũ thành missing. Muốn hiệu chỉnh/xóa lịch sử phải có quy trình có kiểm soát, không dựa vào việc bỏ key trong lần ghi sau.

### 2.2. Đừng tự thay giá trị thiếu bằng số để cho đẹp biểu đồ

- `0` có thể là thiết bị thực sự bằng 0; dùng để thay missing làm méo **AVG**, **MIN** và cảnh báo.
- `-1` hoặc `9999` là sentinel mang nghĩa riêng; nếu không lọc trước query, chúng làm sai thống kê.
- `fill(previous)` là **giả định** “giá trị cuối còn hiệu lực”, không chứng minh cảm biến tiếp tục đo.
- “Không có dòng nào trong 5 phút” khác “có dòng nhưng field `battery_pct` vắng mặt”. Hai trường hợp cần giám sát riêng.

Ví dụ: ba chu kỳ đo pin chỉ trả `90`, *missing*, `92`. Trung bình trên **hai giá trị thật** là `91`. Nếu tự gán missing thành 0, trung bình thành `(90 + 0 + 92) / 3 = 60,67`, sai nghiêm trọng.

---

## 3. Thêm thuộc tính tùy chọn mà không phá dữ liệu cũ

### 3.1. Tình huống thêm fields theo thời gian

Ví dụ dưới đây giả định dữ liệu được ghi vào cùng **database/retention policy** (InfluxDB 1.x), cùng **bucket** (InfluxDB 2.x), hoặc cùng **database/table** (InfluxDB 3). Timestamp là nanosecond UTC:

```text
# V1: 2024-01-01T00:00:00Z
environment,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000

# V2: 2024-01-01T00:01:00Z
environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067260000000000

# V3: 2024-01-01T00:02:00Z
environment,device_id=s01,site=hcm temperature_c=24.8,humidity_pct=61.0,battery_pct=93i,quality="ok" 1704067320000000000
```

**Kết quả logic nếu cả ba điểm đã được chấp nhận và còn trong retention:**

| Timestamp UTC | `temperature_c` | `humidity_pct` | `battery_pct` | `quality` |
| --- | ---: | ---: | ---: | --- |
| 00:00 | 24.5 | *missing* | *missing* | *missing* |
| 00:01 | 25.0 | 60.0 | *missing* | *missing* |
| 00:02 | 24.8 | 61.0 | 93 | ok |

**Không có bước mặc định nào tự gắn độ ẩm hoặc pin cho các point V1**. Truy vấn có thể hiện cột trống/null ở điểm cũ, hoặc không có dòng tương ứng ở mô hình Flux `_field`/`_value`. Dữ liệu V1 vẫn giữ nguyên; đó là kết quả đúng.

Đây là **thay đổi tương thích theo hướng thêm**: ứng dụng cũ cần `temperature_c` vẫn hoạt động; ứng dụng mới có thể đọc `battery_pct` khi field tồn tại. Tuy nhiên phải cập nhật hợp đồng API/UI để hiểu việc field mới **chưa có ở lịch sử**.

### 3.2. Bổ sung tùy chọn trong cùng measurement hay tạo measurement mới?

Dùng **cùng measurement/table** khi các nguồn tạo cùng loại quan sát, có tags tương đồng, fields chung có ý nghĩa và số cột bổ sung hợp lý. Ví dụ `environment` có `temperature_c`, `humidity_pct`, `battery_pct` là hợp lý với nhiều cảm biến cùng họ.

Cân nhắc **measurement/table riêng** khi:

- Hai loại sự kiện khác hẳn nhau, ví dụ `sensor_reading` và `maintenance_event`.
- Tập fields của hai nhóm gần như không có phần giao, gây schema quá **sparse/wide**.
- Retention, quyền truy cập, tần suất ghi hoặc truy vấn rất khác nhau.
- Đơn vị, cách tính hoặc vòng đời dữ liệu thay đổi đến mức tên measurement cũ không còn phản ánh đúng ý nghĩa.

Trong InfluxDB 3 Core/Enterprise, các field/tag trở thành các cột của table; bảng có nhiều cột rất thưa làm query phải xử lý nhiều NULL và có giới hạn số cột tùy bản. Trong InfluxDB 1.x/2.x, nhiều tag values làm tăng **series cardinality** trong TSM. Không dùng quy tắc tối ưu của một engine áp nguyên xi lên engine còn lại.

### 3.3. Thuộc tính tùy chọn là tag hay field?

| Thuộc tính | Chọn mặc định | Lý do và ngoại lệ |
| --- | --- | --- |
| `device_id` | **Tag** | Định danh nguồn đo, thường cần lọc |
| `site` | **Tag** | Nhóm metrics theo nơi lắp |
| `temperature_c` | **Field float** | Giá trị số cần thống kê |
| `battery_pct` | **Field numeric** | Giá trị thay đổi theo thời gian; số 0 hợp lệ |
| `firmware_version` | **Field string** nếu chủ yếu hiển thị/truy dấu | Có thể thành tag nếu thường dùng GROUP BY/WHERE và đã đánh giá cardinality |
| `quality` = ok/degraded | **Field string** hoặc tag có kiểm soát | Tag nếu thường xuyên lọc/nhóm và số trạng thái giới hạn |
| `request_id`/`event_uuid` | Không mặc định làm tag TSM | Cardinality rất cao trong 1.x/2.x; cân nhắc kho sự kiện riêng |
| Metadata mở rộng hàng trăm khóa tùy loại | Không đẩy tất cả vào một measurement | Tránh bảng quá rộng/thưa; phân nhóm theo ý nghĩa |

Tag mang **chiều định danh**. Trong InfluxDB 1.x/2.x, **measurement + tag set + timestamp** xác định point trong DB/RP hoặc bucket. Ghi cùng thời điểm nhưng thêm tag `firmware_version` có thể tạo **point khác**, làm đường dữ liệu lịch sử bị tách series khi filter/group. Vì thế không nên “thêm tag cho mọi metadata mới” chỉ để lưu được thuộc tính.

Ví dụ:

```text
# Trước nâng cấp
environment,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000

# Sau nâng cấp: thêm firmware_version như tag
environment,device_id=s01,site=hcm,firmware_version=3.0 temperature_c=24.8 1704067320000000000
```

Truy vấn chỉ lọc `device_id=s01` vẫn có thể thấy hai giai đoạn; nhưng query nhóm theo toàn bộ tag set có thể tách thành nhiều series. Nếu firmware chỉ để hiển thị khi điều tra, field `firmware_version="3.0"` thường ít làm phức tạp series hơn trên TSM.

---

## 4. Thay đổi kiểu field: Nguồn rủi ro lớn hơn thêm field

### 4.1. Kiểu field được quy định ngay ở lúc ghi

Ví dụ line protocol:

| Dòng | Kiểu thực của field `battery_pct` |
| --- | --- |
| `battery_pct=93` | **Float** (mặc định cho số không hậu tố) |
| `battery_pct=93.0` | **Float** |
| `battery_pct=93i` | **Integer** |
| `battery_pct="93"` | **String** |
| `battery_pct=true` | **Boolean** |

Một SDK serialize sai có thể khiến cùng trường ban đầu là integer, lần sau là float hoặc string. Điều đó ảnh hưởng **đường ghi**, không chỉ câu query.

**Ví dụ xung đột trên TSM 1.x/2.x:**

```text
environment,device_id=s01 battery_pct=93i 1704067200000000000
environment,device_id=s01 battery_pct=92.5 1704067260000000000
```

Nếu cả hai thuộc **cùng shard** của cùng measurement, lần ghi thứ hai dùng float trong khi field `battery_pct` đang là integer; InfluxDB 1.x/2.x TSM có thể trả lỗi:

```text
field type conflict: input field "battery_pct" ... is type float, already exists as type integer
```

Thông điệp thực tế phụ thuộc bản triển khai, nhưng nguyên nhân là **cùng field key, kiểu không nhất quán trong shard**. Lỗi không được giải quyết bằng đổi tag hay đổi precision bừa bãi.

### 4.2. Phạm vi ràng buộc kiểu khác nhau theo engine

| Sản phẩm / engine | Ràng buộc cần hiểu | Hệ quả thiết kế |
| --- | --- | --- |
| **InfluxDB 1.x TSM** | Kiểu của một field key trong measurement **không được khác trong cùng shard** | Kiểu khác có thể tồn tại giữa các shard, nhưng query xuyên lịch sử có thể gặp sai khác/ép kiểu |
| **InfluxDB 2.x OSS / Cloud TSM** | Tương tự kiến trúc shard của TSM | Không dựa vào “đổi shard rồi đổi kiểu” làm phương pháp migration chuẩn |
| **InfluxDB 3 Core** | Column schema của table được xác lập khi ingest; ghi kiểu trái với schema hiện có trong database có thể bị từ chối | Chọn kiểu trường ngay từ đầu hoặc dùng field/table mới |
| **InfluxDB 3 Enterprise và các sản phẩm 3 khác** | Có kiểm tra xung đột schema; phạm vi kiểm tra/partition phụ thuộc sản phẩm | Tra tài liệu đúng **edition**, không mặc nhiên giả định quy tắc shard TSM |

Trong 1.x/2.x, đôi khi ghi cùng field key với kiểu mới vào **shard khác** vẫn được server chấp nhận. Điều đó **không chuyển đổi** dữ liệu đã ghi trước đó. Một truy vấn băng qua các shard có thể cho kết quả khác dự kiến hoặc cần cast/phân nhánh đọc. Đổi kiểu bằng “chờ sang shard mới” không đáng tin cậy cho ứng dụng và dashboard dài hạn.

### 4.3. Thay kiểu lưu trữ và thay ý nghĩa là hai vấn đề khác nhau

- **Đổi integer → float cùng đại lượng:** `battery_pct=93i` thành `battery_pct=92.5`. Nếu muốn theo phần trăm có phần thập phân, phải chọn chiến lược migration kiểu.
- **Đổi số → string:** `status_code=1i` thành `status_code="ok"`. Đây vừa là đổi kiểu vừa là đổi cách biểu diễn ý nghĩa.
- **Đổi Celsius → Fahrenheit:** cả hai đều float nhưng **khác đơn vị**. Dữ liệu có thể ghi thành công mà thống kê lịch sử vẫn sai.
- **Đổi gauge → counter:** cùng kiểu numeric nhưng **ngữ nghĩa tổng hợp khác** (gauge thường AVG/MAX; counter tính delta/rate).
- **Đổi đơn vị độ chính xác:** `duration_ms` integer thành `duration_s` float. Nếu giữ tên `duration_ms` khi ghi giây, dữ liệu cũ và mới sẽ bị trộn mà không có lỗi kiểu.

Kết luận: **hợp đồng schema phải ghi cả kiểu, đơn vị, ngữ nghĩa, nguồn thời gian và tính tùy chọn**, không chỉ tên key.

---

## 5. Bốn chiến lược thay đổi kiểu mà vẫn đọc được lịch sử

### Chiến lược A — Chuẩn hóa ở nguồn trước khi ghi

Đây thường là lựa chọn có ít chi phí nhất **nếu field chưa tồn tại với kiểu xung đột** hoặc bạn đã có field đích mới.

Giả sử vendor A gửi JSON `"temperature": 25` (integer), vendor B gửi `"temperature": "25.4"` (numeric string). Collector chuyển cả hai thành **float Celsius** trước khi tạo line protocol:

```text
environment,device_id=A temperature_c=25.0 1704067200000000000
environment,device_id=B temperature_c=25.4 1704067200000000000
```

Bộ chuẩn hóa phải:

1. Parse chuỗi số theo format được định nghĩa (dấu chấm thập phân, không coi `"n/a"` là 0).
2. Kiểm tra giá trị hợp lệ và đơn vị; nếu cần, đổi °F sang °C đúng công thức.
3. Định nghĩa float/int/boolean/string **cố định cho từng field key**.
4. Nếu không parse được, **không phát field sai kiểu**; log/metric lỗi và đánh dấu chất lượng nếu có dữ liệu trạng thái thực.
5. Giữ timestamp quan sát của thiết bị; không làm mất precision khi reformat.

**Hạn chế:** Nếu `temperature_c` **đã có** dữ liệu kiểu integer trên cùng shard ở TSM, đổi các lần ghi tiếp theo thành float vẫn có thể lỗi. Cần dùng field đích mới hoặc chiến lược cutover phù hợp.

### Chiến lược B — Tạo field key mới, giữ field cũ nguyên vẹn

Đây là giải pháp an toàn và rõ ràng cho thay kiểu:

```text
# Lịch sử: độ phần trăm pin dạng integer
environment,device_id=s01 battery_pct=93i 1704067200000000000

# Phiên bản mới: hỗ trợ số thập phân, đặt tên field mới
environment,device_id=s01 battery_pct_f64=92.5 1704067260000000000
```

Field `battery_pct` cũ vẫn tồn tại và không bị ép sang float. Field `battery_pct_f64` có kiểu float ổn định; query/dashboard có thể chuẩn hóa hai nguồn khi đọc, **theo mốc chuyển đổi rõ ràng**.

Ưu điểm: không cần sửa những điểm lịch sử đã ghi, dễ rollback producer. Nhược điểm: trong một thời gian, dashboard và alert phải hiểu hai field keys, hoặc phải có **view/data transformation** chuẩn hóa.

Không bắt buộc luôn gắn `_v2`/`_f64` vào tên; nên đặt theo ngữ nghĩa, ví dụ `battery_pct_float` hoặc `temperature_c_corrected` nếu đó là hợp đồng của nhóm. Tên càng tường minh về **đơn vị** càng tốt.

### Chiến lược C — Tạo measurement/table mới nếu ý nghĩa thay đổi lớn

Ví dụ telemetry cũ ghi `power` là **watt**, hệ mới lại cung cấp **năng lượng tích lũy watt-hour**. Gộp cùng measurement với field mơ hồ `value` khiến query dễ sai. Thiết kế:

```text
# Dữ liệu công suất cũ giữ nguyên
power_v1,meter_id=m01 power_w=480.0 1704067200000000000

# Dữ liệu năng lượng mới trong measurement riêng
energy_v2,meter_id=m01 energy_wh=12500.0 1704067260000000000
```

Giữ dữ liệu lịch sử ở measurement cũ; hệ thống đọc thống nhất cần biết chúng là **hai đại lượng khác nhau**. Không thể lấy trung bình `power_w` và `energy_wh` như cùng một field.

Chọn measurement mới khi có thay đổi mạnh về danh tính, ngữ nghĩa, tần suất, retention hoặc tập cột. Nếu chỉ thêm một field tùy chọn đồng nghĩa, tạo measurement mới có thể quá nặng.

### Chiến lược D — Chuyển đổi lịch sử sang nơi lưu mới có kiểm chứng

Nếu doanh nghiệp **bắt buộc** có một schema thống nhất cho toàn bộ thời gian, thực hiện quy trình ETL/backfill:

```mermaid
flowchart LR
    A["Dữ liệu cũ (read-only)"] --> B["Xuất và kiểm tra schema"]
    B --> C["Chuẩn hóa kiểu, đơn vị, timestamp"]
    C --> D["Ghi database/bucket/table mới"]
    D --> E["Đối chiếu count, min/max, tổng, sample"]
    E --> F["Chuyển query/dashboard"]
    F --> G["Giữ bản cũ đến khi đủ điều kiện xóa"]
```

Không ghi đè kho dữ liệu gốc khi chưa có bản sao/backup phù hợp. Với 1.x/2.x, các phép ghi trùng vào một point là **hợp nhất fields**, không phải một phép UPDATE thay thế toàn bộ hàng. Tự ý “xóa field cũ bằng cách bỏ nó khỏi point mới” sẽ không đạt mục tiêu.

Trong một chiến dịch chuyển đổi, ghi dữ liệu vào **bucket/database/measurement mới** thường dễ kiểm thử và rollback hơn. Dữ liệu cũ vẫn có thể đọc trong quá trình chuyển đổi và vẫn tuân theo retention của kho gốc.

---

## 6. Đọc thuộc tính tùy chọn: InfluxQL, Flux và SQL không giống nhau

### 6.1. InfluxQL — InfluxDB 1.x và các môi trường hỗ trợ tương thích

Giả sử dữ liệu `environment` ở mục 3 đã nằm trong InfluxDB 1.x và retention vẫn giữ được mốc 2024. Truy vấn:

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time <  '2024-01-01T00:03:00Z';
```

Kết quả có thể hiển thị giá trị rỗng/null ở `humidity_pct` và `battery_pct` của các mốc chưa được đo. Tùy kiểu query/client, các cột không có dữ liệu có thể bị bỏ qua khi serialize. **Không suy ra giá trị 0** từ ô trống.

**Truy vấn những điểm đã có pin:**

```sql
SELECT "battery_pct"
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time <  '2024-01-01T00:03:00Z';
```

Truy vấn một field trả các giá trị có mặt của field đó; với dữ liệu ví dụ chỉ có một mẫu pin ở 00:02. Nếu dùng `COUNT("battery_pct")` theo khoảng thời gian, kết quả mang ý nghĩa **số giá trị field pin có mặt**, không phải số điểm nhiệt độ.

**Lưu ý `fill()` ở InfluxQL** chỉ áp dụng vào kết quả **nhóm theo thời gian** khi có các cửa sổ trống:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time <  '2024-01-01T00:10:00Z'
GROUP BY time(1m) fill(null);
```

`fill(previous)` hoặc `fill(0)` nếu dùng cho dashboard là cách **hiển thị kết quả của cửa sổ**; nó không tạo point mới hay chứng minh thiết bị đã đo thật. Không tùy tiện áp vào alert cảnh báo an toàn.

### 6.2. Flux — InfluxDB 2.x OSS/Cloud TSM

Flux biểu diễn một field thành hàng có `_field`, `_value`, `_time`. Với `battery_pct` chỉ có ở V3, việc lọc `_field == "battery_pct"` chỉ thấy **điểm có pin**:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:03:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01" and
    r._field == "battery_pct"
  )
```

Muốn xem các fields cùng timestamp dưới dạng cột (phục vụ kiểm tra tính optional), có thể dùng `pivot`:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:03:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> map(fn: (r) => ({
    r with battery_reported: exists r.battery_pct
  }))
  |> keep(columns: [
    "_time", "device_id", "temperature_c",
    "humidity_pct", "battery_pct", "battery_reported"
  ])
```

Mốc V1/V2 cho `battery_reported=false`, V3 là `true`. Lưu ý dữ liệu chỉ có một field khác (như `temperature_c`) vẫn tạo hàng để `pivot` hiển thị; trường hợp **không có point nào** hoàn toàn thì không có hàng để đánh dấu.

**Cảnh báo về `fill()` trong Flux:** `fill(usePrevious: true)` chỉ điền các giá trị NULL trong **hàng đã tồn tại** của bảng Flux; nó **không tự sinh ra cửa sổ thời gian thiếu dữ liệu** và không tự khôi phục một field series chưa tồn tại trong quá khứ. Muốn nội suy thời gian trống, phải thiết kế logic/windowing riêng và chỉ dùng khi nghiệp vụ cho phép.

### 6.3. SQL — InfluxDB 3 Core/Enterprise

InfluxDB 3 hỗ trợ SQL; nó **không chạy Flux**. Các tags và fields trở thành cột của table. Với dữ liệu mẫu (và giả sử table đã có cột `battery_pct`):

```sql
SELECT
  time,
  device_id,
  temperature_c,
  humidity_pct,
  battery_pct,
  battery_pct IS NOT NULL AS has_battery
FROM environment
WHERE device_id = 's01'
  AND time >= TIMESTAMP '2024-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2024-01-01T00:03:00Z'
ORDER BY time;
```

Để tránh phụ thuộc vào cách parser SQL diễn giải literal thời gian, bạn cũng có thể dùng câu SQL với `time >= now() - INTERVAL '1 hour'` khi kiểm tra **dữ liệu mới**. Ví dụ timestamp 2024 chỉ phục vụ học thuật; trong thực hành, chọn time range/retention phù hợp với dữ liệu thật.

**Phân biệt số hàng và số giá trị:**

```sql
SELECT
  COUNT(*) AS total_rows,
  COUNT(battery_pct) AS rows_with_battery,
  AVG(battery_pct) AS avg_battery
FROM environment
WHERE time >= now() - INTERVAL '1 hour';
```

Trong SQL, `COUNT(*)` đếm các hàng được chọn, còn `COUNT(battery_pct)` chỉ đếm các giá trị **không NULL** của cột pin. `AVG(battery_pct)` bỏ qua NULL. Vì thế không nên diễn giải `COUNT(battery_pct)=0` là thiết bị đã báo pin bằng 0%.

**Không gộp mọi sản phẩm 3.x thành một endpoint:** 3 Core/Enterprise có SQL qua native HTTP v3/Flight; Cloud Serverless, Dedicated, Clustered có bề mặt API khác. Chỉ dùng SQL khi product và client thực sự hỗ trợ. Các sản phẩm 3 có thể có chính sách type-conflict khác nhau; tra đúng tài liệu edition.

---

## 7. Chuẩn hóa và versioning trong pipeline Telegraf

Telegraf là công cụ thu thập phổ biến cho server metrics, sensor và sự kiện. Một pipeline gồm **inputs → processors/aggregators → outputs**. Schema được quyết định không chỉ ở InfluxDB mà từ lúc Telegraf/ứng dụng tạo các field values.

### 7.1. Chọn output đúng phiên bản

| Đích | Telegraf output | Điểm cần nhớ |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | `database`/`retention_policy` |
| InfluxDB 2.x OSS/Cloud TSM | `[[outputs.influxdb_v2]]` | `organization`, `bucket`, token |
| InfluxDB 3 Core/Enterprise (Telegraf 1.38+) | `[[outputs.influxdb_v3]]` | `database`, token, API v3 |
| Engine 3 dùng v2-compatible endpoint | `[[outputs.influxdb_v2]]` | Một số sản phẩm coi `bucket` là tên database; kiểm tra API |

Một đoạn cấu hình đơn giản cho **InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "metrics_raw"
```

Để Telegraf nội suy biến môi trường, thiết lập `INFLUX_TOKEN` trong môi trường chạy agent. Ví dụ không chứa token thật.

### 7.2. Dùng `processors.converter` để cố định kiểu trước khi ghi

Giả sử input phát measurement `environment_v2` với field `temperature_c` đôi khi là string số và `battery_pct_f64` đôi khi là integer. Telegraf có **converter processor** (plugin từ Telegraf 1.7+) để chuyển đổi các fields **có mặt**:

```toml
[[processors.converter]]
  namepass = ["environment_v2"]
  [processors.converter.fields]
    float = ["temperature_c", "battery_pct_f64"]
```

Cấu hình trên chuyển các field keys được liệt kê sang kiểu float trước output. Nó không tự sinh giá trị khi field không có mặt; giá trị không thể parse cần được xử lý như **ingest error** và theo dõi bằng log/metrics. Tên `environment_v2` ở đây có chủ ý để **tránh đổi kiểu trực tiếp trên measurement cũ đã có schema khác**.

**Không áp dụng converter với suy nghĩ “vậy là sửa được hết dữ liệu cũ”.** Processor chỉ thay đổi **metric trước khi ghi kể từ khi được bật**; nó không đi ngược thời gian chuyển dữ liệu lịch sử đang ở TSM/Parquet. Nếu field cũ có kiểu xung đột ở các shards/partitions hiện hành, phải dùng field/table mới hoặc chuyển đổi dữ liệu sang nơi lưu mới.

### 7.3. Pipeline mất field: Cần metric chất lượng độc lập

Một agent có thể nhận thông điệp:

```json
{"device_id":"s01","temperature_c":24.5,"battery_pct":null}
```

Lớp ingest nên hiểu:

- `device_id` là tag nhận diện;
- `temperature_c` là field float;
- `battery_pct: null` từ JSON nguồn nghĩa là **không có giá trị**, do đó **không xuất** field pin trong line protocol;
- nếu dữ liệu nguồn có thông tin lỗi đọc pin, có thể xuất `battery_read_ok=false` như một field boolean khác, không thay `battery_pct` thành 0.

Ví dụ sau bước chuẩn hóa:

```text
environment,device_id=s01 temperature_c=24.5,battery_read_ok=false 1704067200000000000
```

Dashboard có thể phân biệt “đang đo nhiệt độ nhưng thiếu pin” với “thiết bị mất liên lạc hoàn toàn”. Với thiết bị **không có phần cứng đo pin**, không nên mặc định ghi `battery_read_ok=false` vì “không hỗ trợ pin” khác “đo pin lỗi”.

---

## 8. Backfill và đọc lịch sử: Làm rõ trường hợp có dữ liệu gốc

### 8.1. Không có dữ liệu gốc thì không thể “khôi phục” thuộc tính mới

V1 chỉ ghi `temperature_c`. Một năm sau thiết bị nâng cấp hỗ trợ `humidity_pct`. Không có thuật toán nào suy ra đúng độ ẩm từng phút của một năm trước **chỉ từ nhiệt độ**. Có thể:

- Để `humidity_pct` thiếu ở giai đoạn V1.
- Dùng hệ đo khác để **backfill** nếu có nguồn lịch sử được kiểm chứng.
- Dùng mô hình ước lượng, nhưng phải lưu riêng và ghi rõ **estimated**, nguồn/độ tin cậy; không giả danh quan sát thực.

Hãy đưa quyết định này vào **data contract**, không biến missing thành số “ước lượng” không gắn provenance.

### 8.2. Có dữ liệu gốc thì backfill thế nào cho an toàn?

Giả sử một hệ log cũ có độ ẩm tại đúng mốc thời gian của điểm nhiệt độ, nhưng InfluxDB V1 chỉ lưu nhiệt độ:

```text
# Điểm hiện có trong InfluxDB 2.x
environment,device_id=s01 temperature_c=24.5 1704067200000000000

# Bản ghi backfill tương ứng, giữ measurement + tags + timestamp
environment,device_id=s01 humidity_pct=59.0 1704067200000000000
```

**InfluxDB 1.x/2.x TSM:** Ghi vào **cùng DB/RP hoặc bucket** và cùng measurement + tags + timestamp sẽ **hợp nhất field set**: nhiệt độ cũ vẫn ở đó, độ ẩm mới được bổ sung. Tuy nhiên:

- Chỉ làm như vậy khi chắc chắn **timestamp trùng đúng phép đo**, không phải hai sự kiện khác nhau cùng giây.
- Phải bảo đảm **field type** tương thích với shard hiện tại.
- Không dùng để “xóa” field sai hoặc thay toàn bộ point.
- Không coi backfill là audit log. Ghi lại cùng khóa có thể thay field cũ nếu trùng tên.
- **InfluxDB 3:** không giả định cùng ngữ nghĩa last-write-wins và field union như TSM 1/2; kiểm tra duplicate point policy của đúng phiên bản.

**Giải pháp dễ rollback hơn:** backfill vào **bucket/database/table staging hoặc field versioned**, kiểm tra checksum/tổng số, sau đó chuyển nguồn đọc có kiểm soát.

### 8.3. Phân biệt dữ liệu quan sát và dữ liệu dẫn xuất

Ví dụ nguồn cũ lưu nhiệt độ Fahrenheit, hệ mới muốn Celsius. Công thức:

```text
temperature_c = (temperature_f - 32) × 5 / 9
```

Bản ghi gốc:

```text
weather_legacy,device_id=s01 temperature_f=77.0 1704067200000000000
```

Có thể tạo bản chuyển đổi:

```text
weather_normalized,device_id=s01 temperature_c=25.0,source_schema=1i 1704067200000000000
```

Lưu **ở measurement mới** hoặc field mới để vẫn truy xuất bản gốc. `source_schema=1i` là một thông tin provenance minh họa; trường này không tự chứng minh công thức chuyển đổi đúng. Cần lưu tài liệu mapping và mã migration ngoài dữ liệu khi có yêu cầu kiểm toán.

### 8.4. Đừng làm mất lịch sử vì retention hoặc time range

Dữ liệu cũ có thể biến mất khỏi query vì:

1. **Retention policy/bucket/database** đã loại dữ liệu theo tuổi.
2. Query mặc định chỉ xét `last 1h`, trong khi điểm mẫu nằm ở 2024.
3. Timestamp bị nhập nhầm đơn vị `s/ms/us/ns` nên lệch về quá khứ/tương lai.
4. Query lọc field mới; ở giai đoạn cũ **field không tồn tại**.
5. Tag mới thêm làm thay đổi series; query có điều kiện tag mới có thể bỏ qua điểm cũ.
6. Field type conflict khiến batch mới bị từ chối và dữ liệu thực sự chưa được ghi.

Schema evolution **không phải giải pháp khôi phục dữ liệu đã bị retention xóa**. Hãy kiểm tra retention và backup **trước** cutover/backfill, đặc biệt khi cần hợp nhất lịch sử nhiều năm.

---

## 9. Quy trình migration có kiểm soát

Một quy trình đủ để áp dụng cho môi trường vận hành gồm các giai đoạn sau.

### Giai đoạn 1 — Lập kiểm kê schema và hành vi hiện tại

Ghi lại theo từng measurement/table:

| Hạng mục kiểm kê | Ví dụ |
| --- | --- |
| Product/edition | InfluxDB OSS 2.x, bucket `sensor_raw` |
| Tag keys | `device_id`, `site` |
| Field keys và kiểu | `temperature_c` float, `battery_pct` integer |
| Đơn vị và ngữ nghĩa | `temperature_c` = °C; pin = % |
| Độ phân giải timestamp | Millisecond tại gateway, ghi `precision=ms` |
| Sampling interval | 60 giây, có khả năng gửi muộn |
| Retention | 90 ngày dữ liệu thô |
| Consumers | Dashboard, alert, báo cáo, data export |
| Tần suất field vắng mặt | 10% sensor không có pin; 2% lần đo pin lỗi |
| Nguồn dữ liệu gốc | IoT gateway, log cold storage |

Ở InfluxDB 1.x, `SHOW FIELD KEYS FROM "measurement"` có thể giúp tìm các field keys/types theo metadata. Ở 2.x có công cụ query/schema tương ứng; ở 3.x, SQL/metadata API có bề mặt riêng. Một bảng kiểm kê từ metadata **không thay thế** việc đối chiếu dữ liệu qua các time range/shard khác nhau.

### Giai đoạn 2 — Viết data contract mới

Ví dụ hợp đồng **`environment_v2`**:

| Trường | Vai trò | Kiểu | Optional? | Diễn giải |
| --- | --- | --- | --- | --- |
| `device_id` | Tag | String | Không | Định danh vật lý ổn định |
| `site` | Tag | String | Theo triển khai | Địa điểm, chuẩn hóa từ danh mục |
| `temperature_c` | Field | Float | Không nếu đo nhiệt độ thành công | °C |
| `humidity_pct` | Field | Float | Có | 0–100% khi có giá trị |
| `battery_pct_f64` | Field | Float | Có | 0–100%; không có nghĩa pin bằng 0 khi vắng |
| `battery_read_ok` | Field | Boolean | Có | Chỉ áp dụng với thiết bị có phép đo pin |
| `schema_version` | Field | Integer | Có/đề xuất | Phiên bản hợp đồng từ gateway |
| `timestamp` | Thời điểm | UTC, precision được khai báo | Không | Thời gian quan sát |

Mỗi field cần cả **kiểu**, **đơn vị**, **mức hợp lệ**, **nguồn** và **nghĩa của thiếu dữ liệu**. Với `schema_version` là field, người đọc phải hiểu nó chỉ mô tả hợp đồng tạo ra point, không tạo thêm một series dimension như tag.

### Giai đoạn 3 — Chọn ranh giới chuyển đổi

Có ba mô hình phổ biến:

| Cách cutover | Phù hợp khi | Điểm cần kiểm soát |
| --- | --- | --- |
| **In-place additive**: thêm field mới cùng measurement | Chỉ thêm thuộc tính tương thích, kiểu field cũ ổn định | Không xóa/đổi tên field cũ; query hiểu missing |
| **Versioned field**: `battery_pct` → `battery_pct_f64` | Đổi kiểu nhưng cùng đại lượng | Query/dashboard chuẩn hóa hai field; mốc cutover |
| **Versioned measurement/bucket**: `environment_v1` → `environment_v2` | Đổi cấu trúc/ngữ nghĩa lớn hoặc cần ETL lịch sử | Dễ rollback, nhưng cần tránh đếm đôi trong giai đoạn overlap |

Chốt mốc `cutover_at` theo **timestamp quan sát UTC** và cách xử lý dữ liệu gửi trễ. Nếu dual-write vào hai đích, phải định nghĩa **đích nào là nguồn chuẩn** cho mỗi mốc; không cộng cả hai nếu cùng một phép đo.

### Giai đoạn 4 — Thử trên dữ liệu mẫu có lỗi

Tập test ít nhất phải gồm:

- Một point V1 chỉ có nhiệt độ.
- Một point V2 có độ ẩm nhưng không có pin.
- Một point V3 có giá trị pin bằng **0** thật.
- Một point V3 có pin bị missing và trạng thái lỗi.
- Một timestamp trùng được gửi lại để xem cách hệ thống phản ứng.
- Dữ liệu cũ và mới có **integer vs float**.
- Dữ liệu gửi muộn và timestamp có đơn vị khác.
- Lần ghi bị từ chối do field type conflict.
- Trường hợp **tag tùy chọn** thêm/bớt làm tách series.

So sánh output bằng cả **giá trị** lẫn **ngữ nghĩa**: nguồn quan sát, đơn vị, timestamp và chất lượng.

### Giai đoạn 5 — Chạy song song và xác minh

Cấu hình luồng:

```mermaid
flowchart LR
    A["Nguồn sensor / Telegraf"] --> B["Normalizer + data contract"]
    B --> C["Kho cũ: read-only / ghi cũ có giới hạn"]
    B --> D["Kho mới: field/table versioned"]
    C --> E["Đối chiếu theo time range"]
    D --> E
    E --> F["Dashboard / alert theo hợp đồng mới"]
```

Đối chiếu:

1. **Số phép đo thực** cho mỗi thiết bị/time window, không chỉ `COUNT(*)` vô điều kiện.
2. **COUNT(field)** để kiểm tra số mẫu có mặt của field tùy chọn.
3. **MIN/MAX/AVG** của các fields cùng đơn vị đã chuẩn hóa.
4. **Tỉ lệ missing** trước và sau; có tăng bất thường không?
5. **Số lỗi ingest** theo loại (type conflict, parse, auth, throttle, timeout).
6. **Timestamp** đúng precision và UTC; dữ liệu gửi muộn được đặt đúng thời điểm.
7. **Cảnh báo:** không đổi trạng thái chỉ vì query dùng `fill(0)` hoặc vì mất số mẫu.

### Giai đoạn 6 — Chuyển consumer và giữ khả năng rollback

Chuyển theo thứ tự: **query thử nghiệm → dashboard nội bộ → alert có giám sát → báo cáo chính**. Giữ bản đọc dữ liệu cũ trong khoảng chuyển đổi được xác định, tránh xóa bucket/retention policy ngay sau khi deploy. Chỉ ngừng fallback khi đã đạt tiêu chí kiểm thử và xác nhận quy định lưu giữ.

**Rollback** là chuyển về truy vấn/collector có phiên bản cũ còn hoạt động và dữ liệu còn lưu, không phải thao tác “đổi lại field type” trên kho đã nhận dữ liệu mới.

---

## 10. Các tình huống cần quyết định cụ thể

### Tình huống A — Thêm field `voltage_v` cho 20% thiết bị

Dữ liệu cũ chỉ có `temperature_c`. Thiết bị mới gửi cả `voltage_v`. **Giải pháp:** thêm field float `voltage_v` ở cùng measurement nếu hai giá trị cùng một loại observation và không tạo schema quá sparse. Trên dashboard, hiển thị “chưa có dữ liệu điện áp” thay vì 0 V cho thiết bị không có chức năng đó.

### Tình huống B — Vendor thay JSON `"battery": 80` thành `"battery": 80.5`

Nếu field ở InfluxDB trước đây là `battery_pct=80i` và shard vẫn áp dụng kiểu integer, **không** ghi ngay `battery_pct=80.5` vào cùng field. Chọn field mới `battery_pct_f64`, hoặc measurement/table v2. Thêm bước normalize ở gateway/Telegraf để các lần ghi mới luôn là float. Viết query liên kết hai giai đoạn theo mốc cutover.

### Tình huống C — Đổi từ watt sang kilowatt

Nếu dữ liệu là công suất và người dùng muốn đơn vị kW, có thể tính `power_kw = power_w / 1000` khi đọc, hoặc lưu field mới `power_kw`. **Không ghi giá trị kW vào field cũ tên `power_w`** vì sẽ trộn hai đơn vị trong cùng lịch sử mà DB không báo lỗi.

### Tình huống D — Dữ liệu sự kiện có trường mở rộng thay đổi theo loại

Sự kiện lỗi mạng có `error_code` và `latency_ms`; sự kiện bảo trì có `technician` và `parts_replaced`. Nếu tất cả được nhồi vào một measurement `events`, sẽ có quá nhiều fields vắng mặt và query khó hiểu. Cân nhắc measurement riêng `network_event` và `maintenance_event`, hoặc một kho sự kiện hỗ trợ payload linh hoạt, trong khi InfluxDB giữ metrics tổng hợp theo thời gian.

### Tình huống E — Alert pin thấp sau khi thêm field tùy chọn

Điều kiện “pin dưới 15% trong 5 phút” phải xét **các mẫu pin thực có** và số mẫu tối thiểu. Nếu hệ thống nhận 10 điểm nhiệt độ nhưng không có `battery_pct`, đó **không phải** 10 mẫu pin bằng 0. Tạo cảnh báo **no-data/battery read failed** riêng nếu thiết bị bắt buộc phải đo pin.

---

## 11. Bảng chống nhầm và câu hỏi kiểm tra

| Hiểu nhầm | Thực tế |
| --- | --- |
| “Thiếu field thì ghi `field=null`.” | Line protocol không ghi null literal; bỏ field khỏi point, có ít nhất một field khác hợp lệ |
| “Không có pin nghĩa là pin 0%.” | Missing và 0 là hai giá trị nghiệp vụ khác |
| “Ghi lại point không có field cũ sẽ xóa field cũ.” | Trên TSM 1.x/2.x, duplicate point thực hiện union fields; field bị bỏ không tự xóa |
| “Giữ tên field nhưng đổi integer thành float vô hại.” | TSM có ràng buộc field type trong shard; 3.x có schema conflict tùy edition |
| “Chờ shard mới là đã migrate kiểu.” | Chỉ có thể thay quy tắc ghi cho shard khác; dữ liệu lịch sử vẫn giữ kiểu cũ |
| “Thêm tag optional giống thêm field optional.” | Tag ảnh hưởng identity/series, field không |
| “`fill(0)` sẽ sửa dữ liệu thiếu.” | Đó là phép xử lý kết quả truy vấn và có thể làm sai thống kê |
| “Flux có 3 hàng nghĩa là 3 điểm.” | Flux tổ chức theo từng `_field`; một point nhiều fields có thể tạo nhiều hàng |
| “Bổ sung field vào table 3.x không tốn gì.” | Table quá wide/sparse ảnh hưởng resource/query, cần giới hạn schema phù hợp |
| “Đổi token/endpoint mà giữ nguyên SQL/Flux là đủ.” | Phiên bản InfluxDB quyết định query language, client và ngữ nghĩa |

### Bài tập 1 — Tìm lỗi schema

Xem các điểm:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200000000000
sensor,device_id=s01 temperature_c=25.5,battery_pct=92i 1704067260000000000
sensor,device_id=s01 temperature_c=26.0,battery_pct=91.5 1704067320000000000
```

**Hỏi:** Field nào có nguy cơ xung đột trong TSM 1.x/2.x? **Đáp án:** `battery_pct`, từ integer `92i` sang float `91.5` trong cùng measurement/shard. Nên đổi field mới `battery_pct_f64` hoặc normalize theo schema phù hợp; `temperature_c` vẫn float xuyên suốt.

### Bài tập 2 — Đếm đúng số mẫu

Trong 5 phút, thiết bị gửi 5 điểm nhiệt độ nhưng chỉ 2 điểm có pin: 80% và 90%. **Hỏi:** Trung bình pin là bao nhiêu? **Đáp án:** **85%** trên **2** phép đo pin thật; không phải `(80 + 90)/5 = 34%`. Cảnh báo phải kiểm tra **coverage** 2/5 và yêu cầu cadence của phép đo pin trước khi kết luận.

### Bài tập 3 — Có thể backfill độ ẩm quá khứ không?

Dữ liệu V1 năm trước chỉ có nhiệt độ, không có nguồn độ ẩm nào khác. **Đáp án:** Không thể tạo lịch sử độ ẩm **quan sát thực**. Có thể để missing hoặc có mô hình ước lượng tách biệt và gắn provenance, không gọi dữ liệu ước lượng là quan sát gốc.

### Bài tập 4 — Tag tùy chọn làm ảnh hưởng gì?

Lúc đầu:

```text
cpu,host=web01 usage_pct=42.0 1704067200000000000
```

Sau đó có:

```text
cpu,host=web01,firmware=3.0 usage_pct=43.0 1704067200000000000
```

**Hỏi:** Đây có phải overwrite point cũ trong TSM 1.x/2.x không? **Đáp án:** **Không**, vì tag set khác dù measurement, field và timestamp giống. Nếu firmware chỉ là metadata hiếm khi lọc theo, cân nhắc field để tránh chia series.

### Bài tập 5 — Thiết kế một kế hoạch chuyển kiểu an toàn

Yêu cầu nâng `temperature_f` thành `temperature_c`, vẫn giữ dashboard 12 tháng, có Cloud TSM 2.x và Telegraf. Kế hoạch tối thiểu:

1. Giữ dữ liệu `temperature_f` cũ và xác định retention/backup.
2. Thêm field hoặc measurement `temperature_c` mới, luôn float Celsius từ collector.
3. Có mapping `(°F - 32) × 5/9` để đọc lịch sử nếu cần.
4. Chọn mốc cutover, không cộng điểm cũ và mới hai lần.
5. So sánh mẫu và thống kê trên cùng khoảng UTC; kiểm tra alert đã đổi ngưỡng sang °C.
6. Chỉ chuyển dashboard/alert khi đối chiếu đạt yêu cầu; giữ rollback trong thời hạn xác định.

---

## 12. Checklist trước khi sửa schema ở production

- [ ] Đã biết **sản phẩm/edition/phiên bản** InfluxDB, retention và giới hạn query chưa?
- [ ] Đã mô tả mỗi field bằng **tên, kiểu, đơn vị, ngữ nghĩa, tính optional, nguồn, precision** chưa?
- [ ] Đã phân biệt missing, null ở query, zero, false, not applicable và ingest error chưa?
- [ ] Đã kiểm tra field type cũ theo thời gian/shard/partition chưa?
- [ ] Đã xác định thay đổi là **thêm field**, **đổi kiểu**, **đổi đơn vị** hay **đổi ý nghĩa** chưa?
- [ ] Đã quyết định field mới hoặc measurement mới cho thay đổi không tương thích chưa?
- [ ] Đã giữ tag identity ổn định, tránh high-cardinality không cần thiết trong TSM chưa?
- [ ] Đã chuẩn hóa dữ liệu từ Telegraf/gateway/SDK trước write chưa?
- [ ] Đã thử query cả điểm cũ, mới, thiếu field, zero và dữ liệu gửi trễ chưa?
- [ ] Đã kiểm tra `COUNT(field)`/coverage thay vì dùng `COUNT(*)` cho mọi alert chưa?
- [ ] Đã xác nhận dữ liệu lịch sử thực sự còn trong retention, có backup và nguồn backfill chưa?
- [ ] Đã có mốc cutover, tiêu chí đối chiếu và hướng rollback chưa?

**Nguyên tắc cuối:** Schema tốt cho time series là **schema có thể phát triển mà vẫn bảo toàn ý nghĩa của mỗi quan sát**. Thêm một field tùy chọn thường ít rủi ro; đổi kiểu hoặc đổi đơn vị cần hợp đồng mới và chuyển đổi có kiểm chứng. Hãy chọn **nullable/missing đúng nghĩa**, kiểu thống nhất từ nguồn ghi, và đọc lịch sử với điều kiện thời gian/phiên bản rõ ràng.

## Tài liệu tham khảo chính thức

Các trang sau giúp tra cứu theo đúng phiên bản; cần đối chiếu tài liệu tương ứng với server đang vận hành trước khi sửa hệ thống thật.

1. [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — kiểu field, ràng buộc trong shard và duplicate points.
2. [InfluxDB 1.x — FAQ: Can I change a field's data type?](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — giới hạn và các cách xử lý khi cần đổi kiểu.
3. [InfluxDB 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — `SELECT`, `GROUP BY time` và `fill()`.
4. [InfluxDB 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — cú pháp fields/tags/timestamp và quy tắc ghi trùng.
5. [InfluxDB 2.x — Schema design best practices](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — field/tag và cardinality.
6. [InfluxDB 2.x — Flux query](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — xử lý `_field`/`_value`.
7. [Flux — Pivot](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/) — biểu diễn fields thành cột.
8. [InfluxDB 2.x — Fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/) — `fill` không tạo cửa sổ mới.
9. [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — trường tùy chọn, bảng wide/sparse và schema constraints.
10. [InfluxDB 3 Core — Troubleshoot write](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — từ chối ghi do schema conflict.
11. [InfluxDB Cloud Dedicated — Troubleshoot write](https://docs.influxdata.com/influxdb3/cloud-dedicated/write-data/troubleshoot/) — schema conflict theo partition/sản phẩm.
12. [Telegraf — Converter processor](https://docs.influxdata.com/telegraf/v1/processor-plugins/) và [Configure processor plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/aggregator_processor/) — chuyển kiểu trước khi ghi.
