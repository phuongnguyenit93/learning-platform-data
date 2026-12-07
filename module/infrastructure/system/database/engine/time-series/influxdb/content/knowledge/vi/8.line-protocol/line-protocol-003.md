# Escape tên measurement, tag và field key

> **Chương:** Line Protocol  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Escape tên measurement/table, tag key, tag value và field key trong line protocol của InfluxDB. Ví dụ tham chiếu InfluxDB OSS 2.x và InfluxDB 3 Core; phần truy vấn minh họa được gắn đúng ngôn ngữ của từng phiên bản.

## 1. Vì sao cần escape tên?

Một pipeline giám sát, cảm biến IoT hoặc phân tích sự kiện có thể nhận tên thuộc tính như `room temperature`, `zone,code`, `device=id` hay `temp avg=C`. Nhưng InfluxDB line protocol dùng **dấu phẩy `,`**, **dấu bằng `=`** và **khoảng trắng** để phân tách các phần của một điểm. Nếu đặt nguyên văn tên chứa ký tự phân tách vào payload, một dòng có thể bị **từ chối** hoặc bị **hiểu thành cấu trúc khác ý định**.

**Escape** trong line protocol là đặt dấu gạch chéo ngược `\` trước một ký tự phân tách để parser hiểu ký tự đó là **dữ liệu của tên**, không phải ranh giới cú pháp. Ví dụ `temp\ avg` là cách truyền field key logic `temp avg`. Còn `temp avg=38.4` chứa khoảng trắng không escape và không mang cùng ý nghĩa.

Sau bài, người học có thể: (1) chọn đúng ký tự cần escape theo **vị trí**, (2) đọc ngược token line protocol thành tên gốc, (3) phân biệt tên/key với **string field value**, (4) truy vấn tên đã lưu mà không mang dấu `\` của payload sang SQL/Flux, và (5) debug lỗi từ HTTP body thực tế.

## 2. Parser nhìn vào những ranh giới nào?

Một dòng line protocol có dạng:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Trong InfluxDB 1.x/2.x, thành phần đầu gọi là **measurement**; ở InfluxDB 3 gọi là **table**. Cả hai dùng cú pháp line protocol gần như nhau cho tên/tag/field, nhưng **không dùng chung** toàn bộ API, tổ chức database/bucket hoặc ngôn ngữ truy vấn.

Ví dụ không có ký tự đặc biệt:

```text
sensor_metrics,site=hn01,device_id=p07 temperature_c=38.4,packet_count=2i 1735689600000000000
```

Parser sẽ đọc:

- `sensor_metrics` là measurement/table. **Dấu phẩy** không escape ngay sau tên mở đầu tập tag.
- `site=hn01` và `device_id=p07` là các tag. **Dấu bằng** không escape gắn key với value; **dấu phẩy** không escape phân tách hai cặp tag.
- **Khoảng trắng không escape đầu tiên** ngăn measurement/tag set với field set.
- `temperature_c=38.4` và `packet_count=2i` là các field; dấu bằng và dấu phẩy trong phần này vẫn mang vai trò phân tách.
- **Khoảng trắng kế tiếp bên ngoài string field value** ngăn field set với timestamp. Timestamp số không phải tên và không áp dụng cách escape tên.

Điểm tối thiểu phải có measurement/table và **ít nhất một field**; tag set và timestamp có thể vắng mặt. Nếu không gửi timestamp, server gắn thời gian ghi/nhận. Với ứng dụng IoT thật, cần truyền thời gian đo từ nguồn khi phù hợp; đó là vấn đề khác với escape key.

## 3. Bảng quy tắc bắt buộc theo từng vị trí

| Vị trí | Dấu phẩy `,` | Khoảng trắng | Dấu bằng `=` | Token truyền đi | Giá trị logic khi đọc |
| --- | --- | --- | --- | --- | --- |
| **Measurement/table name** | `\,` | `\ ` | Không bắt buộc theo cú pháp measurement | `air\ quality\,raw` | `air quality,raw` |
| **Tag key** | `\,` | `\ ` | `\=` | `device\=id` | `device=id` |
| **Tag value** | `\,` | `\ ` | `\=` | `A\,B\=1` | `A,B=1` |
| **Field key** | `\,` | `\ ` | `\=` | `temp\,avg\=C` | `temp,avg=C` |
| **String field value** | Không cần escape `,` | Không cần escape space | Không cần escape `=` | `message="a, b = c"` | Chuỗi `a, b = c` |

**Ghi nhớ:** measurement cần escape **dấu phẩy và khoảng trắng**; tag key, tag value và field key cần escape **dấu phẩy, dấu bằng và khoảng trắng**. Một tên chứa dấu `\` thực có quy tắc backslash riêng. **String field value** cần dấu nháy kép và escape dấu nháy kép/backslash **bên trong chuỗi**, không dùng cơ chế của tên.

### 3.1. Escape measurement/table name

Muốn tạo measurement có tên logic `air quality,raw`:

```text
air\ quality\,raw temperature_c=38.4
```

`\ ` giữ dấu cách bên trong tên; `\,` giữ dấu phẩy bên trong tên. Nếu viết `air quality,raw temperature_c=38.4`, parser sẽ ngắt measurement tại khoảng trắng đầu và hiểu phần còn lại sai. Dấu `=` trong tên measurement **không đóng vai trò nối tag hoặc field** ở vị trí này; dù vậy, không nên cố tình đưa `=` và dấu câu vào tên nếu chưa có yêu cầu tương thích cụ thể.

**Không thay backslash bằng dấu nháy kép:**

```text
# Sai ý định nếu muốn tên logic "air quality":
"air quality" temperature_c=38.4

# Đúng cú pháp escape:
air\ quality temperature_c=38.4
```

Line protocol không có cơ chế `"measurement name"` như SQL. Dấu nháy có thể trở thành **một phần tên**, còn khoảng trắng không escape vẫn mang vai trò phân tách.

### 3.2. Escape tag key

Một nguồn gửi nhãn theo tên `device id`, `zone,code` và `sensor=class`:

```text
sensor_metrics,device\ id=p07,zone\,code=A1,sensor\=class=industrial value=1i
```

Ba tag key được đọc là **`device id`**, **`zone,code`**, **`sensor=class`**. Trong `sensor\=class=industrial`, dấu `\=` thuộc **tên tag key**; chỉ dấu `=` cuối cùng nối key với value. Không dùng `"device id"=p07` để escape dấu cách: trong line protocol, dấu nháy quanh tag key không có chức năng bảo vệ khoảng trắng.

### 3.3. Escape field key

Giả sử hệ thống nhận field key `temp avg=C` và `sensor,voltage`:

```text
sensor_metrics,site=hn01 temp\ avg\=C=38.4,sensor\,voltage=3.3
```

Parser đọc **key thứ nhất** là `temp avg=C`, **float value** là `38.4`; key thứ hai là `sensor,voltage` với value `3.3`. Trong `temp\ avg\=C=38.4`, chỉ dấu `=` **không escape** ngay trước 38.4 là dấu nối key/value. Dùng `"temp avg=C"=38.4` không phải cách escape tên field trong line protocol.

### 3.4. Tag value cũng phải escape

Dù đề bài tập trung **tên measurement, tag và field key**, tag value là chỗ dễ mắc cùng lỗi:

```text
sensor_metrics,site=Ha\ Noi,zone=A\,B\=1 temperature_c=38.4
```

Tag `site` có value logic `Ha Noi`; tag `zone` có value logic `A,B=1`. Tag value là **chuỗi không bọc dấu nháy**. Viết `site="Ha Noi"` không escape được khoảng trắng và dấu `"` có thể bị lưu làm một phần value.

**Đối chiếu với string field value**:

```text
sensor_metrics,device_id=p07 message="status: needs \"inspection\"",online=true
```

Ở đây, dấu `"` là cú pháp của **giá trị chuỗi**, `\"` là dấu nháy kép nằm trong nội dung chuỗi; tên field là `message` nên không cần escape. Không sử dụng cú pháp quote của field value để bảo vệ tên tag/field.

## 4. Giải mã một dòng kết hợp nhiều tên đặc biệt

Dòng sau cố tình **không có timestamp** để tập trung vào cách escape:

```text
air\ quality\,raw,site\ name=Ha\ Noi,device\=id=pump\=07 temp\,avg\=C=38.4,packet\ count=2i
```

| Vị trí | Ký tự trong payload | Giá trị logic |
| --- | --- | --- |
| Measurement/table | `air\ quality\,raw` | `air quality,raw` |
| Tag key 1 | `site\ name` | `site name` |
| Tag value 1 | `Ha\ Noi` | `Ha Noi` |
| Tag key 2 | `device\=id` | `device=id` |
| Tag value 2 | `pump\=07` | `pump=07` |
| Field key 1 | `temp\,avg\=C` | `temp,avg=C` |
| Field value 1 | `38.4` | Float 38.4 |
| Field key 2 | `packet\ count` | `packet count` |
| Field value 2 | `2i` | Signed integer 2 |

Đọc từ trái sang phải và chỉ coi các dấu **không escape** ở đúng ngữ cảnh là dấu phân tách. Cụm `device\=id=pump\=07` có hai dấu `\=` thuộc key/value và một dấu `=` nối chúng; tương tự `temp\,avg\=C=38.4` có các ký tự đặc biệt thuộc tên nhưng chỉ một dấu `=` nối tới field value.

## 5. Dấu backslash, dấu nháy và các lớp escape khác nhau

### 5.1. Khi dấu gạch chéo ngược là dữ liệu thật

Hãy tưởng tượng một gateway nhận tên tag key là `rack\zone` — trong tên gốc có **một ký tự backslash thực**. Dòng line protocol có thể mã hóa:

```text
sensor_metrics,rack\\zone=A1 value=1i
```

Theo phần **Escaping backslashes** trong tài liệu InfluxData, hai ký tự backslash liên tiếp `\\` trong payload biểu diễn **một backslash** logic. Quy tắc này có những trường hợp dài hơn: `\\\` có thể được diễn giải thành hai backslash, `\\\\` cũng có thể thành hai backslash. Nếu cần bảo toàn tên chứa dấu `\`, phải làm theo quy tắc parser và **xác minh key đọc lại**. Không giả định chỉ cần xóa mọi `\` trong payload.

**Lưu ý một lỗi phổ biến:** nếu dữ liệu đã là chuỗi line protocol sau escape, gọi hàm escape **lần nữa** sẽ làm thay đổi ý nghĩa. Ví dụ backslash dùng để bảo vệ một dấu phẩy có thể biến thành backslash thật, còn dấu phẩy trở thành dấu phân tách. Luôn chạy escaping đúng **một lần trên tên chưa escape**; client library đã hỗ trợ tạo point thường làm việc đó giúp bạn.

### 5.2. Dấu nháy kép trong tên không phải dấu bảo vệ

Xét:

```text
sensor,"device_id"=p07 value=1i
sensor,device_id="p07" value=1i
```

Theo tham chiếu line protocol, các dấu nháy `"` ở **tag key** hoặc **tag value** có thể bị hiểu là **ký tự thực thuộc key/value**, chứ không biến hai dòng trên thành tương đương với:

```text
sensor,device_id=p07 value=1i
```

Tương tự, đặt `"temp"` ở vị trí field key có thể tạo một key **chứa cả dấu nháy**. Muốn dùng field key `temp avg`, phải viết `temp\ avg`, không phải `"temp avg"`. **Dấu nháy kép chỉ có vai trò bao chuỗi** ở vị trí **string field value**, hoặc bao **identifier** trong **SQL/InfluxQL**, vốn là cú pháp khác.

### 5.3. Khoảng trắng, xuống dòng, comment và Unicode

- Khoảng trắng `U+0020` bên trong **tên/tag value** được bảo vệ bằng `\ `; khoảng trắng **thực sự để phân tách tag set, field set và timestamp** phải giữ nguyên. Không escape nhầm dấu phân tách chính.
- Một **newline vật lý** phân cách các **điểm**. Không chèn newline thực vào tag/field value để tạo tên nhiều dòng. Chuỗi ký tự `\n` trong một ngôn ngữ lập trình **không đồng nghĩa** với hỗ trợ newline trong line protocol.
- Theo tham chiếu, một dòng **bắt đầu bằng `#`** được xem là **comment**. Đừng để trình sinh payload vô tình biến một tên nguồn thành dòng comment.
- Dữ liệu line protocol là UTF-8, nhưng **naming restrictions** có thể thay đổi theo edition/phiên bản. Cú pháp escape được định nghĩa cho dấu phân tách không tự chứng minh mọi tên Unicode/dấu câu đều được tạo thành table/cột ở server đang chạy.
- Tên và tag value có **phân biệt hoa/thường**. `temperature_c` và `Temperature_C` có thể trở thành hai tên khác nhau; escape không làm chúng đồng nhất.

### 5.4. Cú pháp line protocol khác cú pháp string của PowerShell, JSON và ngôn ngữ lập trình

Hãy phân biệt **tên logic**, **chuỗi line protocol** và **chuỗi chứa payload**:

```mermaid
flowchart LR
  A["Field key logic: temp avg=C"] --> B["Escape line protocol"]
  B --> C["Payload: temp\\ avg\\=C"]
  C --> D["Chuỗi PowerShell / JSON / client"]
  D --> E["HTTP body gửi tới InfluxDB"]
  E --> F["Field key đọc lại: temp avg=C"]
```

Trong **PowerShell single-quoted string/here-string**, dấu backslash thường được giữ nguyên. Trong **JSON string**, backslash lại là ký tự escape của JSON; có thể cần thêm một lượt escape để **sau khi JSON được giải mã** còn đúng payload `temp\ avg\=C`. Trong **JavaScript string literal**, `\\` biểu diễn một backslash, nhưng bản thân **HTTP body cuối cùng** mới là dữ liệu parser InfluxDB nhìn thấy.

Đừng dùng `JSON.stringify()` và đưa trực tiếp nội dung kết quả làm HTTP **text/plain line protocol** nếu API không yêu cầu JSON: bạn có thể vô tình gửi cả dấu nháy JSON hoặc hai lớp backslash. Ngược lại, nếu client library có API tạo **Point** bằng measurement/tags/fields, hãy truyền **tên logic** để library tự escape; đừng truyền sẵn `temp\ avg` vào một hàm vốn đã escape.

## 6. Những cặp sai/đúng và hậu quả

| Mục tiêu | Dễ viết sai | Cần viết | Vấn đề |
| --- | --- | --- | --- |
| Measurement `room sensor` | `room sensor temp=21.1` | `room\ sensor temp=21.1` | Space tách measurement sớm |
| Measurement `air,raw` | `air,raw temp=21.1` | `air\,raw temp=21.1` | Dấu phẩy có thể bị hiểu là mở tag set |
| Tag key `device id` | `sensor,device id=p07 temp=21.1` | `sensor,device\ id=p07 temp=21.1` | Space tách tag set sớm |
| Tag key `device=id` | `sensor,device=id=p07 temp=21.1` | `sensor,device\=id=p07 temp=21.1` | Dấu bằng trong key không được bảo vệ |
| Tag value `A,B` | `sensor,site=A,B temp=21.1` | `sensor,site=A\,B temp=21.1` | Dấu phẩy trong value có thể bắt đầu tag khác |
| Tag value `Ha Noi` | `sensor,site="Ha Noi" temp=21.1` | `sensor,site=Ha\ Noi temp=21.1` | Dấu nháy không escape space |
| Field key `temp,avg` | `sensor temp,avg=21.1` | `sensor temp\,avg=21.1` | Dấu phẩy trong key bị hiểu là field separator |
| Field key `temp avg` | `sensor temp avg=21.1` | `sensor temp\ avg=21.1` | Space có thể trở thành dấu trước timestamp |
| Field key `temp=C` | `sensor temp=C=21.1` | `sensor temp\=C=21.1` | Dấu bằng thuộc tên bị hiểu như dấu nối value |

**Đừng mặc định mọi dòng sai đều báo cùng một parse error.** Một số bị từ chối ngay; một số có thể vô tình tạo measurement/tag/field khác nếu các ký tự còn lại tình cờ hợp lệ. Sau khi sửa, nên **đọc schema hoặc kết quả truy vấn**, kiểm tra tên thực đã lưu thay vì chỉ thấy HTTP 2xx.

Ví dụ không nên thực hiện để “sửa”:

```text
# Sai: tưởng rằng double quote tự escape tên field:
sensor "temp avg"=21.1

# Sai: gắn ký tự backslash vào tên logic trước khi gọi client đã escape:
sensor temp\\ avg=21.1

# Đúng cho field key "temp avg" khi tự xây raw line protocol:
sensor temp\ avg=21.1
```

Trường hợp thứ hai minh họa **double escaping**: hai backslash liên tiếp có thể biểu diễn một backslash thực thay vì bảo vệ dấu space, khiến parser tách tên sai. Trên hệ thống thật, cách khắc phục là kiểm tra **payload HTTP cuối cùng**, không đoán từ string trong source code.

## 7. Query tên đã lưu: không mang `\` của line protocol vào SQL/Flux

Khi InfluxDB đã parse `air\ quality\,raw` và `temp\,avg\=C` thành tên logic `air quality,raw` và `temp,avg=C`, ở truy vấn bạn phải dùng **tên sau giải mã**. Dấu backslash từng dùng trong HTTP body đã hoàn thành nhiệm vụ và **không phải một phần tên**.

### 7.1. InfluxDB 3 Core: SQL dùng dấu nháy kép cho identifier

Giả sử edition/phiên bản đang chạy chấp nhận table và cột có tên đặc biệt ở mục 4:

```sql
SELECT
  time,
  "site name",
  "device=id",
  "temp,avg=C",
  "packet count"
FROM "air quality,raw"
WHERE "device=id" = 'pump=07'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
```

Ở SQL, `"temp,avg=C"`, `"device=id"`, `"air quality,raw"` là **identifier**; `'pump=07'` là **string literal**. Không dùng `FROM air\ quality\,raw` theo kiểu line protocol. Nếu tên đã được chuẩn hóa thành `sensor_metrics` và `temperature_c`, có thể truy vấn trực tiếp bằng identifier đơn giản, tránh dấu nháy.

### 7.2. InfluxDB OSS 2.x: Flux so khớp string với tên đã giải mã

Ví dụ bucket `lp_escape_demo` có điểm theo tên đặc biệt trong mục 4:

```flux
from(bucket: "lp_escape_demo")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "air quality,raw")
  |> filter(fn: (r) => r._field == "temp,avg=C")
  |> filter(fn: (r) => r["device=id"] == "pump=07")
  |> keep(columns: ["_time", "_value", "device=id"])
```

Flux so sánh `_measurement` và `_field` với **chuỗi tên logic**; với tag key có ký tự đặc biệt, có thể truy cập kiểu ngoặc vuông như `r["device=id"]`. Không dán đoạn Flux này vào InfluxDB 3 Core: **Core hỗ trợ SQL và InfluxQL, không hỗ trợ Flux**.

### 7.3. Escape có hợp lệ không đồng nghĩa tên nên dùng trong production

Tham chiếu InfluxDB 3 Core có ví dụ line protocol với khoảng trắng trong tên. Hướng dẫn **naming restrictions/conventions** đồng thời khuyến nghị tên table/tag/field **ngắn, ổn định**, hạn chế dấu câu/keyword/tên bắt đầu `_` hoặc `iox_`; một số quy tắc được áp dụng ở tầng schema và khác nhau theo edition/phiên bản. Vì vậy:

- Dùng `temp_avg_c` thay vì `temp avg=C` nếu bạn **chủ động thiết kế** schema mới.
- Nếu **nguồn bên ngoài đã cố định tên** có space/comma/equals, escape đúng rồi thử trên **đúng phiên bản** trước khi đưa vào production.
- Không sửa tên measurement/tag/field tùy tiện khi đang vận hành; đổi tên có thể tạo **table/cột/series mới**, làm dashboard trống hoặc sai số liệu.
- **SQL identifier quoting** chỉ giúp truy vấn một tên đã tồn tại; không thể chữa tên không được server chấp nhận lúc ghi.

## 8. Bài lab InfluxDB 3 Core: ghi và đọc key có dấu phân tách

Lab này kiểm tra **escape** trên **InfluxDB 3 Core**, không chạy Flux. Giả định Core server ở `http://127.0.0.1:8181`, CLI `influxdb3` đã cài, token có quyền tạo database/ghi/truy vấn và bạn đang dùng **PowerShell**. Chỉ dùng database thử nghiệm `lp_escape_lab`; không thử trực tiếp với table production. Dùng **tên table đơn giản** `sensor_metrics` để cô lập bài toán **escape tag/field key**.

### Bước 1 — Chuẩn bị token và database

```powershell
$env:INFLUXDB3_AUTH_TOKEN = '<TOKEN_LAB>'

# Chỉ chạy một lần, nếu database chưa tồn tại.
influxdb3 create database lp_escape_lab
```

Nếu Core chạy ở host khác, thêm `--host` trỏ đến **API server** hoặc cấu hình biến `INFLUXDB3_HOST_URL`; tránh nhầm địa chỉ giao diện Explorer với API Core. Không lưu token thật vào tài liệu hay source code.

### Bước 2 — Truyền line protocol qua PowerShell here-string

```powershell
@'
sensor_metrics,site=Ha\ Noi,device\ id=pump\=07 temp\,avg=38.4,packet\ count=2i
sensor_metrics,site=Ha\ Noi,device\ id=pump\=08 temp\,avg=39.1,packet\ count=3i
'@ | influxdb3 write --database lp_escape_lab
```

Với **single-quoted here-string** trong PowerShell, dấu backslash của payload không bị xử lý như escape của string PowerShell. Hai điểm đều có **tag key** `device id`, **tag value** lần lượt `pump=07`/`pump=08`, hai **field key** `temp,avg` và `packet count`. Trong `device\ id=pump\=07`, dấu `=` sau key nối key/value, còn `\=` thuộc **giá trị tag**; khoảng trắng không escape sau value mới ngăn tag set với field set.

Vì hai dòng **không gửi timestamp**, Core dùng thời gian ghi để bạn có thể truy vấn 1 giờ gần nhất ngay sau thao tác. Nếu thêm timestamp theo **giây**, dùng `influxdb3 write --precision s`; đừng nhầm độ chính xác timestamp với ký tự escape của key.

### Bước 3 — Dùng SQL quote identifier để xác minh đúng key

```powershell
$query = @'
SELECT time, site, "device id", "temp,avg", "packet count"
FROM sensor_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
'@

influxdb3 query --database lp_escape_lab $query
```

Kết quả mong đợi có hai hàng với `device id` tương ứng `pump=07` và `pump=08`, field float `temp,avg` lần lượt `38.4`, `39.1` và integer `packet count` lần lượt `2`, `3`. Những **tên column đọc lại không chứa dấu `\`**; dấu `\` trước space/comma/equals trong payload chỉ là cú pháp ghi. Đã đọc được cột không có nghĩa tên là kiểu dữ liệu phù hợp với tất cả dashboard; bài này chỉ xác minh **escaping**.

Nếu server từ chối tên đặc biệt vì **naming restriction của bản Core cụ thể**, không cố “sửa” bằng dấu nháy SQL hoặc thêm backslash ngẫu nhiên. Kiểm tra thông báo ingest và tài liệu bản đang chạy; dùng table/cột an toàn như `device_id`, `temp_avg` rồi giữ nhãn gốc ở metadata hoặc mapping tại gateway khi cần.

### Bước 4 — Thử measurement có dấu cách/dấu phẩy (tùy bản)

Tài liệu line protocol minh họa tên measurement có thể escape:

```text
room\ sensor\,raw,site=hn01 temperature_c=38.4
```

Nếu server chấp nhận tên logic `room sensor,raw`, SQL cần `FROM "room sensor,raw"`. Nếu edition/phiên bản từ chối, chọn tên `room_sensor_raw` tuân quy tắc tên; đừng hiểu nhầm **escape thành công ở tầng văn bản** với **tên schema được phép**.

## 9. Tạo hàm escape theo vị trí trong ứng dụng

Khi phải tự xây **raw line protocol**, cách bền vững là viết hàm xử lý **tên logic gốc** rồi mới ghép measurement, tags và fields. Ví dụ JavaScript:

```javascript
function escapeLpPart(input, kind) {
  const kinds = ["measurement", "tag-key", "tag-value", "field-key"];
  if (!kinds.includes(kind)) {
    throw new Error("Loại thành phần không hợp lệ");
  }
  if (typeof input !== "string" || input.length === 0) {
    throw new Error("Tên hoặc tag value không được rỗng");
  }

  // Cả 4 loại đều có thể chứa dấu backslash thực.
  // Measurement: escape dấu \, dấu phẩy, khoảng trắng.
  // Key/tag value: thêm dấu bằng.
  const special = kind === "measurement" ? /[\\ ,]/g : /[\\ ,=]/g;
  return input.replace(special, ch => "\\" + ch);
}

console.log(escapeLpPart("air quality,raw", "measurement"));
// air\ quality\,raw
console.log(escapeLpPart("device=id", "tag-key"));
// device\=id
console.log(escapeLpPart("temp avg=C", "field-key"));
// temp\ avg\=C
console.log(escapeLpPart("Ha Noi", "tag-value"));
// Ha\ Noi
```

Hàm chỉ giải quyết **các ký tự phân tách trong một thành phần**, chưa tạo một điểm hoàn chỉnh. Nó **không** mã hóa string field value, không kiểm tra dấu xuống dòng, kiểu dữ liệu field, timestamp, tên schema được server cho phép, hay thiếu tag/field. Cũng **không được gọi lại hàm trên chuỗi đã escape**, vì double escaping thay đổi ý nghĩa backslash.

Nếu field value là **chuỗi**, một serializer riêng phải bao giá trị trong dấu `"` và escape dấu `"`, `\` bên trong; nếu field value là số nguyên, dùng hậu tố `i` hoặc `u` khi phù hợp; nếu là boolean, dùng `true`/`false`. Đây là vấn đề **serialize field value**, không phải escape field **key**. Trong môi trường thực, ưu tiên client library cho phép truyền đối tượng Point/measurement/tags/fields để thư viện giải quyết đúng các trường hợp này.

### Cặp input/output dùng để tự kiểm tra

| Loại | Tên/giá trị logic | Chuỗi line protocol mong đợi |
| --- | --- | --- |
| Measurement | `cpu_load` | `cpu_load` |
| Measurement | `cpu,load total` | `cpu\,load\ total` |
| Tag key | `rack zone` | `rack\ zone` |
| Tag key | `sensor=id` | `sensor\=id` |
| Tag value | `A,B=C` | `A\,B\=C` |
| Field key | `temp,avg=C` | `temp\,avg\=C` |
| Field key | `packet count` | `packet\ count` |
| Tag key chứa một backslash | `rack\zone` | `rack\\zone` |

Khi đối chiếu chương trình, kiểm tra **HTTP body thực** chứ không chỉ log một chuỗi JavaScript/JSON vốn có thể đã biểu diễn backslash dưới dạng hai ký tự. Đảm bảo không có dấu `\` thừa giữa tag set và field set.

## 10. Debug lỗi escaping theo triệu chứng

| Triệu chứng | Điều cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Lỗi `parse error` sau khi thêm nhãn có dấu cách | Tag key/value hoặc field key còn space không escape | Ghi lại payload, thêm `\ ` **đúng vị trí**, thử lại một dòng trong lab |
| Bỗng có table/tag/field lạ | Tên chứa comma/equals chưa escape hoặc upstream đổi tên động | Đọc schema/tên thực sau ingest, chuẩn hóa tên nguồn |
| SQL báo không tìm thấy table/column | Dùng `\` kiểu line protocol trong câu SQL, hoặc thiếu `"..."` cho identifier đặc biệt | Dùng `FROM "air quality,raw"`, `SELECT "temp,avg"` khi tên đó thật sự tồn tại |
| `WHERE device_id = ...` không thấy dữ liệu | Ingest dùng key `"device_id"` hoặc `device id` khác `device_id` | Kiểm tra **tên tag key thực**; quote đúng trong SQL |
| Tag value phân nhóm sai | Tag value có dấu nháy hoặc dấu comma chưa escape | Đọc tag value thực; bỏ nháy kép bọc tag value, escape `\,`/`\ ` |
| Một backslash bị mất hoặc tăng gấp đôi | Double escaping qua client/JSON/shell | So sánh tên nguồn, string trước gửi và byte HTTP body |
| Type conflict dù tên key đúng | `"38.4"` là string, `38.4` là float; schema đã cố định kiểu | Sửa serialization field value, không thay key |
| Tên bị từ chối dù escape đúng | Vướng quy tắc tên của server/edition | Chọn identifier an toàn hoặc migration tên có kế hoạch |
| Đếm sự kiện khác số bản tin | Tag set + timestamp trùng, hoặc nguồn retry | Kiểm tra danh tính điểm/precision; đổi field key không tạo khóa mới |

Quy trình kiểm tra có thể lặp lại:

1. Ghi rõ **tên logic** và **vị trí** của nó (measurement, tag key, tag value hay field key).
2. Chạy đúng quy tắc ở mục 3 **một lần** trên tên gốc.
3. Xem **payload cuối** sau mọi lớp PowerShell/JSON/client trước khi gửi.
4. Gửi **một dòng** vào database/bucket lab, đọc phản hồi lỗi/ghi thành công.
5. Truy vấn đúng phiên bản để thấy **tên sau giải mã**; chỉ sau đó mới đưa pipeline vào môi trường thật.

## 11. Bài tập và đáp án

### Bài tập 1 — Chuyển thành một dòng line protocol

Gateway có measurement `pump measurements`, tag key `device,id` với value `p 07`, tag key `line=area` với value `floor,A` và field key `temp avg=C` nhận float `38.6`. Không dùng timestamp. Hãy tự escape.

**Đáp án:**

```text
pump\ measurements,device\,id=p\ 07,line\=area=floor\,A temp\ avg\=C=38.6
```

Trong `line\=area=floor\,A`, chỉ dấu `=` không escape giữa `area` và `floor` nối tag key/value; `\=` là một phần key logic `line=area`. Dấu `\,` trong value giữ `floor,A` thành một giá trị.

### Bài tập 2 — Sửa bốn lỗi escape

Chuỗi sau muốn lưu measurement `pump metrics`, tag key `device id`, tag value `p 07`, field keys `temp avg` và `alert`:

```text
"pump metrics",device id="p 07" temp avg=38.6,alert=true
```

**Đáp án:**

```text
pump\ metrics,device\ id=p\ 07 temp\ avg=38.6,alert=true
```

Các lỗi ban đầu: dùng dấu nháy kép bao measurement thay vì escape space; không escape space trong tag key; bọc tag value trong dấu nháy và không escape space; không escape space trong field key. `alert=true` vốn là boolean hợp lệ, không cần quote.

### Bài tập 3 — Escape khi ghi và quote khi truy vấn

Line protocol có field key `temp\,avg`. Sau khi ghi, tên field thực là gì? Trong **SQL của InfluxDB 3 Core**, chọn bằng biểu thức nào? Trong **Flux 2.x**, lọc bằng gì?

**Đáp án:** field key logic là `temp,avg`; SQL sử dụng `SELECT "temp,avg" FROM sensor_metrics`; Flux sử dụng điều kiện `r._field == "temp,avg"`. **Không** chép `temp\,avg` sang SQL hay Flux.

## 12. Tài liệu chính thức theo phiên bản

1. [InfluxDB 3 Core – Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): bảng ký tự cần escape, quotes, chuỗi backslash, phân tách điểm.
2. [InfluxDB OSS 2.x – Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): measurement, tag/field key, field value và khác biệt của bản OSS 2.x.
3. [InfluxDB OSS 1.x – Line protocol](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_tutorial/): ví dụ escape comma/space/equals ở các đối tượng 1.x.
4. [InfluxDB 3 Core – Naming restrictions and conventions](https://docs.influxdata.com/influxdb3/core/reference/naming-restrictions/): giới hạn tên và identifier phải quote trong truy vấn.
5. [InfluxDB 3 Core – SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): `"identifier"`, `'string'` và cách truy vấn cột có tên đặc biệt.
6. [InfluxDB 3 Core – influxdb3 write CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): gửi line protocol qua stdin, token và `--precision`.
7. [InfluxDB 3 Core – Schema design best practices](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): đặt tên ổn định và tránh nhúng dữ liệu thành tên measurement/key.

**Điểm cần nhớ:** **Escape theo vị trí** là quy tắc quyết định. Measurement dùng `\,` và `\ `; tag key, tag value và field key còn dùng `\=`. Dấu nháy kép không thay thế escape tên trong line protocol; dấu `\` đã dùng lúc ghi **không** nằm trong tên sau giải mã. Luôn kiểm tra payload thực và tên đọc lại bằng truy vấn đúng phiên bản.
