# Dấu nháy, ký tự Unicode và dữ liệu văn bản đặc biệt

## Mục tiêu: ghi văn bản đúng nghĩa, không làm sai điểm đo

InfluxDB dùng **Line Protocol** để ghi các điểm dữ liệu chuỗi thời gian. Với dữ liệu số như CPU và nhiệt độ, cú pháp thường ngắn. Nhưng khi cần lưu tên địa điểm có dấu tiếng Việt, nhãn thiết bị chứa khoảng trắng, log có dấu nháy kép hoặc một đoạn JSON dạng văn bản, những dấu `"`, `'`, `\`, `,`, `=` và ký tự xuống dòng có thể thay đổi hoàn toàn cách InfluxDB phân tích một điểm.

Ví dụ, hai dòng sau **không cùng tag value** dù trông rất giống nhau:

```text
device_event,site=Hà\ Nội message="Đã kiểm tra"
device_event,site="Hà\ Nội" message="Đã kiểm tra"
```

Ở dòng đầu, `site` có giá trị **`Hà Nội`**. Ở dòng sau, dấu nháy kép thuộc **chính giá trị tag**; nó không có tác dụng bao chuỗi như trong JSON. Nếu cả hai được hệ thống chấp nhận, truy vấn lọc `site = 'Hà Nội'` không trả những point có tag value chứa thêm hai dấu `"`. Đây là lỗi dữ liệu âm thầm, có thể tách nhầm series và làm dashboard/cảnh báo thiếu dữ liệu.

Bài này thuộc chương **Line Protocol** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, tập trung vào **quoting, escaping, Unicode và văn bản đặc biệt** khi ghi metrics, cảm biến và sự kiện bằng InfluxDB/Telegraf/SDK. Các khái niệm chung về tags/fields/timestamp chỉ được nhắc ở mức đủ để phân tích cú pháp. Phần ví dụ dùng **tên measurement/table và field keys ASCII** để có khả năng áp dụng trên InfluxDB 1/2 và InfluxDB 3 Core/Enterprise; Unicode đặt chủ yếu trong **tag values và string field values**.

**Sau khi học**, bạn cần đọc được dòng Line Protocol có dấu nháy và dấu gạch chéo ngược, chọn cách escape phù hợp từng vị trí, bảo toàn UTF-8, phân biệt chuỗi dữ liệu với cú pháp SQL/JSON/shell và chẩn đoán các lỗi parse khó nhận ra.

## 1. Cú pháp phân tách: khoảng trắng ở đâu là cú pháp?

Khung một point:

```text
<measurement_or_table>[,<tag_key>=<tag_value>[,...]] <field_key>=<field_value>[,...] [<timestamp>]
```

Ví dụ:

```text
device_event,device_id=s-01,site=Hà\ Nội message="Máy báo nóng, cần kiểm tra",active=true 1735689600000000000
```

Các ranh giới là:

| Đoạn | Thành phần thực tế | Vai trò của khoảng trắng |
|---|---|---|
| `device_event,device_id=s-01,site=Hà\ Nội` | Table/measurement cùng tag set | `\ ` trong tag value đại diện **một dấu cách thuộc dữ liệu** |
| `message="Máy báo nóng, cần kiểm tra",active=true` | Field set | Khoảng trắng **bên trong chuỗi có nháy kép** là dữ liệu |
| `1735689600000000000` | Timestamp | Dấu cách trước timestamp là **dấu phân tách cú pháp** |

Trong Line Protocol, một dấu cách **không escape** nằm ngoài chuỗi phân tách phần **measurement/tags** với **fields**, và tiếp theo phân tách **fields** với **timestamp**. Dấu phẩy không escape tách **tag pairs** hoặc **field pairs**. Dấu bằng không escape xác định **key=value**. Một dấu cách thừa đặt sai vị trí có thể khiến parser hiểu một phần tag value là field set hoặc một phần field là timestamp.

```text
# ĐÚNG: dấu cách trong tag value đã escape
device_event,site=Hà\ Nội message="Máy hoạt động"

# SAI: dấu cách không escape kết thúc tag set quá sớm
device_event,site=Hà Nội message="Máy hoạt động"

# ĐÚNG: dấu phẩy trong field string value nằm trong nháy kép
device_event message="Nhiệt độ cao, kiểm tra cảm biến"

# SAI: field text không có nháy kép và dấu phẩy bị đọc như phân tách fields
device_event message=Nhiệt độ cao, kiểm tra cảm biến
```

**Một dòng Line Protocol là một point.** Dấu xuống dòng thực `LF` (newline, byte `0A`) kết thúc dòng dữ liệu; không phải dấu xuống dòng hợp lệ để nhúng vào tag value hoặc string field value. Đây là điểm khác với cách JSON cho phép biểu diễn newline qua quy tắc escape của **JSON**.

## 2. Đặt dấu nháy ở đúng vị trí

### 2.1. Quy tắc quyết định

| Thành phần Line Protocol | Có bọc bằng `"..."` để tạo chuỗi không? | Cách viết đúng |
|---|---|---|
| Measurement/table | **Không** | `device_event` |
| Tag key | **Không** | `site` |
| Tag value | **Không** | `site=Hà\ Nội` |
| Field key | **Không** | `message` |
| **Field value kiểu string** | **Có, bắt buộc dùng nháy kép** | `message="Đã xử lý"` |
| Field value kiểu Boolean | **Không** | `active=true` |
| Field value kiểu float | **Không** | `temperature_c=27.4` |
| Field value kiểu signed integer | **Không**, dùng hậu tố `i` | `errors=2i` |
| Timestamp | **Không**, là số nguyên | `1735689600000000000` |

Dấu **nháy đơn** `'` **không** được dùng để bao string field value. Một dấu nháy đơn bình thường nằm **bên trong** string field value đã bọc bằng nháy kép, ví dụ `message="don't restart"`, không cần escape theo quy tắc Line Protocol.

```text
# Field string: đúng
device_event message="Đã xử lý cảnh báo"
device_event message="don't restart"
device_event code="007",active=true,count=7i,ratio=0.7

# Các kiểu khác khi đặt nháy sẽ bị đổi nghĩa
device_event active="true",count="7"
# active và count ở dòng trên là string, KHÔNG phải Boolean/integer

# Sai: không dùng nháy đơn làm dấu bao field string
device_event message='Đã xử lý cảnh báo'

# Sai: timestamp không được nằm trong nháy
device_event message="OK" "1735689600000000000"
```

**Chú ý:** nếu một field từng được ghi là số hoặc Boolean, lần ghi sau đổi thành **string** có thể bị từ chối vì **field type conflict** (TSM v1/v2 theo shard; InfluxDB 3 theo column schema). Vì vậy `true` và `"true"` không phải hai cách viết tương đương.

### 2.2. Bọc tag hoặc tên bằng nháy sẽ làm gì?

Trong Line Protocol, dấu nháy đơn/nháy kép đặt quanh **measurement, tag key, tag value hoặc field key** thường được xử lý như **ký tự thuộc tên/giá trị**, không phải cú pháp đặt tên string. Trong InfluxDB 1/2, điều này có thể tạo tên measurement/tag bất ngờ; ở InfluxDB 3 Core/Enterprise, một số tên còn có thể **không hợp lệ theo quy định naming**.

```text
# Dữ liệu có tag value là s-01
device_event,device_id=s-01 message="OK"

# Không viết thế này để "nhấn mạnh là string":
device_event,device_id="s-01" message="OK"
# Nếu được chấp nhận, tag value chứa cả hai dấu nháy kép

# Không viết thế này để chỉ định tên table:
"device_event",device_id=s-01 message="OK"
# V1/V2 có thể tạo measurement mang dấu nháy trong tên;
# V3 có quy tắc tên table riêng, có thể từ chối
```

Với InfluxQL và SQL, **cú pháp query lại khác**: tên cột/tên bảng có thể dùng dấu nháy kép để quote **identifier**, còn literal văn bản thường dùng dấu nháy đơn trong SQL. Với Flux, chuỗi trong biểu thức dùng cú pháp string của **Flux**. **Không sao chép dấu nháy từ câu SQL/Flux vào Line Protocol**. Ví dụ:

```sql
-- SQL InfluxDB 3: 'Hà Nội' là literal văn bản của câu truy vấn
SELECT time, device_id, message
FROM device_event
WHERE site = 'Hà Nội'
ORDER BY time DESC
LIMIT 10;
```

```text
# Line Protocol tương ứng: tag value không bọc bằng nháy
device_event,site=Hà\ Nội,device_id=s-01 message="OK"
```

## 3. Bảng escape bắt buộc theo từng vị trí

Không tồn tại một hàm `escape()` duy nhất áp dụng như nhau cho mọi phần của point. Mỗi loại token dùng bộ ký tự đặc biệt khác nhau:

| Vị trí | Ký tự phải escape bằng `\` | Ví dụ Line Protocol | Giá trị muốn biểu diễn |
|---|---|---|---|
| Measurement (v1/v2) hoặc tên table theo cú pháp chung | Dấu phẩy `,`; dấu cách | `power\ metrics` | `power metrics` |
| Tag key | Dấu phẩy `,`; dấu bằng `=`; dấu cách | `sensor\ type=...` | Key `sensor type` |
| Tag value | Dấu phẩy `,`; dấu bằng `=`; dấu cách | `site=Nhà\ A\,\ tầng\ 2` | `Nhà A, tầng 2` |
| Field key | Dấu phẩy `,`; dấu bằng `=`; dấu cách | `error\ code=4i` | Key `error code` |
| **String field value** | **Nháy kép `"`; gạch chéo ngược `\`** | `message="Báo \"nóng\""` | `Báo "nóng"` |
| Số/Boolean field value | **Không bọc nháy** | `count=4i,ok=true` | Integer, Boolean |
| Timestamp | **Không escape/bọc nháy** | `1735689600000000000` | Unix time |

Với measurement và key, các ví dụ chứa khoảng trắng hoặc dấu phẩy minh họa **quy tắc parser** chung. **InfluxDB 3 Core/Enterprise có naming restrictions chặt hơn cho table/tag key/field key** (các tên phải bắt đầu bằng chữ/số và chỉ dùng những ký tự được hỗ trợ như chữ/số/`-`/`_`), nên **đừng cho rằng mọi tên escape được trên v1/v2 sẽ tạo được trong v3**. Khi cần tương thích nhiều thế hệ, đặt identifiers ASCII đơn giản như `device_event`, `site`, `message` và dành văn bản Unicode/phức tạp cho **giá trị**.

### 3.1. Dấu phẩy, dấu bằng và khoảng trắng trong tag values

```text
# "Hà Nội" có một khoảng trắng
environment,site=Hà\ Nội temperature_c=26.5

# "khu A, tầng 2" có dấu cách và dấu phẩy
environment,area=khu\ A\,\ tầng\ 2 temperature_c=26.5

# "line=2" có dấu bằng thuộc tag value
environment,location=line\=2 temperature_c=26.5

# Dấu phẩy/equals bên trong field string KHÔNG cần escape
device_event message="Vị trí: khu A, tầng 2; trạng thái=OK"
```

Trong `location=line\=2`, ký tự `\=` đảm bảo `=` thuộc **nội dung tag value**. Không cố bọc `site="Hà Nội"` thay cho `site=Hà\ Nội`. Nếu tag value chứa ký tự `,` hoặc `=` mà không escape, parser có thể tách thành nhiều tag pairs sai.

### 3.2. Dấu nháy kép bên trong string field value

```text
# Lưu thực tế: Máy trả "OK" sau 2 giây
device_event message="Máy trả \"OK\" sau 2 giây"

# Dấu nháy đơn trong chuỗi không đòi escape Line Protocol
device_event message="Lệnh 'restart' đã bị từ chối"

# Dấu phẩy/dấu bằng/dấu cách bên trong field string là dữ liệu
device_event message="id=7, kết quả=đúng"
```

Dấu `"` ở đầu và cuối là **dấu bao**. Để lưu **một ký tự nháy kép thực** bên trong, đặt `\` ngay trước nó: `\"`. Đừng thay bằng `""` theo thói quen SQL hay `&quot;` của HTML: đó **không phải quy tắc escape của Line Protocol**.

### 3.3. Gạch chéo ngược `\`, đường dẫn Windows và regex

Backslash vừa có thể là dữ liệu, vừa dùng để escape. Tài liệu InfluxData mô tả rằng **hai backslash liên tiếp** được diễn giải thành **một backslash thực**. Vì vậy, để biểu diễn đường dẫn Windows bằng **string field** an toàn:

```text
# Giá trị sau khi giải mã: C:\logs\sensor.txt
device_event path="C:\\logs\\sensor.txt"

# Giá trị sau khi giải mã: ^device\d+$
device_event regex="^device\\d+$"
```

Với chuỗi lớn do ứng dụng tạo, hãy escape **backslash trước rồi mới escape double quote**, tránh trình tự thay thế thứ hai lại can thiệp vào backslash vừa thêm. Ví dụ cùng nội dung đầu vào có backslash và nháy kép:

```text
# Muốn lưu: C:\logs\"alert".txt
device_event path="C:\\logs\\\"alert\".txt"
```

Khi nhìn chuỗi trong mã nguồn JavaScript/Python/TOML/YAML, có thể xuất hiện **thêm một tầng escape của ngôn ngữ nguồn**. Hãy kiểm tra **bytes Line Protocol cuối cùng được gửi qua HTTP**, đừng dựa vào số dấu `\` trong ảnh chụp mã nguồn. Nếu trường hợp quá khó đọc, tạo point bằng thư viện ghi chính thức hoặc kiểm tra round-trip trước khi đưa vào luồng ingest.

## 4. Unicode: tiếng Việt, emoji và ký tự kết hợp

### 4.1. Unicode được dùng ở đâu?

Line Protocol là định dạng **văn bản**. Tài liệu InfluxData minh họa tag value và field string chứa emoji; tiếng Việt cũng có thể dùng trong **tag values** và **string field values** khi gửi dưới dạng UTF-8 hợp lệ.

```text
device_event,device_id=s-01,site=Hà\ Nội message="Cảm biến báo quá nhiệt 🔥",active=true
device_event,device_id=s-02,site=Đà\ Nẵng message="Đã trở lại bình thường ✅",active=true
device_event,device_id=s-03,label=khu\ vực\ Đông\ Á message="Nhận chuỗi: tiếng Việt, 日本語, العربية"
```

**Các chữ có dấu và emoji không phải ký tự phân tách của Line Protocol.** Chỉ cần escape ký tự phân tách thực tế, như **dấu cách ASCII**, dấu phẩy và dấu bằng trong tag value. Không tự thêm dấu `\` trước `à`, `Đ`, `🔥` hoặc dấu hỏi `?`. Dấu nháy kép vẫn bắt buộc nếu toàn bộ **field value** là string.

**Khuyến nghị qua nhiều phiên bản:** giữ **measurement/table và tag/field keys bằng ASCII** theo `snake_case` (`device_event`, `device_id`, `message`) để tránh giới hạn tên cột v3 và hạn chế lỗi quote ở SQL. Đối với **tag values** là địa điểm/nhãn hiển thị và **field string values** là thông báo, giữ Unicode nếu được hợp đồng dữ liệu cho phép.

### 4.2. Mã hóa UTF-8 và byte thực gửi đi

Điều quan trọng là dữ liệu đi đến API ở dạng **UTF-8 nguyên vẹn**:

```text
Nguồn UTF-8
   -> ứng dụng/SDK hoặc Telegraf tạo Line Protocol
   -> HTTP body (text/plain; charset=utf-8)
   -> parser Line Protocol
   -> lưu tag/field string
   -> query SQL/InfluxQL/Flux
   -> client giải mã UTF-8 và hiển thị
```

Nếu terminal dùng encoding khác, ký tự `Đ`, `ộ` hoặc emoji có thể biến thành dấu `?` hay `�` *trước khi* InfluxDB nhận dữ liệu. HTTP `Content-Type: text/plain; charset=utf-8` chỉ mô tả kiểu nội dung, **không tự sửa một body đã mã hóa sai**. Với file dữ liệu, dùng **UTF-8 không BOM**, newline `LF` và tránh công cụ tự biến đổi CRLF/BOM theo môi trường. Không lưu Line Protocol dưới dạng UTF-16 rồi gửi nguyên bytes vì parser cần văn bản được mã hóa phù hợp.

Khi tìm lỗi hiển thị, phân biệt:

1. **Sai trước khi gửi:** ký tự đã hỏng tại file, console, API gateway hoặc collector; InfluxDB nhận đúng bytes *đã hỏng*.
2. **Sai lúc tạo point:** thiếu escape khiến parser chia sai phần, dù UTF-8 hợp lệ.
3. **Sai sau khi truy vấn:** dữ liệu lưu đúng nhưng client/font/render hoặc bước export không hiển thị đúng.

Khác nhau về **số ký tự** và **số byte UTF-8** cũng quan trọng khi kiểm tra kích thước chuỗi. Một emoji có thể chiếm nhiều byte; đừng chỉ tính số ký tự JavaScript/Python để quyết định đã vượt giới hạn. **InfluxDB 3 Core** tài liệu hiện hành nêu giới hạn chuỗi *table name/tag key/tag value/field key* là **64 KB**, còn **string field value** đến **1 MB**; **InfluxDB 1/2** có giới hạn và quy tắc riêng. Ngoài giới hạn thành phần, request/HTTP proxy có thể có ngưỡng payload khác. Không dùng field string làm kho lưu tài liệu lớn.

### 4.3. Ký tự nhìn giống nhau chưa chắc giống nhau

Trong Unicode, một ký tự tiếng Việt có thể được biểu diễn dưới dạng **ký tự đã tổ hợp (NFC)** hoặc **ký tự cơ sở và dấu kết hợp (NFD)**. Hai chuỗi có thể hiển thị gần như giống hệt nhưng gồm các code point/bytes khác nhau. **Không được mặc định InfluxDB tự chuẩn hóa Unicode theo NFC**, và không nên xem những giá trị có vẻ giống trên màn hình là chắc chắn bằng nhau khi lọc/nhóm.

Ví dụ minh họa bằng Python (đoạn mã để hiểu Unicode, không phụ thuộc SDK InfluxDB):

```python
import unicodedata

a = "Café"       # ký tự é được tổ hợp
b = "Cafe\u0301" # chữ e + dấu sắc kết hợp

print(a == b)  # False nếu code point khác nhau
print(unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b))
# True
```

Trong pipeline cảm biến/Telegraf/gateway, nếu cùng một nhãn địa điểm có thể đến từ nhiều hệ thống, hãy **chọn chính sách NFC cho giá trị nhận diện** và áp dụng **trước khi tạo Line Protocol**; ghi nhận quy ước trong schema contract. Đừng tự động xóa dấu hay chuyển chữ hoa/thường đối với tên riêng hoặc nội dung log nếu việc đó làm mất ý nghĩa nghiệp vụ.

### 4.4. Unicode và tag cardinality

`site=Hà\ Nội`, `site=Ha\ Noi`, `site=HÀ\ NỘI` và các dạng chuẩn hóa khác nhau có thể tạo **nhãn khác nhau**. Điều này làm sai các phép `GROUP BY site` và tăng số tổ hợp tag, đặc biệt đáng quan tâm với InfluxDB 1/2 dùng TSM index. Giải pháp là thống nhất **mã định danh ổn định** làm tag (ví dụ `site_id=hn_01`), đặt tên hiển thị có dấu trong catalog hoặc một field string tùy thiết kế, rồi đối chiếu mã với nhãn khi hiển thị.

Unicode không phải là “nguy hiểm”; điều cần kiểm soát là **ngữ nghĩa, normalization, encoding và cardinality**.

## 5. Văn bản đặc biệt: JSON, log, URL và dấu `#`

### 5.1. Lưu JSON như một **string field**, không phải JSON object

Giả sử sự kiện có JSON nguồn:

```json
{"level":"warn","ok":true,"source":"cảm biến-01"}
```

Nếu quyết định lưu nguyên JSON dưới dạng **một field string**, toàn bộ JSON phải nằm trong dấu nháy kép của Line Protocol và **những dấu nháy kép bên trong JSON** phải escape:

```text
device_event,device_id=s-01 payload="{\"level\":\"warn\",\"ok\":true,\"source\":\"cảm biến-01\"}"
```

Giá trị field `payload` sau khi giải mã là **chuỗi JSON**, không phải một cột dữ liệu đã được InfluxDB tự tách thành `level`, `ok` và `source`. Để truy vấn/đặt cảnh báo theo mức `warn`, thường nên **trích riêng field hoặc tag cần lọc** ngay ở pipeline:

```text
device_event,device_id=s-01,level=warn ok=true,payload="{\"level\":\"warn\",\"ok\":true,\"source\":\"cảm biến-01\"}"
```

Khi JSON gốc có cả backslash và dấu nháy, bạn phải vượt qua **hai lớp serialization** (JSON nội bộ, rồi Line Protocol). Không tự chắp nối chuỗi thủ công không kiểm chứng: dùng JSON serializer chuẩn để tạo chuỗi JSON trước, sau đó dùng **Line Protocol string escaping** hoặc SDK builder để đóng gói.

### 5.2. Nội dung log hoặc thông báo lỗi

```text
service_event,service=payments,severity=warning message="HTTP 500: lỗi xác thực, thử lại",attempt=2i
service_event,service=payments,severity=info message="User's session closed; trace_id=abc-123"
service_event,service=payments,severity=error message="Handler returned \"timeout\""
```

Dấu `:`, `;`, `=`, dấu phẩy, dấu nháy đơn và dấu cách bên trong một **string field value đã bọc nháy kép** không cần escape (ngoại trừ ký tự `"` và `\`). Với bản ghi log có dữ liệu cá nhân/secret, lọc hoặc che nội dung trước khi ghi; không vì parser chấp nhận được mà đưa mọi payload log vào tag hoặc string field.

Nếu cần tìm kiếm log toàn văn theo nội dung, đánh giá công cụ chuyên dụng; InfluxDB phục vụ truy vấn chuỗi thời gian và **không mặc nhiên là search engine full-text** cho các đoạn văn bản dài.

### 5.3. URL và ký tự phân tách bên trong URL

```text
# URL đặt trong string field value: ? & = / : không cần escape Line Protocol
http_event,service=api request_url="https://example.test/search?q=nhiet+do&lang=vi",status_code=200i

# Nếu cố lưu URL làm tag value thì dấu = phải escape theo quy tắc tag;
# các ký tự ?, + và & không cần escape theo Line Protocol
http_event,service=api,path=/search?q\=nhiet+do&lang\=vi status_code=200i
```

Dòng thứ hai chỉ minh họa có thể cần nhiều bước escape khi một chuỗi động được dùng làm tag; **đừng chọn full URL/query string có giá trị thay đổi liên tục làm tag** nếu không có nhu cầu lọc và kế hoạch kiểm soát cardinality. Với URL trong field string, escape thêm đúng **Line Protocol double quote và backslash** nếu chúng xuất hiện; ký tự `&` và `?` vốn không phải dấu phân tách của Line Protocol. **URL-encoding** cho HTTP query parameter và **Line Protocol escaping** là hai quy tắc khác nhau.

### 5.4. Dấu `#` và dòng chú thích

```text
# Dòng này là comment, không được ghi như một point
device_event,device_id=s-01 message="Đã nhận #alert",active=true
device_event,device_id=s-02,label=#critical message="Đã tiếp nhận"
```

Khi `#` nằm **ở đầu một dòng**, Line Protocol coi phần sau là comment. Khi nằm **bên trong tag value hoặc field string**, nó là dữ liệu. Không nên thêm comment kiểu `# ...` **ở cuối dòng dữ liệu** vì đây không phải cú pháp chú thích cuối dòng phổ quát. Chỉ dùng dòng bắt đầu bằng `#` để viết giải thích trong các ví dụ.

## 6. Newline, CRLF, tab và ký tự điều khiển

### 6.1. Newline thực không phải một phần của field string

Ví dụ lỗi:

```text
# SAI: người gửi muốn lưu một message gồm hai dòng, nhưng dòng mới ngắt point
device_event message="Dòng đầu
Dòng thứ hai"
```

Không sử dụng `\n` theo kiểu JSON với giả định Line Protocol tự giải mã nó thành newline. Chuẩn Line Protocol **không hỗ trợ newline thực bên trong tag value hoặc field value**; `\n` trong mã nguồn Python/JS có thể đã được chuyển thành newline **trước khi gửi**. Muốn lưu log nhiều dòng, hãy áp dụng **một quy tắc mã hóa riêng và kiểm chứng đảo ngược** (ví dụ chuỗi đã chuyển thành Base64 có tài liệu đi kèm, hoặc thay bằng ký hiệu phân tách có nghĩa rõ ràng). Với log dài, nên lưu ở hệ lưu trữ phù hợp và chỉ đưa timestamp, event code, trạng thái hay tham chiếu vào InfluxDB.

### 6.2. CRLF và tab

- **LF** `\n` là ký tự phân tách line protocol được tài liệu mô tả. Trong các file/batch, chuẩn hóa đầu ra thành **UTF-8 không BOM, newline LF**; đừng dựa vào cách parser xử lý `CRLF` hoặc `CR` ở mọi sản phẩm/proxy.
- **Tab** `\t` và các control characters khác có thể bị code editor/terminal/HTTP parser xử lý khác nhau hoặc làm sai dấu cách cú pháp. Đừng dùng tab để phân tách token Line Protocol; dùng **một dấu cách ASCII** rõ ràng.
- **NUL** `\x00`, các ký tự điều khiển vô hình hoặc chuỗi không phải UTF-8 hợp lệ nên được **từ chối hoặc làm sạch có ghi log** ở nguồn, không âm thầm đưa vào tag/field.
- **UTF-8 BOM** là byte mở đầu tệp text có thể xuất hiện dưới dạng một ký tự vô hình trước measurement đầu tiên; tránh gửi BOM trong HTTP body.

Thực hành khi nhận văn bản tự do: phân biệt *dữ liệu mô tả* với *văn bản nguyên gốc cần bảo toàn byte-by-byte*. Nếu cần bảo toàn chính xác một log chứa newline, NUL hay byte không hợp lệ, **không nhét trực tiếp** vào một Line Protocol field string; dùng mã hóa phù hợp và schema contract nói rõ cách giải mã.

## 7. Nhiều tầng escape: nguồn ứng dụng → shell/JSON → Line Protocol → SQL

Một ký tự nháy kép có thể xuất hiện qua nhiều tầng:

| Tầng | Cách biểu diễn ví dụ | Ai giải mã? |
|---|---|---|
| Giá trị ứng dụng | `Máy trả "OK"` | Chưa mã hóa |
| Line Protocol field string | `message="Máy trả \"OK\""` | Parser Line Protocol |
| HTTP body | **Byte UTF-8 chính xác của dòng trên** | Server đọc body, không phải JSON |
| SQL filter trong InfluxDB 3 | `WHERE message = 'Máy trả "OK"'` | Parser **SQL**, quy tắc khác |

Nếu dùng một SDK `write_point`/`Point` builder phù hợp phiên bản, hãy ưu tiên API có tham số tách biệt cho measurement, tags, fields và timestamp: thư viện sẽ xử lý nhiều trường hợp quoting. Nếu phải tự tạo Line Protocol, **chỉ escape ở tầng cần thiết** và thử round-trip.

### 7.1. Xây string field value an toàn (ví dụ Python)

Đây là ví dụ **hàm xử lý một field string value**, không thay thế thư viện tạo point đầy đủ:

```python
def lp_string_field(value: str) -> str:
    """Return a line-protocol string FIELD value, including its quotes."""
    if not isinstance(value, str):
        raise TypeError("Expected Unicode text")
    if any(ch in value for ch in ("\n", "\r", "\x00")):
        raise ValueError("Unsupported control character in a field value")
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped + '"'

value = 'Máy trả "OK"; log ở C:\\logs\\sensor.txt'
encoded = lp_string_field(value)
print("message=" + encoded)
# In ra một field string value đã escape cho Line Protocol.
```

Hàm trên **không** escape tên table, tag key/value hay field key; những thành phần đó có quy tắc khác. Nó cũng không giải quyết việc Unicode normalization hoặc chọn schema. Khi nhận payload từ bên ngoài, cần giới hạn kích thước và quyết định rõ cách xử lý ký tự điều khiển.

### 7.2. Không biến dữ liệu người dùng thành cú pháp Line Protocol

Nếu một tên thiết bị được chèn thẳng bằng nối chuỗi:

```text
device_event,device_id=<input> message="OK"
```

và `input` vô tình chứa `,`, `=`, dấu cách hoặc `\n`, dòng có thể bị parse thành các tags khác, hoặc **thêm một point** không mong muốn. Đây là lỗi **cấu trúc dữ liệu**, không chỉ lỗi hiển thị. Cần:

1. Xác định input là **tag value** hay **field string value**.
2. Validate encoding, ký tự điều khiển, chiều dài, normalization.
3. Escape đúng **vị trí** hoặc dùng builder của SDK.
4. Gửi body bằng giao thức API đúng thế hệ, quan sát lỗi từng dòng.
5. Query lại giá trị thực, bảo đảm nó trùng hợp đồng dữ liệu.

**Không dùng** JSON escaping, HTML escaping hay URL encoding thay thế escape Line Protocol.

## 8. Thực hành end-to-end với Unicode và dấu nháy

Ví dụ sau sử dụng **InfluxDB 3 Core/Enterprise**, giả định đã có database `lab_metrics` và token có quyền ghi/đọc. Dùng Bash/WSL với terminal hỗ trợ UTF-8. Lệnh dùng **here-document với delimiter được quote** để shell **không nội suy** `$`, `\` hoặc dấu nháy trong payload.

### 8.1. Ghi point chứa tiếng Việt, dấu nháy, backslash và JSON

```bash
# INFLUXDB3_AUTH_TOKEN đã được nạp an toàn trong môi trường.
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @- <<'LP'
device_event,device_id=s-01,site=Hà\ Nội message="Máy báo \"nóng\", kiểm tra ngay",path="C:\\logs\\sensor.txt",payload="{\"level\":\"warn\",\"retry\":2}",active=true
LP
```

**Đọc nghĩa từng field sau giải mã:**

| Cột | Giá trị logic cần nhận được |
|---|---|
| Tag `device_id` | `s-01` |
| Tag `site` | `Hà Nội`, không có dấu `\` hoặc nháy kép |
| Field `message` | `Máy báo "nóng", kiểm tra ngay` |
| Field `path` | `C:\logs\sensor.txt` |
| Field `payload` | Chuỗi JSON `{"level":"warn","retry":2}` |
| Field `active` | Boolean `true` |
| `time` | Server gán thời điểm nhận do không truyền timestamp |

Vì `accept_partial=false`, nếu batch chứa lỗi Line Protocol, API từ chối toàn bộ batch; kiểm tra **HTTP status + body** chứ không suy thành công chỉ vì `curl` có exit code 0. Không chạy ví dụ trong database production có table `device_event` với field type khác.

### 8.2. Query lại bằng SQL của v3

```bash
curl -sS -G \
  'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode "q=SELECT time,device_id,site,message,path,payload,active FROM device_event WHERE site = 'Hà Nội' ORDER BY time DESC LIMIT 5" \
  --data-urlencode 'format=json'
```

Đối chiếu từng giá trị với bảng ở mục 8.1. Nếu query không thấy point, kiểm tra **tên database**, **token**, **timestamp/retention**, bảng được tạo và cách tag `site` đã escape; tránh chỉ thử thêm dấu nháy quanh tag để “sửa lỗi”.

### 8.3. Nếu dùng InfluxDB 1/2 hoặc Telegraf

**Line Protocol string escaping giống về nguyên tắc**, nhưng API ghi và cách query khác nhau:

| Sản phẩm | Điểm cần đổi khi gửi ví dụ |
|---|---|
| **InfluxDB 1 OSS** | `POST /write?db=lab_metrics`, InfluxQL; xác thực theo cấu hình v1 |
| **InfluxDB 2 OSS** | `POST /api/v2/write?org=...&bucket=...`, header `Authorization: Token ...`; query Flux |
| **InfluxDB 3 Core/Enterprise** | `POST /api/v3/write_lp?db=...`, header Bearer; query SQL/InfluxQL |
| **Cloud Serverless / Cloud (TSM)** | Dùng write/query API đúng sản phẩm và token tương ứng; không giả định native v3 endpoint |

Với Telegraf, các plugin input/processor có thể sinh field string hoặc tag value từ logs, nhãn thiết bị hay JSON. Trước khi bật output InfluxDB, hãy xem một **mẫu Line Protocol thực được agent tạo ra**, rồi kiểm tra Unicode, escaping và field types. Không sửa payload đã escape một lần bằng cách thêm escape lần hai ở gateway, trừ khi tầng giao tiếp tiếp theo thực sự yêu cầu.

## 9. Ma trận sai sót thường gặp

| Triệu chứng | Nguyên nhân | Hướng kiểm tra |
|---|---|---|
| Ghi `message='OK'` báo lỗi | Dùng nháy đơn bao string field | Dùng `message="OK"` |
| `active="true"` nhưng query coi là text | Dấu nháy kép làm field thành string | Dùng `active=true` nếu schema yêu cầu Boolean |
| `site="Hà Nội"` lọc `Hà Nội` không ra | Nháy kép thuộc tag value; dấu cách chưa escape | Dùng `site=Hà\ Nội` |
| `message="Máy trả "OK""` không parse được | Nháy kép nội bộ không escape | Dùng `message="Máy trả \"OK\""` |
| Đường dẫn `C:\logs` bị thay đổi sau round-trip | Backslash trong field string chưa escape nhất quán | Dùng `C:\\logs` trong HTTP body |
| Thiết bị ở `Hà Nội` có nhiều nhóm | Khác hoa/thường, NFC/NFD hoặc chữ có dấu | Áp canonical tags/Unicode normalization ở nguồn |
| Tên table/column có dấu hoặc space bị từ chối trên v3 | Naming restrictions riêng cho v3 | Dùng identifiers ASCII đơn giản |
| Message nhiều dòng bị cắt thành nhiều point | Newline thực trong field string | Mã hóa/chuẩn hóa log multiline theo hợp đồng |
| Đầu tiên có ký tự lạ vô hình | BOM UTF-8, CRLF hoặc control character | Gửi UTF-8 không BOM và LF |
| Emoji hiển thị thành `�` | Encoding sai ở terminal/file/proxy | Kiểm tra bytes UTF-8 trước khi gửi, rồi query và hiển thị |
| JSON string hiển thị thêm dấu `\` | Đã escape ở hai tầng hoặc query renderer còn escape JSON | Phân biệt JSON response encoding với giá trị field lưu thực |
| Response 4xx sau một batch lớn | Có dòng sai cú pháp; có thể partial write tùy API | Gửi thử một dòng, dùng `accept_partial=false` ở native v3, đọc lỗi |

## 10. Bài tập phân tích và đáp án

### Bài tập A — Đúng hay sai?

Hãy đọc các dòng sau, **không chạy tất cả vào cùng table** vì ví dụ có field types cố ý khác nhau:

```text
# (1)
sensor,site=Đà\ Nẵng status="hoạt động",online=true
# (2)
sensor,site="Đà\ Nẵng" status="hoạt động",online=true
# (3)
sensor,site=Đà\ Nẵng status='hoạt động',online=true
# (4)
sensor,site=Đà\ Nẵng status="Người dùng nói \"OK\""
# (5)
sensor,site=Đà\ Nẵng status="cảnh báo, mức=2"
# (6)
sensor,site=Đà Nẵng status="hoạt động"
```

**Giải đáp:**

1. (1) **Đúng**, tag `site` là `Đà Nẵng`, `status` là string, `online` là Boolean.
2. (2) **Không đúng với ý định lưu site là `Đà Nẵng`**. Dấu nháy kép có thể là một phần tag value; query lọc theo giá trị sạch sẽ khác.
3. (3) **Sai cú pháp string field**, do nháy đơn không dùng để bao field string.
4. (4) **Đúng**; `\"` biểu diễn ký tự `"` trong nội dung.
5. (5) **Đúng**; dấu phẩy và dấu `=` không phải escape bên trong string field value đã có nháy kép.
6. (6) **Sai**; dấu cách không escape trong tag value có thể phá ranh giới tag/field.

### Bài tập B — Chuyển văn bản thô thành Line Protocol

**Dữ liệu đầu vào**:

| Thuộc tính | Văn bản thực |
|---|---|
| device_id | `s-01` |
| site | `Hà Nội, cơ sở A` |
| message | `Máy trả "WARN": nhiệt độ > 40°C` |
| file | `C:\logs\alarm.txt` |
| is_alert | Boolean `true` |

**Đáp án gợi ý** (dùng table `device_event`):

```text
device_event,device_id=s-01,site=Hà\ Nội\,\ cơ\ sở\ A message="Máy trả \"WARN\": nhiệt độ > 40°C",file="C:\\logs\\alarm.txt",is_alert=true
```

Kiểm tra:

- `site` là **tag value** nên escape cả dấu cách và dấu phẩy; ký tự `ơ`, `ộ` và `A` được giữ nguyên UTF-8.
- `message` là **field string**, cần nháy kép bao ngoài và escape nháy kép nội bộ; dấu `:`, `>`, khoảng trắng và `°` không cần escape.
- `file` là **field string**, mỗi `\` trong đường dẫn thô được biểu diễn bằng `\\` trong Line Protocol.
- `is_alert=true` không có nháy, nên là **Boolean**; không có timestamp thì server gán thời gian hiện tại.

### Bài tập C — Tìm lỗi trong luồng ingest

Một gateway nhận `site = "Hà Nội"` (dấu kết hợp) còn Telegraf gửi `site = "Hà Nội"` (ký tự đã tổ hợp). Dashboard lọc một giá trị thấy thiếu một nửa dữ liệu, dù cả hai string hiển thị giống nhau.

**Hướng giải:** lấy bytes/code points của hai chuỗi **trước khi tạo Line Protocol**, normalize theo **NFC** ở cả hai producer hoặc chuẩn hóa thành `site_id` có mã ổn định, sau đó escape dấu cách cho tag value. Đồng bộ cách ghi tên địa điểm trong schema contract. Đừng đổi nghĩa timestamp hoặc chạy overwrite điểm cũ nếu chưa có kế hoạch backfill.

## 11. Checklist trước khi đưa văn bản đặc biệt vào production

1. **Chọn đúng vị trí:** text cần lưu là tag value hay string field value? Không đưa message tự do hoặc full URL biến thiên liên tục vào tag khi không cần lọc.
2. **Chọn đúng quote:** chỉ string field value dùng `"..."`; field số/Boolean và timestamp không quote; identifiers và tags không bọc quote để “chỉ định kiểu”.
3. **Escape theo vị trí:** measurement/table name, tag key/value, field key và string field value có bộ quy tắc riêng.
4. **Kiểm tra UTF-8:** payload không BOM, newline LF, không có raw control characters hoặc newline thực trong giá trị.
5. **Chuẩn hóa Unicode nhất quán:** NFC khi thích hợp; thống nhất chữ hoa/thường và danh mục địa điểm, không tự động xóa dấu.
6. **Kiểm tra sản phẩm:** Line Protocol chung, nhưng naming restrictions/limits/API của InfluxDB 1/2 và 3 khác nhau.
7. **Kiểm tra round-trip:** ghi một point test, query lại tags/fields, so sánh đúng văn bản và kiểu dữ liệu; phân biệt dấu escape của HTTP JSON response với dữ liệu thực.
8. **Kiểm tra batch:** quan sát HTTP status, thông tin parse error và partial write; đo số dòng thành công/thất bại trước khi bật Telegraf trên production.

**Ghi nhớ:** trong Line Protocol, **dấu nháy kép chỉ bao một string field value**; **backslash escape tùy vị trí**; **Unicode được giữ như dữ liệu văn bản UTF-8** nhưng không giải quyết thay cho normalization; và **newline thực kết thúc một point**. Chỉ khi cả bốn quy tắc được kiểm chứng, thông báo metrics/cảm biến/sự kiện mới có thể lưu và truy vấn đúng nghĩa.

## Tài liệu chính thức đối chiếu

1. [InfluxDB 3 Core — Line Protocol Reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — bảng quoting, escaping, Unicode/emoji, comments và naming restrictions.
2. [InfluxDB 3 Enterprise — Line Protocol Reference](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/) — so sánh quy tắc string/tag/field ở Enterprise.
3. [InfluxDB 2 OSS — Line Protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — quoting, string types, comments và ví dụ Unicode.
4. [InfluxDB 1 OSS — Line Protocol Reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — dấu nháy, backslash và những khác biệt cũ.
5. [InfluxDB 3 Core — Write Line Protocol](https://docs.influxdata.com/influxdb3/core/get-started/write/) — gửi body bằng API phù hợp sản phẩm.
