# Ghi nhiều field và nhiều điểm trong cùng một payload

> **Chương:** Line Protocol. **Phạm vi:** cú pháp và tổ chức payload ghi dữ liệu chuỗi thời gian trong InfluxDB, tập trung vào **InfluxDB OSS 2.x** và HTTP Write API v2. Bài đi sâu vào hai cấu trúc: **nhiều field trong cùng một point** và **nhiều point trong một payload**. Mục tiêu là tạo batch đúng cú pháp, giữ đúng timestamp/tag/field, kiểm chứng dữ liệu sau ghi và tránh ghi đè ngoài ý muốn khi retry.

Một cảm biến có thể gửi nhiệt độ, độ ẩm và mức pin tại cùng một thời điểm. Thay vì gửi ba request riêng, ta biểu diễn ba giá trị trong **một field set** của một point. Một gateway có thể gửi dữ liệu của nhiều cảm biến và nhiều thời điểm trong **một HTTP request**, với mỗi point nằm trên một dòng Line Protocol. Hiểu rõ dấu phẩy, dấu cách và newline giúp payload vừa đúng cú pháp, vừa giảm overhead và bảo toàn ý nghĩa dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đọc và viết đúng cấu trúc Line Protocol: **measurement, tag set, field set và timestamp**.
2. Biểu diễn nhiều field có chung measurement, tag set và thời điểm trong **một point**.
3. Biểu diễn nhiều point (cùng hoặc khác measurement, tag set, timestamp) bằng **nhiều dòng trong một payload**.
4. Phân biệt vai trò dấu phẩy, dấu cách và newline; escape ký tự đặc biệt đúng vị trí.
5. Chọn kiểu dữ liệu field và timestamp precision phù hợp; nhận diện xung đột kiểu.
6. Ghi một batch bằng CLI và HTTP API của InfluxDB OSS 2.x, truy vấn lại bằng Flux và hiểu cách pivot hiển thị nhiều field.
7. Xử lý duplicate point, partial write, retry và kích thước batch an toàn.
8. Hiểu cách Telegraf chuyển nhiều metric thành nhiều dòng Line Protocol và phân biệt kiểm tra input với ghi output.

## 2. Cấu trúc một dòng Line Protocol

Một dòng Line Protocol biểu diễn **một point**:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [timestamp]
```

Có ba vùng, ngăn cách bởi dấu cách:

1. **Measurement và tag set** — tên loại dữ liệu và các nhãn định danh/bộ lọc.
2. **Field set** — một hoặc nhiều cặp key/value.
3. **Timestamp** — tùy chọn; nếu có thì đứng cuối dòng và dùng đơn vị được khai báo trong request/CLI.

Ví dụ:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
```

Diễn giải:

| Thành phần | Nội dung | Ý nghĩa |
|---|---|---|
| Measurement | `env_sensor` | Nhóm dữ liệu cảm biến môi trường |
| Tags | `device_id=s-01`, `site=hcm` | Định danh thiết bị và địa điểm |
| Field set | `temperature_c=28.4`, `humidity_pct=65.2`, `battery_pct=94i` | Ba giá trị đo tại cùng một point |
| Timestamp | `1704067200` | Unix epoch **seconds** nếu ghi với `precision=s` |

Dòng trên chỉ có **một point**, mặc dù có ba field. Các field dùng chung measurement, tag set và timestamp. InfluxDB không hiểu rằng nhiệt độ có thời điểm riêng còn độ ẩm có thời điểm khác trong cùng dòng; nếu thời điểm đo khác nhau, phải ghi thành point riêng.

### 2.1 Dấu phẩy, dấu cách và newline có nhiệm vụ khác nhau

| Ký tự phân cách | Vai trò | Ví dụ |
|---|---|---|
| Dấu phẩy `,` | Phân tách các tag hoặc các field trong cùng một dòng | `device_id=s-01,site=hcm`; `temperature_c=28.4,humidity_pct=65.2` |
| Dấu cách | Phân tách measurement/tag set với field set; và field set với timestamp nếu timestamp có mặt | `env_sensor,site=hcm temperature_c=28.4 1704067200` |
| Newline | Kết thúc một point và bắt đầu point tiếp theo trong cùng payload | Dòng cảm biến s-01, newline, dòng cảm biến s-02 |

**Không dùng dấu phẩy để phân tách hai point.** Dấu phẩy chỉ phân tách thành phần trong một dòng. **Không dùng dấu cách để tách field thành các point.** Nếu một point có nhiều field, đặt chúng trong cùng field set và ngăn bằng dấu phẩy.

## 3. Nhiều field trong cùng một point

### 3.1 Khi nào nên gộp nhiều field?

Gộp các field khi chúng mô tả **cùng một thực thể, cùng một lần quan sát và cùng timestamp**. Ví dụ cảm biến s-01 tại HCM đọc nhiệt độ, độ ẩm và mức pin cùng lúc:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
```

Một point có ba field:

- `temperature_c` là float `28.4`.
- `humidity_pct` là float `65.2`.
- `battery_pct` là integer `94` do hậu tố `i`.
- Tất cả cùng `device_id`, `site` và timestamp.

Ưu điểm:

- Giảm phần lặp lại của measurement, tag set và timestamp trong payload.
- Một lần ghi biểu diễn trọn bộ số đo đồng thời.
- Dễ kiểm tra các giá trị cùng lần đo bằng Flux `pivot()`.
- Tránh tạo các chuỗi logic tách biệt không cần thiết chỉ vì mỗi đại lượng có một dòng riêng.

### 3.2 Khi nào không nên gộp?

Không gộp nếu các giá trị **không cùng thời điểm hoặc không cùng ngữ nghĩa**.

Ví dụ gateway nhận nhiệt độ lúc 00:00:00 nhưng độ ẩm chỉ được cập nhật lúc 00:00:05. Nếu ghi cả hai field trong một point timestamp 00:00:00, người đọc sẽ hiểu sai rằng hai giá trị cùng được đo tại thời điểm đó. Hãy ghi thành hai point:

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
env_sensor,device_id=s-01 humidity_pct=65.2 1704067205
```

Cũng không nên gộp sự kiện `door_opened` xảy ra lúc 00:00:02 vào point nhiệt độ đo lúc 00:00:00 nếu không có quy ước nghiệp vụ cho phép. Sự kiện có timestamp và measurement riêng sẽ dễ truy vấn/đếm hơn.

**Quy tắc thực tế:** một point là một nhóm field cùng measurement, tag set và timestamp. Nếu bất kỳ thành phần nào khác, hãy xem xét một point khác.

### 3.3 Kiểu dữ liệu field trong field set

Line Protocol phân biệt kiểu dữ liệu bằng cú pháp giá trị:

| Kiểu field | Ví dụ | Cách đọc |
|---|---|---|
| Float | `temperature_c=28.4` | Số thực; số không có hậu tố integer thường được hiểu là float |
| Signed integer | `battery_pct=94i` | Số nguyên có hậu tố `i` |
| Unsigned integer | `bytes_total=2048u` | Số nguyên không dấu với hậu tố `u` ở các phiên bản hỗ trợ |
| Boolean | `opened=true` | Giá trị logic |
| String | `state="running"` | Chuỗi phải đặt trong dấu nháy kép |

Ví dụ nhiều kiểu trong một field set:

```text
device_status,device_id=s-01 temperature_c=28.4,battery_pct=94i,charging=true,state="normal" 1704067200
```

**Lưu ý kiểu dữ liệu:** cùng một field key cần giữ kiểu nhất quán. Trong InfluxDB OSS 2.x/TSM, một field key không thể đổi kiểu tùy tiện trong cùng shard; xung đột kiểu thường trả lỗi ghi. Việc kiểu có thể khác ở các shard khác nhau không phải lý do để thiết kế schema thay đổi kiểu theo thời gian. Nếu một giá trị cần đổi từ integer sang float hoặc string, hãy xử lý migration/schema có chủ đích, có thể dùng field key mới và chuyển đổi ở lớp truy vấn.

### 3.4 Tránh field key trùng trong cùng field set

Không gửi hai giá trị cùng field key trong một point như một cách lưu lịch sử:

```text
env_sensor,device_id=s-01 temperature_c=28.4,temperature_c=29.0 1704067200
```

Một field key trong field set cần có một giá trị xác định. Nếu có hai lần đo, dùng hai timestamp hoặc một schema khác biểu diễn hai nguồn đo (ví dụ tag `sensor_channel` nếu tập giá trị hữu hạn và phù hợp truy vấn).

## 4. Nhiều point trong cùng một payload

### 4.1 Một dòng là một point; nhiều dòng là nhiều point

Payload có thể chứa nhiều dòng Line Protocol. Mỗi dòng có measurement/tag set/field set/timestamp riêng:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
env_sensor,device_id=s-01,site=hcm temperature_c=28.5,humidity_pct=65.0,battery_pct=94i 1704067210
env_sensor,device_id=s-02,site=hcm temperature_c=29.1,humidity_pct=61.0,battery_pct=87i 1704067200
door_event,device_id=d-01,site=hcm opened=true 1704067205
```

Payload trên có **4 point**:

| Dòng | Measurement | Device | Timestamp | Số field |
|---:|---|---|---|---:|
| 1 | `env_sensor` | `s-01` | 00:00:00Z | 3 |
| 2 | `env_sensor` | `s-01` | 00:00:10Z | 3 |
| 3 | `env_sensor` | `s-02` | 00:00:00Z | 3 |
| 4 | `door_event` | `d-01` | 00:00:05Z | 1 |

Các dòng có thể dùng cùng measurement nhưng khác tag/timestamp, hoặc khác measurement khi payload đại diện cho nhiều loại dữ liệu. Dòng không cần có cùng số field. Mỗi point tự mô tả bộ tags/fields của nó.

### 4.2 Vì sao gửi nhiều point trong một request?

Nếu gateway thu 100 điểm và gửi 100 HTTP request, overhead mạng, TLS, xác thực và xử lý request sẽ lớn hơn so với gửi một batch có 100 dòng. Batching giúp:

- Giảm số request và overhead kết nối.
- Tăng thông lượng khi ingest nhiều metrics.
- Gom dữ liệu của một chu kỳ flush hoặc một lô message.
- Giảm chi phí xử lý request ở client/server.

Tuy nhiên, **batch càng lớn không phải lúc nào cũng tốt hơn**. Batch quá lớn có thể làm tăng bộ nhớ, độ trễ trước khi gửi, chi phí retry và khả năng gặp giới hạn payload/request. Batch quá nhỏ lại làm tăng overhead. Hãy điều chỉnh theo tốc độ ingest, mạng, kích thước payload, độ trễ mong muốn và tài nguyên.

### 4.3 Payload không phải JSON array

HTTP Write API 2.x nhận **Line Protocol dạng text** trong request body. Đây là ví dụ đúng:

```text
env_sensor,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 1704067200
env_sensor,device_id=s-02 temperature_c=29.1,humidity_pct=61.0 1704067200
```

Không bọc thành JSON:

```json
[
  {"measurement":"env_sensor","device_id":"s-01","temperature_c":28.4},
  {"measurement":"env_sensor","device_id":"s-02","temperature_c":29.1}
]
```

JSON có thể là **định dạng đầu vào của Telegraf/parser** nếu được cấu hình; nó không phải body Line Protocol trực tiếp của `/api/v2/write`. Parser cần chuyển JSON thành metric/Line Protocol trước khi gửi.

## 5. Kết hợp nhiều field và nhiều point: payload hoàn chỉnh

Giả sử gateway nhà máy gửi mỗi 10 giây:

- Mỗi cảm biến môi trường gửi nhiệt độ, độ ẩm và pin cùng thời điểm.
- Mỗi cửa gửi một event khi mở.
- Hai thiết bị có thể có timestamp giống nhau nhưng tag `device_id` khác nhau.
- Một payload chứa dữ liệu thu được trong một lần flush.

Payload mẫu:

```text
env_sensor,device_id=s-01,site=hcm,zone=cold_a temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
env_sensor,device_id=s-02,site=hcm,zone=cold_b temperature_c=29.1,humidity_pct=61.0,battery_pct=87i 1704067200
env_sensor,device_id=s-01,site=hcm,zone=cold_a temperature_c=28.5,humidity_pct=65.0,battery_pct=94i 1704067210
door_event,device_id=d-01,site=hcm opened=true,event_source="reed_switch" 1704067205
door_event,device_id=d-02,site=hcm opened=false,event_source="reed_switch" 1704067215
```

Cách đọc:

- Có **5 dòng = 5 point**.
- Hai field set đầu có ba field; các dòng door event có hai field.
- `device_id`, `site`, `zone` là tag; chúng giúp lọc/nhóm theo nguồn.
- `temperature_c`, `humidity_pct`, `battery_pct`, `opened`, `event_source` là field.
- Timestamp cuối mỗi dòng là Unix **seconds** theo ví dụ.
- Dòng 1 và 2 cùng timestamp nhưng khác tag `device_id` nên là hai point riêng.
- Dòng 1 và 3 cùng device/tag nhưng khác timestamp nên là hai point riêng.
- Dòng door event có measurement riêng vì nó biểu diễn sự kiện cửa, không phải phép đo môi trường.

### 5.1 Cùng timestamp không đồng nghĩa cùng point

Hai dòng dưới đây là **hai point** vì tag set khác nhau:

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
env_sensor,device_id=s-02 temperature_c=29.1 1704067200
```

Hai dòng dưới đây có **cùng identity point** (measurement + tag set + timestamp):

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
env_sensor,device_id=s-01 humidity_pct=65.2 1704067200
```

InfluxDB hợp nhất field set của point trùng identity: field mới được thêm vào, còn nếu trùng field key thì giá trị ghi sau **ghi đè** giá trị cũ. Vì vậy, hai dòng cùng point có thể bổ sung field cho nhau, nhưng nếu gửi `temperature_c=29.0` sau `temperature_c=28.4` ở cùng timestamp thì giá trị cũ bị thay thế. Đây là hành vi cần hiểu khi retry hoặc khi nhiều producer ghi cùng khóa.

## 6. Escape ký tự và định dạng field đúng

Line Protocol dùng dấu phẩy, dấu cách và dấu bằng làm ký tự cú pháp. Nếu tên measurement/tag/field hoặc tag value chứa các ký tự đó, phải escape bằng dấu gạch chéo ngược `\` ở đúng vị trí.

### 6.1 Measurement, tag key/value và field key

Trong measurement, tag key/value và field key, các ký tự cần escape gồm:

- Dấu phẩy `,` → `\,`
- Dấu cách → `\ `
- Dấu bằng `=` → `\=`

Ví dụ:

```text
weather\,indoor,location=HCM\ District\ 1 sensor\ name=28.4
```

Diễn giải:

- Measurement: `weather,indoor`.
- Tag `location`: `HCM District 1`.
- Field key: `sensor name`.
- Field value: float `28.4`.
- Timestamp được bỏ trống, nên server gán thời điểm nhận.

### 6.2 String field value

String field value phải đặt trong dấu nháy kép. Nếu nội dung có dấu nháy kép, escape dấu nháy bằng `\`:

```text
door_event,device_id=d-01 message="door said \"open\", operator confirmed" 1704067205
```

Không dùng dấu nháy kép cho tag value theo cách dùng cho string field. Tag value là chuỗi trong phần tag set và phải escape ký tự phân cách theo quy tắc tag; nó không có cú pháp bao bằng dấu nháy như field string.

### 6.3 Dấu nháy và kiểu field

| Nội dung mong muốn | Line Protocol |
|---|---|
| Số đo 28.4 | `temperature_c=28.4` |
| Số nguyên 94 | `battery_pct=94i` |
| Boolean true | `opened=true` |
| Chuỗi running | `state="running"` |
| Chuỗi có dấu nháy | `message="sensor said \"ready\""` |

Không ghi chuỗi số có dấu nháy nếu muốn tính toán số học: `temperature_c="28.4"` là **string**, không phải float. Ngược lại, không bỏ dấu nháy khỏi chuỗi chữ: `state=running` không phải cú pháp field string đúng.

## 7. Timestamp precision áp dụng cho toàn request

Trong API ghi InfluxDB 2.x, tham số `precision` xác định đơn vị của **mọi timestamp số trong payload**. Mặc định là **nanoseconds (`ns`)**. Các giá trị thường dùng:

| Precision | Timestamp cho 2024-01-01T00:00:00Z |
|---|---:|
| `s` | `1704067200` |
| `ms` | `1704067200000` |
| `us` | `1704067200000000` |
| `ns` | `1704067200000000000` |

Nếu gửi epoch seconds `1704067200` nhưng bỏ `precision=s`, server sẽ hiểu số đó là nanoseconds và đặt point sai thời gian. Trong một payload, không có tham số precision riêng cho từng dòng; hãy chuẩn hóa mọi timestamp về cùng đơn vị trước khi batch.

**Không có timestamp:** Line Protocol cho phép bỏ timestamp cuối dòng. InfluxDB 2.x dùng thời gian server khi tiếp nhận để gán timestamp. Đây là cách thuận tiện cho smoke test hoặc metric tức thời, nhưng nếu sự kiện có event time từ sensor thì nên gửi timestamp gốc. Không trộn timestamp thiết bị và timestamp collector một cách thiếu quy ước trong cùng measurement.

**Hai mẫu sát nhau:** nếu hai lần đo của cùng measurement/tag set bị làm tròn về cùng timestamp theo precision quá thô, chúng có thể trở thành cùng một point và field key trùng sẽ bị ghi đè. Chọn precision đủ phân biệt mẫu; không tăng precision để giả tạo độ chính xác của đồng hồ.

## 8. Ghi payload nhiều dòng bằng CLI InfluxDB 2.x

Phần thực hành dùng **InfluxDB OSS 2.x**, CLI `influx` 2.x, organization `lab-ops` và bucket thử nghiệm `line_lab`. Bucket cần tồn tại trước khi ghi. Ví dụ timestamp lịch sử 2024 dùng bucket lab có retention đủ dài hoặc vô hạn; không ghi vào bucket production ngắn hạn.

### 8.1 Tạo bucket lab (nếu chưa có)

```bash
export INFLUX_HOST="http://127.0.0.1:8086"
export INFLUX_ORG="lab-ops"
export INFLUX_TOKEN="THAY_BANG_TOKEN_CO_QUYEN"

# Chỉ chạy nếu line_lab chưa tồn tại.
influx bucket create --org "$INFLUX_ORG" \
  --name line_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

Trong OSS 2.x, retention `0` có nghĩa **lưu vô hạn**. Chỉ dùng cho bucket lab khi có chủ đích; production nên có retention được quản lý.

### 8.2 Tạo file payload UTF-8

Tạo file `batch.lp` với nội dung sau; mỗi dòng là một point:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1704067200
env_sensor,device_id=s-01,site=hcm temperature_c=28.5,humidity_pct=65.0,battery_pct=94i 1704067210
env_sensor,device_id=s-02,site=hcm temperature_c=29.1,humidity_pct=61.0,battery_pct=87i 1704067200
```

Lưu file bằng UTF-8. **Không thêm dấu phẩy ở cuối field set**, không bọc mỗi dòng trong JSON và không nối hai point bằng dấu phẩy.

### 8.3 Ghi file bằng CLI

```bash
influx write \
  --org "$INFLUX_ORG" \
  --bucket line_lab \
  --precision s \
  --file ./batch.lp
```

`--precision s` áp dụng cho timestamp ở cả ba dòng. Khi ghi thành công, CLI không cần in ra nội dung từng point; dùng query để xác minh.

Có thể dùng stdin nếu công cụ/phiên bản CLI hỗ trợ luồng vào chuẩn; file payload thường thuận tiện hơn cho review và retry có kiểm soát.

## 9. Ghi cùng payload bằng HTTP Write API v2

HTTP API OSS 2.x nhận Line Protocol ở **body text**, không phải JSON. Dùng `--data-binary` để giữ nguyên byte/newline của file.

```bash
curl --include --request POST \
  "$INFLUX_HOST/api/v2/write?org=lab-ops&bucket=line_lab&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
```

**Kết quả mong đợi:** HTTP **204 No Content** khi ghi thành công. Phản hồi thành công không trả JSON liệt kê các point; phải truy vấn lại để kiểm tra nội dung.

Các tham số:

- `org=lab-ops`: organization nhận dữ liệu (có thể dùng organization ID).
- `bucket=line_lab`: bucket đích (tên hoặc ID theo API).
- `precision=s`: timestamp cuối dòng là epoch seconds.
- `Authorization: Token ...`: token có quyền **write** bucket đích.
- `Content-Type: text/plain`: body là Line Protocol.
- `--data-binary @batch.lp`: gửi file như dữ liệu nhị phân, bảo toàn newline.

**Không dùng** endpoint query `/api/v2/query` để ghi; endpoint này nhận Flux query. Cũng không gửi JSON array vào `/api/v2/write` rồi kỳ vọng server tự parse.

### 9.1 Phản hồi lỗi và partial write

Một payload nhiều dòng **không nên được xem là một transaction all-or-nothing**. Khi có dòng sai cú pháp, field type conflict, timestamp không hợp lệ hoặc lỗi ghi, server có thể trả lỗi/partial write; cần đọc response body và log để biết phần nào bị từ chối. Không kết luận tất cả dòng đều thành công chỉ vì một số point truy vấn được.

Quy trình xử lý:

1. Giữ nguyên bản payload gốc và ghi nhận request time, org, bucket, precision, response code/message.
2. Xác định dòng/field gây lỗi; kiểm tra dấu phẩy, khoảng trắng, escape, kiểu field và timestamp.
3. Chỉ retry dữ liệu có thể retry an toàn; giữ nguyên measurement, tag set, field keys và timestamp để tránh sinh point mới.
4. Truy vấn kiểm tra sau retry, vì một phần batch có thể đã được ghi.
5. Theo dõi số điểm kỳ vọng và số điểm đọc được; không dùng riêng HTTP status để đánh giá toàn bộ pipeline.

## 10. Truy vấn xác minh nhiều field và nhiều point bằng Flux

Sau khi ghi batch lịch sử, query theo thời gian tuyệt đối:

```flux
from(bucket: "line_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or
    r._field == "humidity_pct" or
    r._field == "battery_pct"
  )
  |> sort(columns: ["_time"])
```

Trong mô hình kết quả Flux, mỗi field thường được biểu diễn bằng các hàng có `_field` và `_value`. Vì vậy, ba field của cùng point có thể xuất hiện thành ba hàng ở cùng `_time` và cùng tag set.

### 10.1 Dùng pivot để xem một point thành một hàng

```flux
from(bucket: "line_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or
    r._field == "humidity_pct" or
    r._field == "battery_pct"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> keep(columns: [
    "_time", "site", "device_id",
    "temperature_c", "humidity_pct", "battery_pct"
  ])
  |> sort(columns: ["_time"])
```

Với payload mẫu, kết quả mong đợi có ba hàng point:

| `_time` UTC | `device_id` | `temperature_c` | `humidity_pct` | `battery_pct` |
|---|---|---:|---:|---:|
| 00:00:00 | s-01 | 28.4 | 65.2 | 94 |
| 00:00:00 | s-02 | 29.1 | 61.0 | 87 |
| 00:00:10 | s-01 | 28.5 | 65.0 | 94 |

Các tag trong group key được giữ lại khi pivot. Vì vậy, hai thiết bị cùng timestamp vẫn nằm ở các hàng/nhóm khác nhau. `pivot()` chỉ thay đổi **hình dạng kết quả truy vấn**, không sửa cách point đã được lưu.

### 10.2 Đếm số mẫu theo thiết bị

Nếu muốn kiểm tra mỗi thiết bị có bao nhiêu mẫu nhiệt độ:

```flux
from(bucket: "line_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["device_id"])
  |> count()
```

Kỳ vọng: `s-01` có 2 điểm, `s-02` có 1 điểm. Đếm trên một field cụ thể giúp tránh hiểu nhầm rằng ba field trong một point là ba lần lấy mẫu. Nếu muốn đếm **point/measurement** qua một field đại diện ổn định, hãy định nghĩa rõ field đó luôn được gửi trong mọi point.

## 11. Duplicate point, merge field và retry

Trong InfluxDB OSS 2.x, một point được xác định bởi **measurement + toàn bộ tag set + timestamp**. Field set chứa các giá trị của point đó.

### 11.1 Hai lần ghi cùng identity

Ghi lần đầu:

```text
env_sensor,device_id=s-01 temperature_c=28.4 1704067200
```

Sau đó ghi:

```text
env_sensor,device_id=s-01 humidity_pct=65.2 1704067200
```

Kết quả là cùng một point có hai field `temperature_c` và `humidity_pct` (field set được hợp nhất). Nếu lần ghi sau gửi cùng key `temperature_c` với giá trị 29.0:

```text
env_sensor,device_id=s-01 temperature_c=29.0 1704067200
```

Giá trị `temperature_c` cũ bị ghi đè bởi giá trị mới. Field khác không xuất hiện trong lần ghi mới vẫn được giữ trong point hợp nhất. Vì vậy, **replay cùng batch với dữ liệu giống hệt** thường không sinh thêm point, nhưng replay cùng identity với field value khác có thể thay đổi kết quả.

### 11.2 Cách retry an toàn hơn

- Nếu retry sau timeout, giữ nguyên timestamp, tag set và field values của batch gốc.
- Không tự tạo timestamp “now” mới cho mỗi lần retry nếu sự kiện vẫn là cùng một lần đo.
- Nếu hệ thống có thể phát hai sự kiện khác nhau cùng timestamp, cần độ phân giải timestamp đủ hoặc một thiết kế định danh phù hợp; không mặc định UUID duy nhất làm tag là giải pháp miễn phí vì có thể làm tăng cardinality.
- Nếu hai producer ghi cùng identity nhưng giá trị khác nhau, xác định quyền sở hữu dữ liệu và chính sách conflict trước khi triển khai.

### 11.3 Thứ tự dòng không phải thứ tự hiển thị

Payload có thể gửi điểm 00:00:10 trước rồi 00:00:00 sau. InfluxDB lưu theo timestamp; khi cần hiển thị theo thời gian, truy vấn nên sắp xếp `_time`. Không dùng thứ tự dòng trong request như bằng chứng thứ tự xử lý hoặc thứ tự thời gian của sự kiện.

## 12. Batching với Telegraf: một metric và một batch

Telegraf biểu diễn metric gồm **measurement, tags, fields và timestamp**. Một metric thường được serialize thành **một dòng Line Protocol**; một lần flush có thể gửi nhiều metric thành nhiều dòng trong cùng request đến output.

Ví dụ cấu hình output InfluxDB 2.x:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "lab-ops"
  bucket = "line_lab"
  token = "$INFLUX_WRITE_TOKEN"
```

`metric_batch_size` giới hạn số metric được gom trong một batch theo cấu hình agent; `flush_interval` điều khiển chu kỳ output cố gắng gửi. Một metric có thể chứa nhiều field, vì vậy **số field values không bằng số metric/point**.

Có thể kiểm tra hai chế độ riêng biệt bằng các lệnh sau:

```bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
```

Lệnh `--test` in metric để kiểm tra input/parser và không chạy output. Lệnh `--once` chạy một vòng gồm output, vì vậy có thể kiểm tra việc gửi batch tới InfluxDB.

Khi thiết kế batch:

- Đặt batch size có giới hạn, quan sát tốc độ ingest và memory buffer.
- Cân bằng throughput với độ trễ: batch lớn giảm request overhead nhưng chờ gom lâu hơn.
- Giám sát output error, retry, buffer full/drop và server response.
- Không coi `--test` là phép kiểm tra ghi: test mode chỉ in metric, còn `--once` hoặc agent chạy thật mới kiểm tra output.
- Đảm bảo Telegraf dùng write-only token đúng bucket và endpoint đúng. Nếu Telegraf chạy container cùng network, URL có thể là `http://influxdb2:8086`, không phải `localhost`.

## 13. Lỗi thường gặp khi gửi nhiều field/nhiều point

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Server báo parse error ở một dòng | Sai dấu cách giữa tag set/field set/timestamp; thiếu field; dấu phẩy/escape sai | Kiểm tra đúng ba vùng của từng dòng, thử một point tối giản |
| Nhiều point bị hiểu như một dòng | Dùng dấu phẩy thay newline để ngăn point | Mỗi point đặt trên một dòng riêng |
| Giá trị string bị parse lỗi | Thiếu dấu nháy kép hoặc escape quote sai | Dùng `field="text"` và escape dấu nháy trong chuỗi |
| Field type conflict | Cùng field key lúc float, lúc string/integer trong cùng shard | Chuẩn hóa kiểu; dùng field key mới nếu schema thay đổi có chủ đích |
| Điểm bị ghi đè | Cùng measurement/tag set/timestamp, trùng field key | Kiểm tra timestamp precision và identity point; retry đúng dữ liệu |
| Không thấy point trong query gần đây | Timestamp lịch sử, precision sai hoặc range không chứa điểm | Xem epoch/precision; query khoảng tuyệt đối phù hợp |
| Một số dòng có, số khác không | Batch có partial write hoặc một phần payload không hợp lệ | Đọc response/error, xác định dòng lỗi, query đối chiếu |
| Telegraf có metric nhưng bucket trống | `--test` không chạy output, token/URL/bucket sai | Dùng `--once` hoặc agent thật; xem output logs |
| Hai field không xuất hiện cùng hàng Flux | Flux biểu diễn field ở các hàng riêng; timestamp/tag không trùng | Dùng `pivot()` khi cần wide table; xác nhận chúng cùng timestamp |
| Query count gấp ba số mẫu dự kiến | Đếm tất cả field rows thay vì một field đại diện | Lọc một field ổn định hoặc đếm point theo logic đã định nghĩa |
| Batch timeout rồi retry làm thay đổi dữ liệu | Retry dùng timestamp mới hoặc field value khác | Giữ nguyên identity và payload; kiểm tra trước/sau retry |

## 14. Bài tập thực hành

### Bài A — Gộp nhiều field

Một sensor gửi nhiệt độ 30.2°C, độ ẩm 70.1% và pin 88% tại cùng thời điểm `2024-01-01T00:00:00Z`.

**Yêu cầu:** viết một dòng Line Protocol có measurement `env_sensor`, tag `device_id=s-10`, `site=hn`, ba field tương ứng và timestamp epoch seconds.

**Đáp án:**

```text
env_sensor,device_id=s-10,site=hn temperature_c=30.2,humidity_pct=70.1,battery_pct=88i 1704067200
```

### Bài B — Ghi nhiều point một request

Hai sensor s-10 và s-11 đo ở cùng thời điểm, sau đó s-10 đo lần tiếp theo sau 10 giây. Hãy viết payload ba dòng. **Tiêu chí:** ba dòng, cùng measurement, tags đúng, timestamp của lần đo sau khác lần đầu.

### Bài C — Chọn cùng point hay point riêng

Một gateway nhận nhiệt độ lúc `10:00:00`, độ ẩm lúc `10:00:05`. Có nên ghi chúng thành hai field trong một point timestamp `10:00:00` không? **Đáp án:** không, vì chúng không cùng thời điểm quan sát; ghi hai point hoặc mô hình hóa thời gian từng đại lượng rõ ràng.

### Bài D — Tìm lỗi precision

Client gửi epoch `1704067200` qua `/api/v2/write` nhưng không có query parameter `precision`. Tại sao point không nằm ở ngày 2024? **Đáp án:** API mặc định hiểu timestamp là nanoseconds, trong khi giá trị gửi là seconds; thêm `precision=s`.

### Bài E — Phân tích duplicate point

Hai dòng có cùng measurement, tag set, timestamp; dòng thứ nhất có `temperature_c=28.4`, dòng thứ hai có `humidity_pct=65.2`. Kết quả thế nào? Nếu dòng thứ hai cũng có `temperature_c=29.0` thì sao? **Đáp án:** field set được hợp nhất; field key trùng bị giá trị ghi sau ghi đè.

### Bài F — Retry sau timeout

Một payload 100 dòng timeout ở client. Có thể gửi lại nguyên batch không? **Đáp án định hướng:** chỉ khi giữ nguyên timestamp/identity/values và hiểu duplicate semantics; cần query đối chiếu vì server có thể đã ghi một phần trước timeout. Trong hệ thống cần đảm bảo delivery, thiết kế idempotency và quan sát lỗi/ACK thay vì suy diễn từ timeout.

## 15. Ghi nhớ

- **Nhiều field trong một point:** dùng dấu phẩy trong field set; các field chia sẻ measurement, tag set và timestamp.
- **Nhiều point trong một payload:** mỗi point nằm trên một dòng; newline phân tách các point, có thể khác measurement/tags/timestamp.
- **Nhiều field không đồng nghĩa nhiều point**, và số field rows Flux không đồng nghĩa số lần lấy mẫu.
- Timestamp precision áp dụng cho cả payload/request; epoch seconds cần `precision=s` trên API/CLI 2.x.
- Duplicate point hợp nhất field set; field key trùng bị ghi sau ghi đè. Retry cần giữ identity và dữ liệu.
- Batching giúp giảm overhead nhưng cần giới hạn kích thước, quan sát partial write, retry và buffer.
- Telegraf metric thường thành một dòng Line Protocol; một lần flush có thể chứa nhiều dòng.

Khi đọc một payload, hãy tự hỏi **“có bao nhiêu dòng?”** để xác định số point, rồi hỏi **“mỗi dòng có bao nhiêu field key?”** để xác định số giá trị. Đó là hai cấp độ khác nhau của cùng một cấu trúc ghi dữ liệu.

### Tài liệu chính thức

- [InfluxDB OSS 2.x — Line Protocol syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — Write data / HTTP API v2](https://docs.influxdata.com/influxdb/v2/get-started/write/).
- [InfluxDB OSS 2.x — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — Best practices for writing data and batching](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/).
- [InfluxDB OSS 2.x — CLI influx write](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/write/).
- [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [Telegraf — InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
- [Telegraf — Agent configuration, batch and buffer](https://docs.influxdata.com/telegraf/v1/configuration/).
