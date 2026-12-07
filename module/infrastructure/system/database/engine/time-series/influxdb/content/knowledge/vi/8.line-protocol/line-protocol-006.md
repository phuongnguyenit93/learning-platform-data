# Timestamp tường minh, timestamp mặc định và tham số precision

> **Chương: Line Protocol — InfluxDB.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, tập trung vào tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này đi sâu vào timestamp trong line protocol: **timestamp được ghi tường minh, timestamp mặc định do InfluxDB gán, và tham số `precision` quyết định cách diễn giải số nguyên thời gian**. Các nội dung về tags/fields, thiết kế schema, DBRP, xử lý late arrival và quản trị retention chỉ được nhắc khi cần làm rõ timestamp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt timestamp tường minh trong line protocol với timestamp mặc định do server gán khi dòng ghi không có timestamp.
2. Giải thích Unix epoch, UTC và các đơn vị giây, milliseconds, microseconds, nanoseconds.
3. Chọn `precision` đúng với giá trị timestamp trên API ghi của InfluxDB 1.x, 2.x OSS và 3 Core.
4. Nhận diện lỗi sai đơn vị khiến điểm xuất hiện gần năm 1970, ở tương lai bất thường hoặc ngoài khoảng truy vấn.
5. Bảo toàn timestamp từ payload cảm biến khi thu thập bằng Telegraf.
6. Thiết kế phép thử ghi/đọc lại có timestamp xác định, phân biệt HTTP write thành công với dữ liệu nằm đúng thời điểm.

## 2. Timestamp nằm ở đâu trong line protocol?

Một dòng line protocol có cấu trúc:

```text
measurement[,tag_key=tag_value...] field_key=field_value[,field_key=field_value...] [timestamp]
```

Các thành phần có vai trò khác nhau:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Measurement | `sensor_temperature` | Nhóm các điểm cùng loại. |
| Tags | `site=hcm,device_id=s01` | Metadata dạng chuỗi để lọc/nhóm. |
| Fields | `value_c=28.4` | Giá trị đo được lưu. |
| Timestamp | `1796119200` | Thời điểm điểm đo, biểu diễn bằng Unix epoch; đơn vị phụ thuộc precision của request. |

Ví dụ:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
```

Số `1796119200` không tự nói nó là giây hay nanoseconds. Cách diễn giải phụ thuộc **tham số precision của HTTP write request**. Nếu gửi số này mà bỏ precision trong API v1/v2, server mặc định hiểu là nanoseconds; điểm sẽ nằm sát đầu năm 1970 thay vì ngày dự định.

**Quy tắc:** timestamp trong line protocol là **số nguyên Unix epoch**, không phải chuỗi RFC3339 đặt trực tiếp sau field set. Chuỗi ISO-8601 như `2026-12-01T10:00:00Z` có thể được Telegraf parser chuyển thành timestamp trước khi tạo line protocol, hoặc dùng trong truy vấn; nó không thay số epoch ở cuối dòng line protocol.

## 3. Unix epoch, UTC và các đơn vị thời gian

Unix epoch đếm thời gian từ `1970-01-01T00:00:00Z`. Epoch biểu diễn một thời điểm tuyệt đối, không mang timezone địa phương. Cùng một thời điểm khi hiển thị ở Việt Nam (UTC+07:00) có giờ đồng hồ tăng 7 tiếng, nhưng không phải một timestamp khác.

Giả sử phép đo diễn ra lúc **2026-12-01 10:00:00 UTC** (17:00:00 tại Việt Nam):

| Đơn vị | Ký hiệu thường dùng | Giá trị epoch tương ứng |
|---|---|---:|
| Giây | `s` | `1796119200` |
| Milliseconds | `ms` | `1796119200000` |
| Microseconds | `us` hoặc `u` tùy API | `1796119200000000` |
| Nanoseconds | `ns` | `1796119200000000000` |

Bốn giá trị là **cùng một thời điểm**, chỉ khác đơn vị đếm. Không đổi precision mà giữ nguyên giá trị số, hoặc đổi số mà quên đổi precision.

### 3.1. Precision là đơn vị diễn giải, không phải độ chính xác của đồng hồ

`precision` trả lời: **một đơn vị trong số nguyên timestamp tương ứng bao nhiêu thời gian?** Nó không:

- Đồng bộ đồng hồ thiết bị với NTP.
- Tạo ra độ chính xác vật lý mà cảm biến không đo được.
- Sửa timestamp bị sai timezone hoặc clock skew.
- Tự đọc một field tên `measured_at` để thay timestamp cuối dòng.
- Làm phép đo chính xác hơn chỉ vì con số có nhiều chữ số.

Một cảm biến lấy mẫu mỗi 10 giây vẫn có thể gửi epoch nanoseconds; điều đó không có nghĩa cảm biến đo chính xác tới nanosecond.

### 3.2. Timestamp trong truy vấn khác precision trong API ghi

Truy vấn có thể dùng thời gian RFC3339:

```text
2026-12-01T10:00:00Z
2026-12-01T17:00:00+07:00
```

Hai chuỗi là cùng một thời điểm. Trong khi đó `precision=s` hoặc `precision=ns` là tham số của **API ghi**, dùng để diễn giải số nguyên timestamp trong line protocol. Không cần thêm precision vào câu InfluxQL/Flux/SQL chỉ vì query dùng RFC3339.

## 4. Timestamp tường minh: khi nào cần gửi?

Khi ứng dụng hoặc cảm biến biết thời điểm sự kiện thực sự xảy ra, hãy gửi timestamp tường minh:

```text
# Đo lúc 2026-12-01T10:00:00Z; epoch giây.
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
```

Ưu điểm:

- Giữ được thời gian đo khi mạng gián đoạn và thiết bị gửi bù.
- Ghép số đo với log/event từ hệ thống khác theo cùng mốc UTC.
- Truy vấn theo cửa sổ thời gian phản ánh thời điểm đo mà producer cung cấp.
- Có thể tái lập và đối chiếu một khoảng dữ liệu trong kiểm thử.

Tuy nhiên timestamp tường minh chỉ đáng tin khi **nguồn thời gian có chất lượng**. Nếu đồng hồ cảm biến sai 3 phút, InfluxDB vẫn lưu timestamp mà client gửi. Phải kiểm tra đồng hồ ở nguồn/gateway; không tự ý thay timestamp rồi tuyên bố đó là thời gian đo thực.

### 4.1. Mẫu cảm biến có timestamp rõ ràng

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=28.4,humidity_pct=66.0 1796119200000000000
```

Dòng này dùng nanoseconds. Nếu API được gọi với `precision=ns`, nó biểu diễn đúng `2026-12-01T10:00:00Z`. Nếu gửi cùng con số nhưng khai báo `precision=s`, server sẽ diễn giải nó thành số giây — giá trị vượt xa khoảng timestamp thông thường và có thể bị từ chối.

### 4.2. Không có timestamp: server gán thời điểm hiện tại

Line protocol cho phép bỏ timestamp:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4
```

Khi đó InfluxDB dùng **thời gian hiện tại của server tại lúc xử lý điểm ghi** (được biểu diễn theo UTC). Cách này phù hợp khi mục tiêu là “lúc server quan sát được mẫu”, ví dụ một số metrics được collector thu ngay tại máy chủ.

Không phù hợp khi:

- Cảm biến offline 30 phút rồi gửi bù; các điểm cũ sẽ được đặt vào thời gian mới nếu không giữ event timestamp.
- Hàng đợi bị backlog; biểu đồ phản ánh lúc xử lý lại chứ không phải lúc phát sinh.
- Cần ghép số đo với sự kiện ở hệ thống khác theo thời điểm đo.
- Cần tái lập lịch sử từ dữ liệu replay/backfill.

**Timestamp mặc định không phải timestamp của thiết bị.** Nó là thời gian server gán cho điểm. Nếu cần cả hai mốc, dùng event time làm timestamp và lưu receive time/lag thành metadata có ngữ nghĩa rõ, hoặc ghi receive metrics riêng.

### 4.3. So sánh hai cách ghi

| Tiêu chí | Timestamp tường minh | Bỏ timestamp |
|---|---|---|
| Mốc thời gian | Do client/nguồn cung cấp | Server gán lúc xử lý |
| Cần đồng hồ nguồn | Có, nếu cần đúng event time | Không bắt buộc |
| Gửi bù dữ liệu cũ | Giữ được thời gian gốc | Mất lịch sử, điểm mang thời gian mới |
| Ghép với log/event khác | Tốt nếu cùng chuẩn UTC | Chỉ phản ánh lúc server nhận |
| Rủi ro chính | Sai clock, sai epoch unit, sai precision | Sai ngữ nghĩa thời gian khi retry/backfill |
| Phù hợp | Sensor có timestamp, event stream | Metrics thu tại server, dữ liệu chỉ cần arrival time |

## 5. Tham số precision theo thế hệ InfluxDB

Tham số precision nằm trong **query string của HTTP write API**. Nó áp dụng cho timestamp số nguyên trong toàn bộ request, không phải từng field hay từng dòng riêng biệt. Nếu batch có nhiều nguồn với đơn vị khác nhau, phải chuẩn hóa về một đơn vị trước khi gửi hoặc chia thành request riêng.

### 5.1. InfluxDB 1.x OSS — `/write`

Endpoint v1 thường dùng:

```text
POST /write?db=<database>&precision=<unit>
```

- Mặc định nếu bỏ `precision`: **nanoseconds**.
- Các ký hiệu thường dùng: `ns`, `u` (microseconds), `ms`, `s`, `m`, `h`.
- Gửi epoch seconds thì khai báo `precision=s`.
- Database/RP phải được chọn theo quy tắc v1; precision không quyết định DB/RP.

Ví dụ:

```bash
# InfluxDB 1.x OSS, epoch giây 1796119200.
curl -i -X POST \
  "http://localhost:8086/write?db=sensors&precision=s" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

Nếu server bật authentication, bổ sung credential theo cấu hình thực tế. Không dùng ví dụ local không auth cho endpoint public.

### 5.2. InfluxDB 2.x OSS — `/api/v2/write`

Endpoint v2-native:

```text
POST /api/v2/write?org=<org>&bucket=<bucket>&precision=<unit>
```

- Mặc định precision: **nanoseconds**.
- Các giá trị thường dùng: `ns`, `us`, `ms`, `s`, `m`, `h`.
- Request cần token có quyền ghi vào bucket.
- `org` và `bucket` định tuyến tài nguyên v2; precision chỉ định đơn vị timestamp.

Ví dụ gửi milliseconds:

```bash
# InfluxDB 2.x OSS; epoch ms 1796119200000.
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=ms" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200000'
```

V1-compatible API trên 2.x dùng `/write?db=...&rp=...` và DBRP mapping; không nhầm với API v2-native. Khi dùng client cũ, kiểm tra mapping và credential riêng. DBRP không tự đổi timestamp.

### 5.3. InfluxDB 3 Core — native v3 write và API tương thích

Native line protocol endpoint:

```text
POST /api/v3/write_lp?db=<database>&precision=<unit>
```

Với **InfluxDB 3 Core native v3 API**, precision mặc định là `auto`. Các giá trị tường minh:

| Giá trị precision v3 | Đơn vị timestamp |
|---|---|
| `auto` | Server suy đoán đơn vị từ độ lớn timestamp |
| `second` | Giây |
| `millisecond` | Milliseconds |
| `microsecond` | Microseconds |
| `nanosecond` | Nanoseconds |

Ví dụ native v3 với epoch seconds:

```bash
# InfluxDB 3 Core; database sensors và token đã tồn tại.
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  -H "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

Dù `auto` tiện cho dữ liệu epoch thông thường, production và integration test nên **khai báo precision tường minh**. Với timestamp synthetic, dữ liệu gần epoch, giá trị nhỏ hoặc ngoài khoảng thường gặp, suy đoán theo độ lớn có thể không phản ánh ý định producer.

Các API tương thích v1/v2 trên Core (ví dụ `/write`, `/api/v2/write`) giữ hợp đồng của endpoint tương ứng; không áp dụng tên đơn vị dài `second`/`millisecond` của native v3 một cách máy móc. Chọn precision theo đúng endpoint và tài liệu phiên bản đang chạy.

### 5.4. Bảng chọn nhanh

| Server / endpoint | URL path | Precision mặc định | Ví dụ epoch seconds |
|---|---|---|---|
| InfluxDB 1.x OSS | `/write` | `ns` | `precision=s` |
| InfluxDB 2.x OSS native | `/api/v2/write` | `ns` | `precision=s` |
| InfluxDB 2.x OSS v1-compatible | `/write` | `ns` | `precision=s` |
| InfluxDB 3 Core native | `/api/v3/write_lp` | `auto` | `precision=second` |
| InfluxDB 3 Core v1/v2-compatible | `/write` hoặc `/api/v2/write` | Theo hợp đồng compatibility tương ứng | Dùng ký hiệu precision của endpoint v1/v2 |

Không nhìn thấy “InfluxDB 3” rồi chọn `precision=second` cho mọi request; native v3 và compatibility endpoint có **tên precision khác nhau**.

## 6. Hậu quả khi precision không khớp

Precision là hệ số diễn giải. Cùng một số nguyên có thể trỏ tới những thời điểm khác xa nhau nếu chọn sai đơn vị.

Giá trị intended là **1796119200 giây**:

| Giá trị được gửi | Precision server hiểu | Kết quả |
|---|---|---|
| `1796119200` | `s` | 2026-12-01T10:00:00Z — đúng |
| `1796119200` | `ns` | 1970-01-01T00:00:01.796119200Z — gần epoch |
| `1796119200000` | `ms` | 2026-12-01T10:00:00Z — đúng |
| `1796119200000` | `ns` | 1970-01-01T00:29:56.119200Z — sai |
| `1796119200000000000` | `ns` | 2026-12-01T10:00:00Z — đúng |
| `1796119200000000000` | `s` | Vượt khoảng timestamp hợp lệ — có thể bị từ chối |

### 6.1. Dấu hiệu nhận biết

- Dashboard trống khi query `now() - 15m`, nhưng điểm thực ra nằm gần năm 1970.
- Điểm xuất hiện ở tương lai rất xa do nanoseconds bị hiểu thành seconds.
- API ghi trả HTTP 204 nhưng query theo khoảng RFC3339 dự kiến không tìm thấy điểm.
- Các batch của cùng producer nằm ở các mốc bất thường do batch này gửi ms, batch khác gửi ns.
- Retention loại điểm vì timestamp bị hiểu thành quá cũ.
- Hai giá trị vốn cùng thời điểm bị ghi thành hai timestamp khác nhau do precision không thống nhất.

### 6.2. Quy trình sửa lỗi

1. Xác định đơn vị gốc ở producer; không suy đoán chỉ từ số chữ số.
2. Kiểm tra giá trị số nguyên trước khi serialize line protocol.
3. Chọn `precision` đúng endpoint hoặc chuẩn hóa toàn bộ timestamp về một đơn vị.
4. Ghi một điểm thử với timestamp cố định và query đúng khoảng RFC3339.
5. Chỉ sau khi readback đúng mới gửi batch lớn.
6. Nếu đã ghi sai, xác định phạm vi thời gian và retention, sau đó lập kế hoạch sửa/xóa/tái nhập bằng công cụ được hỗ trợ; không cố “sửa” bằng cách đổi precision của query.

## 7. Batch và quy tắc precision

Một HTTP write request thường chứa nhiều dòng:

```text
sensor_temperature,device_id=s01 value_c=28.4 1796119200
sensor_temperature,device_id=s02 value_c=29.1 1796119210
sensor_temperature,device_id=s03 value_c=27.9 1796119220
```

Tham số `precision=s` áp dụng cho **cả batch**. Không gửi dòng đầu là seconds, dòng thứ hai là milliseconds, dòng thứ ba là nanoseconds trong cùng request rồi kỳ vọng server tự hiểu từng dòng. Ngay cả `auto` của native v3 cũng không phải lý do tốt để trộn đơn vị.

Nếu nhiều nguồn khác nhau:

- Chuẩn hóa timestamp về một đơn vị tại collector.
- Ghi đơn vị vào schema contract/tài liệu API; không thêm hậu tố tùy tiện vào field name.
- Chia batch theo precision nếu chưa thể chuẩn hóa.
- Giữ timestamp từng dòng đúng; thứ tự dòng trong batch không thay thế timestamp.
- Khi API trả lỗi, đọc body lỗi và kiểm tra dữ liệu thực tế theo semantics endpoint.

Ví dụ batch thống nhất seconds:

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary @sensor-batch.lp
```

File `sensor-batch.lp` chứa các dòng có epoch seconds. Nếu một dòng bỏ timestamp, server gán thời điểm hiện tại cho dòng đó; các timestamp có sẵn vẫn được hiểu theo precision của request.

## 8. Telegraf: timestamp parser và precision đầu vào

Telegraf có thể lấy timestamp từ payload JSON hoặc tạo metric với thời gian thu thập. Với cảm biến MQTT, cần phân biệt **thời gian đo** trong payload với thời gian agent nhận.

Ví dụ payload (Unix milliseconds UTC):

```json
{
  "device_id": "s01",
  "measured_at_ms": 1796119200000,
  "temperature_c": 28.4
}
```

Cấu hình input `json_v2`:

```toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://localhost:1883"]
  topics = ["factory/sensors/+/readings"]
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "sensor_temperature"
    timestamp_path = "measured_at_ms"
    timestamp_format = "unix_ms"

    [[inputs.mqtt_consumer.json_v2.tag]]
      path = "device_id"

    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"
```

`timestamp_format = "unix_ms"` nói với parser rằng payload chứa epoch milliseconds. Telegraf chuyển giá trị đó thành timestamp nội bộ của metric trước khi output plugin serialize line protocol. Nếu bỏ `timestamp_path`, metric có thể mang thời gian input/agent tạo nó — không còn là thời gian đo trong payload.

**Hai lớp cần phân biệt:**

- `timestamp_format`: cách Telegraf đọc trường timestamp đầu vào.
- `precision` của HTTP API: cách InfluxDB diễn giải số nguyên timestamp trong request.

Khi dùng output plugin chính thức, plugin tự serialize metric và quản lý precision giao thức. Không chỉnh tay URL precision ngoài luồng cấu hình plugin nếu chưa hiểu hành vi phiên bản Telegraf đang dùng.

### 8.1. Payload dạng RFC3339

Nếu payload có:

```json
{
  "measured_at": "2026-12-01T17:00:00+07:00",
  "temperature_c": 28.4
}
```

thì thời điểm tương đương `2026-12-01T10:00:00Z`. Parser `json_v2` có thể dùng Go reference time layout:

```toml
[[inputs.mqtt_consumer.json_v2]]
  measurement_name = "sensor_temperature"
  timestamp_path = "measured_at"
  timestamp_format = "2006-01-02T15:04:05Z07:00"
```

Không dùng format Java `yyyy-MM-dd HH:mm:ss` cho Go parser. Nếu chuỗi không có offset/timezone, phải biết timezone của nguồn mới diễn giải chính xác.

## 9. Kiểm tra write/readback bằng timestamp xác định

Để tránh kiểm thử sai do `now()` hoặc retention, dùng mốc cụ thể còn nằm trong thời gian lưu giữ. Mốc `2026-12-01T10:00:00Z` dưới đây chỉ là ví dụ; khi thực hành ở thời điểm khác, chọn timestamp gần hiện tại hơn hoặc điều chỉnh retention cho database/bucket test.

### 9.1. InfluxDB 1.x OSS

Ghi epoch giây:

```bash
curl -i -X POST \
  "http://localhost:8086/write?db=sensors&precision=s" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

Đọc lại bằng InfluxQL:

```sql
SELECT "value_c"
FROM "sensor_temperature"
WHERE time >= '2026-12-01T09:59:00Z'
  AND time < '2026-12-01T10:01:00Z'
  AND "device_id" = 's01'
```

### 9.2. InfluxDB 2.x OSS

Ghi epoch milliseconds:

```bash
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=sensors&precision=ms" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200000'
```

Đọc lại bằng Flux:

```flux
from(bucket: "sensors")
  |> range(
    start: 2026-12-01T09:59:00Z,
    stop: 2026-12-01T10:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c" and
    r.device_id == "s01"
  )
```

### 9.3. InfluxDB 3 Core native API

Ghi epoch seconds:

```bash
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=second" \
  -H "Authorization: Bearer ${INFLUXDB3_TOKEN}" \
  --data-binary 'sensor_temperature,device_id=s01 value_c=28.4 1796119200'
```

Đọc lại bằng SQL:

```sql
SELECT time, device_id, value_c
FROM sensor_temperature
WHERE time >= '2026-12-01T09:59:00Z'
  AND time < '2026-12-01T10:01:00Z'
  AND device_id = 's01'
ORDER BY time
```

**Điều kiện PASS:** có điểm `value_c=28.4` với thời gian chính xác `2026-12-01T10:00:00Z`, nằm trong database/bucket đã chọn. Nếu HTTP trả `204` nhưng query không thấy, kiểm tra precision, đích ghi, token đọc, retention và cửa sổ thời gian trước khi kết luận lỗi lưu.

## 10. Timestamp và các vấn đề dễ nhầm

### 10.1. Múi giờ không phải precision

Epoch là số giây/milliseconds/... kể từ mốc UTC. Không cộng thêm 7 giờ vào epoch chỉ vì người dùng ở Việt Nam. Nếu payload là `2026-12-01T17:00:00+07:00`, parser đã có offset; kết quả là `2026-12-01T10:00:00Z`.

Sai lầm phổ biến:

- Lấy giờ địa phương `17:00` rồi gắn nhãn `Z`, tạo lệch +7 giờ.
- Lấy epoch milliseconds nhưng khai báo `precision=s`.
- Lấy epoch seconds nhưng bỏ `precision` ở API v1/v2.
- Chuyển timezone ở cả producer và collector, vô tình áp offset hai lần.

### 10.2. Precision không phải sampling interval

Một thiết bị phát mẫu mỗi 10 giây có thể dùng timestamp nanoseconds; khoảng cách giữa hai điểm vẫn là 10 giây.

- **Sampling interval:** tần suất thu thập, ví dụ 10s.
- **Timestamp precision:** đơn vị số nguyên biểu diễn thời gian, ví dụ ns.
- **Clock accuracy:** độ lệch đồng hồ so với chuẩn, ví dụ ±50ms.

Ba đại lượng phải được thiết kế và giám sát riêng.

### 10.3. Hai điểm cùng timestamp có thể thành một điểm logic

InfluxDB nhận diện điểm bằng measurement/table, tag set và timestamp. Hai dòng có cùng các thành phần này là điểm trùng; field sets có thể được hợp nhất theo quy tắc của phiên bản. Sai precision có thể làm hai giá trị vốn cùng thời điểm bị ghi ở **hai timestamp khác nhau**, hoặc làm các mẫu khác nhau dồn vào cùng mốc nếu producer làm tròn quá thô.

Chọn precision đủ cho nhịp lấy mẫu và hợp đồng dữ liệu. Ví dụ cảm biến mỗi 10 giây không cần nanoseconds để phân biệt mẫu, nhưng dùng ns mặc định vẫn hợp lệ nếu client serialize đúng ns. Điều cần thiết là **mọi producer thống nhất**.

### 10.4. Dữ liệu gửi bù phải giữ event timestamp

Khi cảm biến offline rồi gửi bù, nếu payload có timestamp đo đáng tin thì giữ nguyên. Đừng bỏ timestamp chỉ vì muốn server tự gán giờ nhận; nếu cần đo độ trễ, ghi thêm receive time/lag riêng. Precision đúng không tự sửa event time sai.

## 11. Quy trình chọn timestamp và precision cho nguồn mới

1. **Xác định ý nghĩa:** timestamp đại diện thời điểm đo, thời điểm phát event hay thời điểm collector nhận?
2. **Chốt định dạng đầu vào:** epoch number hay chuỗi RFC3339 có timezone/offset.
3. **Chốt đơn vị epoch:** s, ms, us hoặc ns; ghi rõ trong schema contract/API.
4. **Chọn endpoint:** v1 `/write`, v2 `/api/v2/write`, Core native `/api/v3/write_lp` hoặc compatibility endpoint.
5. **Khai báo precision:** không dựa vào default trong code production; Core native nên dùng đơn vị tường minh thay vì `auto`.
6. **Kiểm tra batch:** mọi timestamp trong request theo cùng đơn vị; chia batch nếu nguồn chưa chuẩn hóa.
7. **Ghi điểm thử:** dùng mốc cố định và tag riêng, tránh ảnh hưởng dữ liệu thật.
8. **Query readback:** kiểm tra timestamp UTC, value, measurement/table, bucket/database và retention.
9. **Test lỗi:** thử sai precision trong môi trường thử và xác nhận monitoring phát hiện timestamp gần epoch/tương lai.
10. **Tài liệu hóa:** ghi đơn vị, timezone, clock source, parser format, endpoint và quy tắc retry.

## 12. Bài tập thực hành có lời giải

### Bài tập 1 — Cùng thời điểm, khác precision

Một cảm biến đo lúc `2026-12-01T10:00:00Z`. Điền giá trị timestamp:

| Đơn vị | Đáp án |
|---|---:|
| seconds | `1796119200` |
| milliseconds | `1796119200000` |
| microseconds | `1796119200000000` |
| nanoseconds | `1796119200000000000` |

### Bài tập 2 — Tìm lỗi default precision

Client v2 gửi:

```text
sensor_temperature,device_id=s01 value_c=28.4 1796119200
```

Request không có `precision`. Điểm được diễn giải vào khoảng thời gian nào?

**Đáp án:** v2 mặc định nanoseconds. Số trên là khoảng `1970-01-01T00:00:01.796119200Z`, không phải năm 2026. Sửa bằng `&precision=s` hoặc chuyển timestamp sang nanoseconds.

### Bài tập 3 — Chọn API v3 đúng

Ứng dụng ghi epoch milliseconds `1796119200000` vào InfluxDB 3 Core:

- Native `/api/v3/write_lp`: dùng `precision=millisecond`.
- Compatibility `/api/v2/write`: dùng ký hiệu theo hợp đồng v2, ví dụ `precision=ms`.
- Không dùng `precision=s` hoặc `precision=second` khi số đang là milliseconds.

### Bài tập 4 — Timestamp mặc định hay tường minh?

Gateway nhận gói MQTT lúc 10:01:10; payload chứa `measured_at=10:00:10 UTC`. Nếu cần vẽ lịch sử đo cảm biến, timestamp nào nên dùng?

**Đáp án:** giữ **event time 10:00:10 UTC** làm timestamp điểm; nếu cần đo lag, lưu receive time hoặc `observed_lag_ms` riêng. Nếu bỏ timestamp, InfluxDB gán giờ server xử lý gần 10:01:10 và lịch sử đo bị dịch.

### Bài tập 5 — Một batch có hai đơn vị

Client có ba dòng: epoch seconds, milliseconds và nanoseconds. Có thể gửi chung một request với `precision=auto` của Core native không?

**Đáp án:** không nên. Precision là hợp đồng chung của request; ngay cả `auto` cũng không thay thế chuẩn hóa dữ liệu. Hãy đổi tất cả về một đơn vị rồi gửi cùng batch, hoặc chia batch theo đơn vị.

### Bài tập 6 — Vì sao query trống?

HTTP write trả `204` khi ghi timestamp `1796119200`. Dashboard query `now() - 5m` không thấy điểm.

**Đáp án:** nếu endpoint v1/v2 bỏ precision, server mặc định ns và điểm nằm gần năm 1970. Nếu native v3 dùng `auto`, kiểm tra cách suy đoán. Query khoảng RFC3339 chứa thời điểm thực tế đã lưu để chẩn đoán; sau đó sửa producer và xử lý dữ liệu sai theo kế hoạch.

## 13. Checklist bàn giao timestamp/precision

- [ ] Đã xác định timestamp là event time hay receive time.
- [ ] Timestamp tường minh dùng epoch integer; không chèn RFC3339 string vào line protocol.
- [ ] Đơn vị s/ms/us/ns được tài liệu hóa.
- [ ] Đã tính đến default ns của API v1/v2 và default auto của native v3 Core.
- [ ] Endpoint và tên precision phù hợp với phiên bản.
- [ ] Không trộn đơn vị timestamp trong cùng batch.
- [ ] Telegraf parser đọc đúng `timestamp_path` và `timestamp_format`.
- [ ] Timezone/offset được chuẩn hóa UTC một lần.
- [ ] Write test có timestamp cố định và query readback đúng UTC.
- [ ] Có giám sát timestamp gần epoch hoặc tương lai bất thường.
- [ ] Retry/backfill giữ event timestamp khi nguồn đáng tin.
- [ ] Tài liệu producer ghi phiên bản InfluxDB và Telegraf cụ thể.

## 14. Kết luận

Timestamp tường minh giúp InfluxDB giữ **thời điểm mà producer xác định**, phù hợp với cảm biến, metrics và sự kiện cần phân tích lịch sử. Khi bỏ timestamp, server gán **thời điểm xử lý điểm ghi**, thích hợp khi đó chính là mốc quan sát mong muốn. Tham số `precision` cho biết số nguyên timestamp được tính theo đơn vị nào; nó không sửa đồng hồ nguồn và không tự đổi giá trị số.

Hãy coi timestamp và precision là một phần của **hợp đồng dữ liệu**: producer xác định ý nghĩa và đơn vị; parser chuyển đổi đúng; API nhận đúng precision; query readback xác minh UTC. **InfluxDB 1.x/2.x write API mặc định nanoseconds, còn native InfluxDB 3 Core `/api/v3/write_lp` mặc định `auto`** — cần ghi rõ khác biệt này trong cấu hình và kiểm thử.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 1.x — *Line protocol reference*, timestamp và precision: https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/
2. InfluxDB 1.x — *Write data HTTP API*, tham số `precision`: https://docs.influxdata.com/influxdb/v1/api/write/
3. InfluxDB 2.x — *Line protocol*, timestamp và Unix epoch: https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/
4. InfluxDB 2.x — *Write data HTTP API*, precision mặc định và tham số: https://docs.influxdata.com/influxdb/v2/api/write-data/
5. InfluxDB 2.x — *InfluxDB 1.x compatibility API*, write endpoint: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/write/
6. InfluxDB 3 Core — *Write line protocol*, native v3 endpoint và precision: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
7. InfluxDB 3 Core — *Line protocol reference*, timestamp và kiểu dữ liệu: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
8. Telegraf — *JSON v2 input data format*, `timestamp_path` và `timestamp_format`: https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/
9. InfluxDB 3 Core — *Write data with Telegraf*: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
