# Biểu diễn string, boolean, float, integer và unsigned integer trong InfluxDB Line Protocol

> **Chương:** Line Protocol  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Trọng tâm:** Mã hóa đúng **kiểu dữ liệu của field value** trong line protocol, tránh thay đổi kiểu ngoài ý muốn khi đưa metrics, số đo cảm biến và sự kiện vào InfluxDB. Phân biệt cú pháp đã được tài liệu chính thức xác nhận trên **InfluxDB 1.x, InfluxDB 2.x và InfluxDB 3 Core**.

## 1. Một chữ số hoặc dấu nháy có thể đổi toàn bộ kiểu dữ liệu

Giả sử hệ thống điều khiển dây chuyền gửi số lần máy hoạt động, trạng thái an toàn và nhiệt độ:

```text
machine_metrics,site=hn,device_id=m07 status="running",safe=true,temperature_c=27.5,cycle_count=42i,bytes_received=900u 1735689600000000000
```

Point trên có **năm loại field value** khác nhau:

| Field | Literal trong line protocol | Kiểu dự kiến | Vai trò |
|---|---|---|---|
| `status` | `"running"` | String | Trạng thái dạng văn bản |
| `safe` | `true` | Boolean | Cờ đúng/sai |
| `temperature_c` | `27.5` | Float64 | Giá trị liên tục có thể tính toán |
| `cycle_count` | `42i` | Signed integer (int64) | Bộ đếm nguyên có thể mang dấu |
| `bytes_received` | `900u` | Unsigned integer (uint64) | Bộ đếm nguyên không âm |

Ở cuối dòng, `1735689600000000000` là **timestamp Unix nanosecond**: ngày **2025-01-01 00:00:00 UTC**. Timestamp không thuộc năm loại **field value** nói trên.

Thử chỉ thay literal `cycle_count`:

```text
machine_metrics,site=hn,device_id=m07 cycle_count=42
machine_metrics,site=hn,device_id=m07 cycle_count=42i
machine_metrics,site=hn,device_id=m07 cycle_count=42u
machine_metrics,site=hn,device_id=m07 cycle_count="42"
```

Cả bốn nhìn giống “42”, nhưng lần lượt là **float**, **signed int64**, **unsigned uint64** và **string** ở các engine hỗ trợ tương ứng. Không nên ghi liên tiếp chúng vào **cùng field key của cùng measurement/table**: việc đổi kiểu có thể gây *field type conflict*, đặc biệt với cùng shard ở 1.x/2.x hoặc cùng table ở 3.x. Các dòng trên chỉ dùng để **so sánh cú pháp**, không phải batch ghi dữ liệu hợp lệ vào cùng một schema.

Mục tiêu học tập:

1. Đọc nhanh line protocol và nhận dạng đúng kiểu của từng field value.
2. Tạo literal string, boolean, float, signed integer và unsigned integer có cú pháp chuẩn.
3. Hiểu ranh giới int64/uint64, độ chính xác float64 và ý nghĩa của dấu nháy, hậu tố `i`/`u`.
4. Tránh lỗi escaping, parser, xung đột kiểu và sai lệch do chuyển đổi từ JSON, Telegraf hoặc SDK.
5. Kiểm tra kiểu dữ liệu bằng truy vấn phù hợp với phiên bản InfluxDB được triển khai.

## 2. Phân biệt field value với tag value, tên key và timestamp

Line protocol có cấu trúc khái quát:

```text
<measurement_or_table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Trong InfluxDB 1.x/2.x, phần đầu là **measurement**; trong InfluxDB 3 là **table**. Field set là phần bắt buộc; tag set và timestamp có thể bỏ qua. Dấu cách **không được escape** đầu tiên phân tách nhóm measurement/tag khỏi field set, dấu cách kế tiếp phân tách field set khỏi timestamp.

```text
#            measurement  tag set                  field set                                      timestamp
machine_metrics,site=hn,device_id=m07 status="running",safe=true,temperature_c=27.5 1735689600000000000
```

**Chỉ field value mới có kiểu string/boolean/float/int/uint theo cú pháp của bài này.** Tag key và tag value là chuỗi. Ví dụ:

```text
machine_metrics,site=001,verified=true safe=false 1735689600000000000
```

- `site=001` là **tag** có giá trị chuỗi `001`, không phải số 1.
- `verified=true` cũng là **tag** có giá trị chuỗi `true`, không phải boolean.
- `safe=false` nằm **sau dấu cách phân tách**, nên đây mới là **field boolean false**.

Chọn tag cho chiều nhận diện/lọc như `site`, `device_id`, `host`, còn giá trị đo như `temperature_c`, `request_count` đặt trong field. Quyết định tag/field phụ thuộc cách truy vấn và engine, nhưng **không thể “định kiểu” tag thành số bằng hậu tố `i`/`u`**. Ví dụ `device_id=12i` nếu đặt trong tag set vẫn là chuỗi literal `12i`.

Mỗi point có thể chứa nhiều field khác kiểu và cùng một timestamp. Nên gộp các field đo **cùng thực thể, cùng thời điểm**, chẳng hạn trạng thái, số đếm và điện áp của cùng máy; không gộp dữ liệu khác thời điểm chỉ để có một dòng ngắn hơn.

## 3. Bảng cú pháp năm kiểu field value

| Kiểu | Cú pháp đúng | Cú pháp dễ nhầm | Ghi chú |
|---|---|---|---|
| **String** | `state="running"` | `state=running`, `state='running'` | **Bắt buộc nháy kép** xung quanh field string |
| **Boolean** | `safe=true`, `safe=false`, `safe=t` | `safe="true"` | Không có nháy; nháy kép chuyển thành **string** |
| **Float64** | `value=42`, `value=42.0`, `value=-0.25`, `value=1.5e3` | `value="42.0"` | **Loại số mặc định** nếu không có `i`/`u` |
| **Signed int64** | `count=42i`, `delta=-7i`, `count=0i` | `count=42` | Hậu tố **`i`** giữ số nguyên 64-bit có dấu |
| **Unsigned uint64** | `bytes=42u`, `bytes=0u` | `bytes=-7u`, `bytes=42i` | Hậu tố **`u`**, chỉ cho số nguyên không âm; hỗ trợ được xác nhận cho **2.x/3.x** |

Trên cùng một dòng, phân tách các field bằng dấu phẩy **không có dấu cách**:

```text
typed_examples,site=lab message="ready",enabled=true,ratio=0.75,signed_delta=-12i,unsigned_total=99u 1735689600000000000
```

**Lưu ý phiên bản:** bảng minh họa đủ năm kiểu nên sử dụng trực tiếp với **InfluxDB 2.x hoặc InfluxDB 3**. Tài liệu line protocol chính thức của **InfluxDB 1.x OSS** liệt kê float, signed integer, string và boolean, **không cam kết kiểu unsigned `u`**. Muốn tương thích 1.x, không tự đưa `99u` vào dữ liệu khi chưa xác minh cụ thể bản đang chạy; dùng signed `99i` nếu giá trị vừa int64 hoặc thiết kế lưu giá trị lớn theo schema phù hợp. Không chuyển uint64 lớn sang float rồi tin rằng giữ nguyên mọi chữ số.

## 4. String: nháy kép dành riêng cho giá trị field

### 4.1. Cú pháp chuẩn

Field string phải đặt nội dung trong **nháy kép `"..."`**:

```text
events,service=checkout message="payment accepted" 1735689600000000000
events,service=checkout result="OK" 1735689660000000000
events,service=checkout detail="" 1735689720000000000
```

- `message="payment accepted"` là một field string có dấu cách ở bên trong: hợp lệ.
- `result="OK"` lưu chuỗi `OK`; không suy ra enum hoặc boolean.
- `detail=""` biểu diễn chuỗi rỗng. Chuỗi rỗng **khác** việc bỏ hẳn field khỏi point.
- Phân biệt chữ hoa/thường: `"OK"` và `"ok"` là hai chuỗi khác nhau.

**Không dùng nháy đơn** cho field string trong line protocol:

```text
# SAI: không phải cú pháp field string hợp lệ
events message='payment accepted'

# SAI: field string không có nháy kép
events message=payment_accepted

# ĐÚNG
events message="payment accepted"
```

Nháy đơn trong **câu SQL/InfluxQL** là một ngữ cảnh khác; không lấy quy tắc quoting của query làm quy tắc line protocol.

### 4.2. Escape dấu nháy kép và dấu gạch chéo ngược

Nếu nội dung cần chứa nháy kép, dùng `\"` **bên trong field string**. Nếu cần biểu diễn dấu gạch chéo ngược, hãy escape phù hợp bằng `\\` khi xuất payload.

```text
events,service=checkout message="user said \"retry\"" 1735689600000000000
events,service=checkout path="C:\\logs\\agent" 1735689660000000000
```

Giá trị diễn giải lần lượt là `user said "retry"` và `C:\logs\agent`. Nếu line protocol được truyền qua **JSON string, YAML, shell hoặc SDK**, các lớp ngôn ngữ bao ngoài có quy tắc escaping riêng. Ví dụ, ký tự `\` có thể cần thêm lớp escape ở JSON; phải phân biệt **literal JSON** với **byte payload line protocol thực sự**.

Dấu phẩy, dấu bằng, dấu cách và dấu hai chấm **bên trong field string đã được nháy kép** thường không cần escape theo quy tắc của **tag value**:

```text
events message="temperature: 28.5 C, status=ok" 1735689600000000000
```

Field value này là một chuỗi đầy đủ. Không được tự tách nó thành nhiều field ở dấu phẩy bên trong dấu nháy kép.

### 4.3. Dấu nháy quanh tên measurement/tag không có tác dụng “bao chuỗi”

Đối chiếu:

```text
# Không nên dùng: dấu nháy kép là một phần literal của tag value
events,site="hn plant" status="ok" 1735689600000000000

# Đúng: escape dấu cách trong tag value
events,site=hn\ plant status="ok" 1735689600000000000
```

Trong line protocol, nháy kép chỉ có ý nghĩa **định kiểu field string**. Dùng nháy kép quanh tag/measurement thường làm ký tự nháy **trở thành một phần giá trị/tên**, còn dấu cách vẫn phải escape; dòng đầu có thể bị parse lỗi do dấu cách không escape. Để tránh sửa lỗi phức tạp ở query, nên dùng tên key/tag đơn giản, ví dụ `site=hn_plant`.

### 4.4. Không nhầm string với dữ liệu dạng JSON

Nếu muốn lưu một mô tả như `{"reason":"hot"}` thành **một field string**, phải escape dấu nháy của JSON trong line protocol:

```text
events,site=hn payload="{\"reason\":\"hot\"}" 1735689600000000000
```

InfluxDB không tự hiểu `payload` là đối tượng JSON có cột con `reason` chỉ vì nội dung trông giống JSON. Nếu cần lọc/group thường xuyên theo `reason`, cân nhắc một tag `reason=hot` hoặc field riêng, theo mô hình dữ liệu của hệ thống. Với dữ liệu log lớn và schema linh động, đánh giá thêm log/event store chuyên dụng.

## 5. Boolean: không có nháy kép và không dùng 0/1 thay thế một cách tùy tiện

### 5.1. Dạng viết được chấp nhận khi ghi

Tài liệu line protocol của **InfluxDB 2.x và 3 Core** công bố các dạng sau:

| Giá trị | Các literal được chấp nhận khi **ghi** |
|---|---|
| True | `t`, `T`, `true`, `True`, `TRUE` |
| False | `f`, `F`, `false`, `False`, `FALSE` |

Nên chuẩn hóa đầu ra của producer thành **`true` và `false` chữ thường** để tăng khả năng đọc, giảm lỗi parser khi chuyển qua nhiều công cụ.

```text
health,host=api01 online=true 1735689600000000000
health,host=api01 online=false 1735689660000000000
health,host=api02 online=t 1735689600000000000
health,host=api02 online=F 1735689660000000000
```

`online=true` và `online=t` cùng là boolean true; `online=false` và `online=F` cùng là boolean false. Đây là cú pháp **khi ghi**; khi truy vấn bằng InfluxQL, Flux hoặc SQL, phải dùng literal boolean theo **ngôn ngữ query**, không giả định mọi dạng viết tắt đều được các parser query chấp nhận.

### 5.2. Bốn literal nhìn gần nhau nhưng khác loại

```text
# String "true":
flags,name=x value="true"

# Boolean true:
flags,name=x value=true

# Float một:
flags,name=x value=1

# Signed integer một:
flags,name=x value=1i
```

Không ghi các dòng này vào cùng field `value` của cùng schema; đây chỉ là ví dụ so sánh. Với chỉ số boolean như `machine_running`, gửi `running=true`. Không dùng `running="true"` nếu query muốn filter boolean; không dùng `running=1` khi schema/động cơ cảnh báo kỳ vọng boolean.

### 5.3. Boolean không đồng nghĩa dữ liệu bị thiếu

Một thiết bị báo `healthy=false` khác với thiết bị **không gửi field `healthy`**. Nếu phải cảnh báo tình trạng máy ngừng phát dữ liệu, cần phân biệt:

- `false`: đã có phép đo/cờ khẳng định điều kiện sai.
- **Không có point/field:** chưa có dữ liệu để kết luận, không phải false.
- **Dữ liệu trễ:** có thể chưa xuất hiện tại khoảng thời gian query hiện tại.

Không tự biến các giá trị null/unknown của payload nguồn thành boolean false nếu chúng biểu thị “chưa rõ”. Hãy có quy tắc riêng cho missing data, quality flag hoặc báo lỗi parser, phù hợp logic cảnh báo.

## 6. Float64: giá trị số mặc định khi không có hậu tố

InfluxDB dùng giá trị **IEEE-754 binary64** cho field float. Nếu một numeric literal không có hậu tố `i`/`u`, nó được hiểu là float.

```text
environment,site=hn temperature_c=28.5 1735689600000000000
environment,site=hn temperature_c=-3.25 1735689660000000000
science,lab=a measurement=6.022e23 1735689600000000000
science,lab=a ratio=-7.5e-3 1735689660000000000
sample,source=test value=42 1735689600000000000
```

`42` trong `value=42` là float, **không phải int64**; `42i` mới là int64. Có thể dùng `42.0` để mục đích hiển thị rõ hơn, nhưng cùng loại float64.

### 6.1. Binary64 không biểu diễn chính xác mọi số thập phân

`temperature_c=0.1` là giá trị float64 gần đúng với số thập phân 0,1. Với hiển thị nhiệt độ, điều này thường chấp nhận được. Với tiền hoặc phép đối soát chính xác, không giả định float64 lưu chính xác mọi chữ số thập phân; cân nhắc lưu **giá trị nguyên đã scale**, ví dụ `amount_cents=12345i` thay cho `amount=123.45`, nếu phù hợp quy tắc nghiệp vụ.

### 6.2. Ngưỡng 2^53 và mất chính xác với integer được chuyển thành float

IEEE-754 float64 biểu diễn chính xác các số nguyên tới **2^53 = 9.007.199.254.740.992**. Không phải mọi số nguyên **lớn hơn ngưỡng đó** đều biểu diễn chính xác.

```text
# Ý nghĩa: đây là số thực; KHÔNG giữ chính xác mọi integer lớn
counters,host=a packets=9007199254740993

# Trên 2.x/3.x: signed integer, giữ nguyên giá trị trong dải int64
counters,host=a packets=9007199254740993i

# Trên 2.x/3.x: unsigned integer, cũng giữ nguyên giá trị trong dải uint64
counters,host=a packets_u=9007199254740993u
```

Dòng đầu là **float**, nên có thể bị làm tròn khi ghi, đọc hoặc tính toán. Lưu `i`/`u` giúp giữ nguyên giá trị nguyên theo khả năng kiểu lưu trữ; tuy vậy, một số hàm tổng hợp/query hay công cụ client có thể chuyển thành float hoặc JSON number rồi lại mất chính xác. Đối với ID hoặc số đếm rất lớn, kiểm tra **toàn bộ đường dữ liệu** từ producer tới dashboard.

### 6.3. Không gửi NaN hoặc vô cực như một phép đo hợp lệ

Các field số nên là số hữu hạn. Không ghi `value=NaN`, `value=+Inf` hoặc `value=-Inf` với kỳ vọng thành giá trị float hợp lệ. Tại collector, đặt chính sách rõ ràng: bỏ field đó, gắn quality flag, đưa sự kiện lỗi vào đường riêng hoặc dùng quy tắc bù đã được thẩm định. Không tự thay số đo hỏng bằng `0` vì 0 có thể là một phép đo thật và ảnh hưởng average/alert.

## 7. Signed integer (int64): hậu tố `i` là bắt buộc

Field integer có dấu lưu trong **64 bit** trên các phiên bản được tài liệu line protocol xác nhận. Dải giá trị:

```text
-9223372036854775808i ... 9223372036854775807i
```

Ví dụ hợp lệ:

```text
meter,device_id=m07 delta_count=-7i 1735689600000000000
meter,device_id=m07 delta_count=0i 1735689660000000000
meter,device_id=m07 delta_count=12i 1735689720000000000
counter,device_id=m07 samples=9223372036854775807i 1735689600000000000
```

Nếu `12` không có `i`, đó là **float64**. Nếu `"12i"` có nháy kép, đó là **string** chứa ký tự `12i`. Nếu `12.0i`, đây không phải integer literal chuẩn vì phần trước hậu tố `i` phải là **số nguyên**.

Ví dụ sai hoặc vượt ngưỡng:

```text
# SAI: vượt max signed int64
counter count=9223372036854775808i

# SAI: cú pháp integer với phần thập phân
counter count=12.0i

# SAI so với ý đồ int64: chuỗi chứa "12"
counter count="12"
```

Chọn int64 cho bộ đếm, số lượng mẫu, delta âm/dương và các đại lượng nguyên có thể mang dấu. Đối với counter chỉ tăng, unsigned có thể phù hợp hơn nhưng không phải lúc nào cũng được sản phẩm/SDK cũ hỗ trợ. Nếu cần nhận số âm (ví dụ số lần hiệu chỉnh hoặc chênh lệch tồn kho), **không** dùng uint64.

### 7.1. Overflow ở phía ứng dụng trước khi gửi

Một số SDK và ngôn ngữ dùng kiểu nguyên 32-bit hoặc chuyển số nguyên thành float64 mặc định. Nếu dữ liệu gốc đã mất chính xác hoặc tràn trước khi sinh line protocol, thêm hậu tố `i` sau đó **không khôi phục được giá trị**. Cần dùng kiểu int64 đúng từ lúc đọc sensor/protocol, kiểm tra dải và chỉ sau đó serialize.

Ví dụ từ JSON qua JavaScript: một JSON number lớn có thể được parse thành `Number` và làm tròn ở bước đầu. Hãy dùng cơ chế parse số nguyên lớn từ chuỗi/BigInt hoặc serializer có hỗ trợ int64, rồi viết ra **literal thập phân có hậu tố `i`** theo schema đã định.

## 8. Unsigned integer (uint64): hậu tố `u`, không chứa số âm

Unsigned integer lưu số nguyên **không dấu 64 bit**, dải:

```text
0u ... 18446744073709551615u
```

Cú pháp được tài liệu chính thức xác nhận cho **InfluxDB 2.x và InfluxDB 3 Core**:

```text
network,interface=eth0 bytes_rx=0u 1735689600000000000
network,interface=eth0 bytes_rx=1024u 1735689660000000000
network,interface=eth0 bytes_rx=18446744073709551615u 1735689720000000000
```

- `0u` là uint64 bằng 0, khác `0i` (signed) và `0` (float).
- `1024u` là uint64 bằng 1.024; phần `u` không được đặt trong nháy kép.
- `18446744073709551615u` là giá trị **lớn nhất** trong dải uint64; cần hệ thống client giữ nguyên số này. Không nên dùng giá trị biên làm phép cộng/aggregate khi chưa hiểu khả năng overflow.
- `-1u` **không hợp lệ** vì unsigned không nhận số âm.
- `18446744073709551616u` **vượt dải** uint64.
- `1.0u` không phải literal uint64 chuẩn; phải dùng số nguyên trước `u`.

### 8.1. Đúng kiểu không đồng nghĩa phép tính nào cũng đúng

`bytes_rx` là bộ đếm byte tích lũy. Để tính tốc độ byte/giây, cần **hiệu giữa các mẫu theo thời gian**, xử lý reset counter, rollover và điểm gửi thiếu/trễ; không lấy `SUM(bytes_rx)` của tất cả snapshot rồi gọi là tổng lưu lượng. Unsigned hợp lý cho bộ đếm không âm, nhưng cách tính rate vẫn cần thiết kế.

### 8.2. Phạm vi hỗ trợ theo phiên bản: không áp `u` vào mọi bản 1.x

Tài liệu InfluxDB OSS 1.x tại [Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) chỉ liệt kê các kiểu float, signed integer, string, boolean; tài liệu FAQ 1.x cũng định nghĩa integer là **signed int64**. Vì thế:

- Dùng `i` với số nguyên không vượt signed int64 trong pipeline tương thích **1.x/2.x/3.x**.
- Dùng `u` cho uint64 khi đã xác nhận **2.x hoặc 3.x** và client/parser hỗ trợ.
- Nếu giá trị cần vượt `9223372036854775807` nhưng vẫn tương thích 1.x, không đơn giản bỏ `u` để thành float (mất chính xác). Cần thay thiết kế: đưa giá trị dạng string, chia thành các phần có quy tắc rõ, hoặc dùng kho/engine phù hợp, đồng thời kiểm thử ứng dụng truy vấn.
- Trong Telegraf/SDK, plugin **có thể** tự chuyển integer sang float hoặc chỉ hỗ trợ kiểu nhất định; kiểm tra phiên bản parser/output trước khi triển khai data path.

Đừng coi việc documentation của v2/3 hỗ trợ uint64 là bảo đảm mọi phần mềm xuất dữ liệu cũ đều hiểu `u`.

## 9. Chuỗi escape: khác nhau giữa tên/key/tag và field string

Nhiều lỗi bị chẩn đoán là “sai type” thực ra đến từ cách parser tách dấu cách hoặc dấu phẩy. Đặt đúng kiểu phải đi cùng escaping chuẩn.

| Vị trí trong line protocol | Ký tự cần escape phổ biến | Ví dụ |
|---|---|---|
| Measurement/table name | Dấu cách, dấu phẩy | `room\ temp value=1.0` |
| Tag key | Dấu cách, dấu phẩy, dấu bằng | `tag\ name=hn` |
| Tag value | Dấu cách, dấu phẩy, dấu bằng | `site=ho\ chi\ minh` |
| Field key | Dấu cách, dấu phẩy, dấu bằng | `field\ name=2i` |
| **String field value** | Nháy kép bên trong `"..."`, dấu gạch chéo ngược | `note="value \"quoted\""` |
| Timestamp | Không dùng nháy kép hoặc escape | `1735689600000000000` |

Ví dụ đầy đủ:

```text
device\ status,site=ho\ chi\ minh,device\ id=d07 message="voltage \"high\", check again",active=false,voltage_v=241.5,alarms=2i 1735689600000000000
```

Ở đây:

- `device\ status` là tên measurement/table với dấu cách.
- `site=ho\ chi\ minh` và `device\ id=d07` minh họa escape ở tag; trong schema thật nên dùng key dễ đọc như `device_id`.
- `message="voltage \"high\", check again"` là **một field string** chứa dấu phẩy và nháy kép.
- `active=false` là boolean; `voltage_v=241.5` là float; `alarms=2i` là signed integer.

**Không sử dụng nháy kép để bao timestamp**. Không đặt dấu cách giữa các field trong một field set, ví dụ `a=1i, b=2i` có thể bị parser hiểu phần sau dấu cách là timestamp. Đúng là `a=1i,b=2i`.

### 9.1. Dữ liệu text nhiều dòng

Line protocol dùng ký tự LF `\n` để phân tách các point. Không nhét **newline vật lý** vào một field string và kỳ vọng parser coi nó là một giá trị đơn. Nếu ứng dụng muốn lưu văn bản nhiều dòng, phải có quy tắc chuyển đổi hoặc hệ thống lưu log phù hợp; nhiều cách serialize chuỗi chứa `\n` trong ngôn ngữ lập trình không đồng nghĩa API line protocol cho phép newline trong một field.

### 9.2. Unicode và emoji

String field value có thể chứa UTF-8. Ví dụ:

```text
events,site=hn note="Đã hiệu chuẩn ✅",success=true 1735689600000000000
```

Không cần chuyển mọi ký tự Unicode thành ASCII nếu pipeline và HTTP payload đã thống nhất UTF-8. Cần kiểm tra giới hạn kích thước field string/line theo **sản phẩm**: tài liệu v1/v2 mô tả giới hạn string khác chi tiết của v3; tài liệu 3 Core công bố field string tới **1 MB**, còn tên table/tag/field key tới **64 KB**. Đừng áp con số 1 MB của 3 Core như bảo đảm chung cho InfluxDB 1.x/2.x.

## 10. Xung đột kiểu: lỗi có thể xuất hiện sau hàng triệu point

Giả sử nguồn telemetry ghi:

```text
temperature,site=hn value=28.5 1735689600000000000
temperature,site=hn value="sensor offline" 1735689660000000000
```

Producer đã dùng cùng **field key `value`** để lưu vừa float vừa string. Khi ghi đến database, có thể phát sinh **field type conflict**.

### 10.1. InfluxDB 1.x/2.x TSM

Trong 1.x/2.x dùng TSM, một field key của measurement phải có kiểu **nhất quán trong cùng shard**. Tài liệu nêu có thể xuất hiện khác kiểu **giữa các shard**, nhưng không nên tận dụng điều đó để thay đổi schema vì query qua các shard dễ phát sinh kết quả khó đoán hoặc lỗi chuyển kiểu. Tại một shard, ví dụ ghi float rồi string thường bị từ chối, và server nêu rõ field type conflict.

Sửa đúng nguyên nhân:

```text
# Field temperature_c luôn là float; status_text là field chuỗi riêng
temperature,site=hn temperature_c=28.5,status_text="normal" 1735689600000000000
temperature,site=hn status_text="sensor offline",sensor_ok=false 1735689660000000000
```

Point thứ hai bỏ `temperature_c` vì không có số đo hợp lệ. Không thay `temperature_c` thành string `"N/A"` hoặc đặt giá trị 0 làm đại diện cho lỗi nếu 0 có ý nghĩa đo thật.

### 10.2. InfluxDB 3 Core: schema cột theo table

InfluxDB 3 biểu diễn các field như cột có kiểu trong table. Khi field `temperature_c` đã được ghi như float, đổi sang chuỗi ở các dòng sau là **xung đột schema/type**. Không dựa vào ranh giới shard kiểu TSM để “đổi kiểu theo thời gian” ở 3.x.

Nếu thật sự thay đổi nghĩa hoặc kiểu, đặt tên field khác có version/đơn vị rõ, ví dụ `sensor_value_text` và `temperature_c`; hoặc tạo table có schema mới và quy trình migration đã lên kế hoạch. Cùng tên field trên các producer phải có hợp đồng kiểu thống nhất.

### 10.3. Vì sao `i`, `u` và float không thay thế nhau?

```text
# Kiểu được quyết định lúc parse; đây là 3 field key riêng biệt:
metrics,source=lab count_signed=7i,count_unsigned=7u,count_float=7 1735689600000000000
```

Nếu producer A ghi `count_signed=7i` nhưng producer B sau khi cập nhật thư viện lại gửi `count_signed=7`, dữ liệu có thể bị từ chối. Để không tạo sự cố thầm lặng, cần test serialize output ở pipeline CI và theo dõi tỷ lệ write errors.

## 11. Thực hành: một bộ dữ liệu chứa đủ năm kiểu (InfluxDB 2.x)

Bài lab này dành cho **InfluxDB OSS 2.x**, đã tạo organization `lab-org` và bucket `typed_lab`, có token write/read phù hợp. Cú pháp đủ năm kiểu được xác nhận theo tài liệu line protocol 2.x.

### 11.1. Dữ liệu mẫu

```text
device_metrics,site=hn,device_id=d07 state="running",healthy=true,temperature_c=27.5,cycle_count=12i,bytes_rx=150u 1735689600000000000
device_metrics,site=hn,device_id=d07 state="stopped",healthy=false,temperature_c=28.0,cycle_count=13i,bytes_rx=200u 1735689660000000000
```

Hai point cùng measurement/tag set nhưng **khác timestamp** nên có thể cùng tồn tại; năm field giữ nguyên kiểu ở cả hai lần ghi. Dấu `u` có ý nghĩa uint64 trong InfluxDB 2.x. Ngày dữ liệu cố định ở **2025-01-01**, do đó query phải dùng khoảng thời gian chứa ngày đó.

**Điều kiện chạy lab với timestamp cố định:** bucket `typed_lab` cần retention đủ dài để giữ dữ liệu từ ngày 2025-01-01 (chẳng hạn không hết hạn trong môi trường thử nghiệm), và server cần cho phép backfill điểm cũ. Với bucket chỉ giữ 7 hoặc 14 ngày, hãy thay cả hai timestamp bằng thời điểm mới trong khoảng retention và sửa `range()` ở các truy vấn tương ứng. Tránh quy lỗi không thấy dữ liệu cho cú pháp field khi dữ liệu thực ra đã hết hạn.

### 11.2. Ghi qua API v2

Trên máy có Bash và `curl`, chuẩn bị một token có quyền ghi vào `typed_lab`. Câu lệnh dùng `--data-binary` để giữ nguyên nội dung các dòng:

```bash
# Token được nạp từ secret manager / biến môi trường, không in vào log.
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  "http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=typed_lab&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary $'device_metrics,site=hn,device_id=d07 state="running",healthy=true,temperature_c=27.5,cycle_count=12i,bytes_rx=150u 1735689600000000000\ndevice_metrics,site=hn,device_id=d07 state="stopped",healthy=false,temperature_c=28.0,cycle_count=13i,bytes_rx=200u 1735689660000000000'
```

Bash `$'...\n...'` tạo một LF thật giữa hai point; đây là **cú pháp Bash**, không chạy nguyên văn trên PowerShell. Trong script đa nền tảng, nên tạo payload UTF-8 dạng byte bằng SDK hoặc file dữ liệu đã xác minh rồi POST, tránh escaping nhiều tầng. HTTP 204 thường thể hiện thành công; HTTP 400 thường liên quan line protocol/kiểu dữ liệu; 401/403 liên quan token/org/bucket.

### 11.3. Xác minh field type trong Flux

Flux trên **InfluxDB 2.x** biểu diễn mỗi field trong `_field` và giá trị của nó trong `_value`. Sử dụng query:

```flux
import "types"

from(bucket: "typed_lab")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:02:00Z)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and r.device_id == "d07"
  )
  |> map(fn: (r) => ({r with value_type: types.isType(
    v: r._value,
    type: "string"
  )}))
```

Query trên chỉ minh họa kiểm tra **field string** bằng `types.isType` (cột `value_type` là boolean). Để kiểm tra từng kiểu, thay `type: "string"` bằng một type hỗ trợ khác theo [Flux type functions](https://docs.influxdata.com/flux/v0/stdlib/types/istype/). Không coi việc `_value` được render thành `12` trong bảng kết quả là bằng chứng int64 hay uint64: cần xem metadata datatype của kết quả (annotated CSV hoặc công cụ query), nơi signed integer và unsigned integer có kiểu khác nhau, thường là `long` và `unsignedLong`.

Ví dụ kiểm tra riêng các trường quan trọng:

```flux
from(bucket: "typed_lab")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:02:00Z)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and
    (r._field == "cycle_count" or r._field == "bytes_rx")
  )
  |> keep(columns: ["_time", "_field", "_value", "device_id"])
```

Kỳ vọng các field có `cycle_count` lần lượt 12 và 13 (signed integer); `bytes_rx` lần lượt 150 và 200 (unsigned integer). Nếu client hiển thị type khác, kiểm tra parser, cấu hình collector và metadata kết quả.

### 11.4. Kiểm tra nhanh bằng các query riêng cho 1.x/3.x

**InfluxDB 1.x:** chỉ dùng các field string, boolean, float, signed int64 trong ví dụ tương thích, **bỏ field uint64** nếu bản 1.x không hỗ trợ. Xem field key/type:

```sql
-- InfluxQL 1.x, trong database chứa measurement device_metrics
SHOW FIELD KEYS FROM "device_metrics";
SELECT "state", "healthy", "temperature_c", "cycle_count"
FROM "device_metrics"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:02:00Z';
```

**InfluxDB 3 Core:** sau khi ghi cùng line protocol vào table `device_metrics` bằng API/CLI **3.x** với database phù hợp, kiểm tra bằng SQL:

```sql
SELECT time, site, device_id,
       state, healthy, temperature_c, cycle_count, bytes_rx
FROM device_metrics
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:02:00Z'
ORDER BY time;
```

Ở InfluxDB 3, `state`, `healthy`, `temperature_c`, `cycle_count` và `bytes_rx` là những **cột có kiểu**. Dùng các API/schema metadata thích hợp của engine để kiểm tra type khi cần, thay vì suy kiểu từ hình thức hiển thị của UI. Không chạy Flux của 2.x trên 3 Core.

## 12. Bảng nhận diện lỗi: trước khi gửi và khi server từ chối

| Payload | Kỳ vọng ban đầu | Thực tế / vấn đề | Cách sửa |
|---|---|---|---|
| `value=42` | Int64 | **Float64** mặc định | `value=42i` |
| `value="42"` | Số 42 | **String** `42` | Bỏ nháy; dùng `42i` hoặc `42.0` đúng schema |
| `value=42u` | Int64 | **Uint64** ở 2.x/3.x | `42i` nếu cần signed |
| `value=-1u` | Uint64 | **Sai**, unsigned không âm | Dùng `-1i` nếu cần số âm |
| `value=1.5i` | Số nguyên | **Sai**, literal integer chứa phần thập phân | `1.5` (float) hoặc chuyển đổi ở nguồn |
| `value='ok'` | Field string | Nháy đơn không hợp lệ cho field string | `value="ok"` |
| `value=ok` | Field string | Unquoted text không hợp lệ | `value="ok"` |
| `value="true"` | Boolean | **String** | `value=true` |
| `value=1` | Boolean true | **Float64** | `value=true` |
| `value=TRUE` | String TRUE | **Boolean true** | `value="TRUE"` nếu muốn string |
| `value=18446744073709551616u` | UInt64 | Vượt giới hạn uint64 | Kiểm tra overflow tại nguồn |
| `msg="a "quoted" value"` | String có nháy | Dấu nháy nội bộ chưa escape | `msg="a \"quoted\" value"` |
| `site=ho chi minh` trong tag | Tag string | Dấu cách chia sai phần | `site=ho\ chi\ minh` |
| `a=1i, b=2i` trong field set | Hai fields | Dấu cách sai vị trí | `a=1i,b=2i` |
| `value=null` | NULL | Không phải literal field null hợp lệ | Bỏ field hoặc mô hình quality flag |
| `value=NaN` | Float | Không phải dữ liệu float hợp lệ để ingest | Xử lý lỗi ở collector |

**Lưu ý:** Một số input bị parser từ chối ngay; một số khác *được chấp nhận nhưng sai nghĩa* và chỉ lộ ra ở query hoặc lúc ghi mẫu tiếp theo. Ví dụ `"true"` là string hợp lệ nhưng sai kiểu nếu field được hợp đồng quy định là boolean.

### 12.1. Các nguồn lỗi khi chuyển đổi từ thiết bị, Telegraf hoặc SDK

- **JSON type khác InfluxDB type:** JSON có number/string/bool, nhưng không tự phân biệt float64, int64 và uint64 bằng hậu tố. SDK phải có mapping đúng.
- **Bộ đếm lớn trong JavaScript:** parsing qua `Number` có thể làm tròn trước khi stringify; cần serializer integer lớn phù hợp.
- **Telegraf parser/converter:** kiểm tra đầu ra thực sự là `42`, `42i` hay `42u`; cấu hình ép kiểu có thể đổi schema và gây write error.
- **Một field vừa đo vừa chứa thông báo lỗi:** `temperature_c=28.5` rồi `temperature_c="offline"` là anti-pattern. Tách thành `temperature_c` và `sensor_status`.
- **Đổi đơn vị hoặc độ chính xác:** cùng là float nhưng `temperature_c=30` và `temperature_f=30` có ý nghĩa khác; schema cần ghi đơn vị.
- **Rơi timestamp:** nếu không gửi timestamp, server dùng thời điểm nhận, có thể tạo sai lệch cho dữ liệu cảm biến gửi bù. Timestamp không thuộc field set, phải được kiểm soát riêng.

Đối với pipeline metrics/IoT, phải theo dõi tỷ lệ điểm bị từ chối, cảnh báo về type conflict và tỷ lệ thiếu dữ liệu. Đừng tự chuyển tất cả giá trị không parse được thành string: lỗi có thể biến mất ở ingest nhưng hủy khả năng tính toán của dashboard.

## 13. Quy trình thiết kế hợp đồng kiểu dữ liệu

Một hợp đồng field giúp producer, Telegraf, cơ sở dữ liệu và dashboard thống nhất cách diễn giải.

| Họ dữ liệu | Field | Kiểu line protocol | Quy tắc nghĩa |
|---|---|---|---|
| `environment` | `temperature_c` | Float: `28.5` | °C, giá trị đo liên tục |
| `environment` | `sensor_ok` | Boolean: `true` | Sensor đang báo trạng thái hợp lệ |
| `environment` | `note` | String: `"calibrated"` | Văn bản mô tả tùy chọn |
| `machine_metrics` | `cycle_count` | Signed int64: `42i` | Tổng chu kỳ hoặc delta, định nghĩa rõ |
| `network` | `bytes_rx` | Unsigned uint64: `1024u` trên 2.x/3.x | Counter không âm; xử lý reset/rollover |

Định nghĩa thêm **tag set** (`site`, `device_id`, `host`), **timestamp** (event-time UTC và precision), chính sách **missing/null** và **version** của schema. Khi cần đổi `cycle_count` từ int sang float hoặc thay đơn vị, đừng thay thầm field key: thiết kế kế hoạch migration và kiểm thử query có sẵn.

Quy trình triển khai:

1. Xác định engine InfluxDB 1.x, 2.x hay 3.x và tài liệu line protocol của **đúng sản phẩm**.
2. Đặt tên field diễn đạt đại lượng và đơn vị; chọn string/bool/float/int/uint theo ngữ nghĩa, không theo cách JSON hiển thị.
3. Viết dữ liệu mẫu bao phủ **0, âm, số lớn, unicode, chuỗi chứa nháy kép, missing value, sai kiểu**.
4. Kiểm tra payload **trước khi ghi**: escaping, dấu cách, hậu tố, dải giá trị, precision timestamp.
5. Ghi vào bucket/database thử nghiệm trên cùng phiên bản với production; xác minh datatype bằng query/schema metadata.
6. Cho phép Telegraf/SDK phát đều trong thử nghiệm; quan sát type conflicts, số field bị bỏ và độ chính xác của dashboard.
7. Chỉ chốt migration khi các phép tính và cảnh báo vẫn đúng qua thay đổi schema.

```mermaid
flowchart TD
    A["Đọc dữ liệu từ sensor / API / agent"] --> B{"Là một giá trị số cần tính toán?"}
    B -- "Không" --> C{"Cờ đúng/sai?"}
    C -- "Có" --> BO["Boolean: true hoặc false"]
    C -- "Không" --> ST["String: chuỗi trong nháy kép, escape phù hợp"]
    B -- "Có" --> D{"Bắt buộc là số nguyên chính xác?"}
    D -- "Không" --> FL["Float64: không có i/u"]
    D -- "Có" --> E{"Có giá trị âm?"}
    E -- "Có" --> SI["Signed int64: hậu tố i"]
    E -- "Không" --> F{"Engine 2.x/3.x và cần dải uint64?"}
    F -- "Có" --> UI["Unsigned uint64: hậu tố u"]
    F -- "Không" --> SI
    BO --> V["Kiểm tra dải, kiểu, escape và timestamp"]
    ST --> V
    FL --> V
    SI --> V
    UI --> V
    V --> W["Thử ghi và xác minh datatype trên engine đích"]
```

Sơ đồ là **quy trình ra quyết định**, không tự xử lý số nguyên vượt dải. Khi giá trị nguyên lớn hơn int64 nhưng engine không hỗ trợ uint64, phải chọn giải pháp có chủ đích thay vì ép sang int64 gây tràn hoặc float gây mất chính xác.

## 14. Bài tập tình huống có lời giải

### Bài 1 — Chọn literal đúng theo hợp đồng

Nguồn gửi:

```json
{
  "device_id": "m-12",
  "state": "alarm",
  "has_power": false,
  "temperature_c": 86.25,
  "failed_cycles": -2,
  "packets_received": "18446744073709551615"
}
```

Giả định ghi vào **InfluxDB 2.x** với measurement `machine_status`, tag `device_id`, và timestamp cố định `1735689600000000000`. `packets_received` là chuỗi JSON để giữ **độ chính xác của số nguyên lớn**, nhưng về nghiệp vụ là uint64.

**Lời giải:**

```text
machine_status,device_id=m-12 state="alarm",has_power=false,temperature_c=86.25,failed_cycles=-2i,packets_received=18446744073709551615u 1735689600000000000
```

- `state` là string (nháy kép).
- `has_power` là boolean (không nháy).
- `temperature_c` là float64.
- `failed_cycles` là signed int64 âm.
- `packets_received` là uint64 với hậu tố `u`, nằm đúng biên tối đa.

Nếu dùng **InfluxDB 1.x**, phải thiết kế lại cách lưu `packets_received` hoặc giới hạn nguồn theo int64 đã xác minh; không coi dòng có `u` là tương thích 1.x.

### Bài 2 — Chẩn đoán field type conflict

Một producer đang ghi:

```text
meter,device_id=x01 power_w=1200.0,requests=7i 1735689600000000000
```

Sau khi cập nhật, nó ghi:

```text
meter,device_id=x01 power_w="offline",requests=8 1735689660000000000
```

**Vấn đề:** `power_w` chuyển từ float sang string; `requests` chuyển từ signed int64 sang float64 do mất hậu tố `i`. Trong 1.x/2.x TSM, xung đột có thể xảy ra trong cùng shard; ở 3.x, xung đột cột/schema. Đây là **hai sai lệch kiểu**, không chỉ một.

**Lời giải:** sửa mapping để khi offline, bỏ `power_w` và dùng field riêng như `sensor_status="offline"`; giữ `requests=8i`. Không viết `power_w=0.0` trừ khi thật sự đo công suất 0 W.

```text
meter,device_id=x01 sensor_status="offline",requests=8i 1735689660000000000
```

### Bài 3 — Nhận diện năm kiểu bằng mắt

Cho field set:

```text
note="ready",fault=false,pressure_kpa=101.325,retries=3i,total_messages=100u
```

**Đáp án:** `note` là string; `fault` là boolean; `pressure_kpa` float64; `retries` signed int64; `total_messages` unsigned uint64. Giá trị `100u` chỉ dùng khi phiên bản hỗ trợ. Nếu muốn làm `total_messages` signed, dùng `100i` ngay từ đầu schema; không đổi tùy từng point.

### Bài 4 — Chuỗi chứa dấu phẩy và nháy kép

Ghi một thông điệp văn bản `Sensor "A", alarm` trong measurement `events`, tag `site=hn plant` và field `retries` = 2 (signed int64).

**Đáp án:**

```text
events,site=hn\ plant message="Sensor \"A\", alarm",retries=2i 1735689600000000000
```

Dấu cách trong **tag** cần escape; dấu nháy kép bên trong **field string** cần escape; dấu phẩy **bên trong chuỗi đã bao nháy** không phải dấu phân cách field.

### Câu hỏi tự kiểm tra

1. **`value=100` và `value=100i` khác nhau không?** Có: float64 và signed int64.
2. **`value="false"` có phải boolean không?** Không, đó là string.
3. **Boolean có thể dùng `TRUE` khi ghi không?** Có theo tài liệu 2.x/3.x; nên chuẩn hóa thành `true`.
4. **`-2u` có phải unsigned integer không?** Không, unsigned không chấp nhận số âm.
5. **Uint64 lớn nhất là bao nhiêu?** `18446744073709551615u`.
6. **Vì sao integer lớn viết như float dễ sai?** Binary64 không giữ chính xác tất cả số nguyên lớn hơn 2^53.
7. **Các tag có thể là boolean hoặc integer bằng hậu tố không?** Không; tag value được xem là chuỗi.
8. **Field string cần dấu nháy đơn hay kép?** Nháy kép và escape nháy kép bên trong.
9. **Có thể ghi `temperature_c=25.0` rồi `temperature_c="N/A"` vào cùng schema không?** Không nên, vì xung đột kiểu; dùng field khác để báo lỗi.
10. **Có thể dùng cùng ví dụ uint64 cho InfluxDB 1.x, 2.x và 3.x không?** Không giả định. Tài liệu 1.x chỉ mô tả signed integer; uint64 có tài liệu hỗ trợ cho 2.x/3.x.

## 15. Nguồn chính thức đối chiếu cú pháp và khác biệt phiên bản

- [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): float, signed int64, string, boolean; ký tự escape và lỗi type conflict.
- [InfluxDB OSS 1.x — FAQ: giới hạn signed int64](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB OSS 2.x — Line protocol syntax và năm kiểu field](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): hậu tố `i`/`u`, giới hạn uint64, giá trị boolean.
- [InfluxDB OSS 2.x — FAQ: viết signed/unsigned integer](https://docs.influxdata.com/influxdb/v2/reference/faq/): không có hậu tố số được parse là float.
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): table, kiểu dữ liệu, escaping và giới hạn string.
- [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/write-data/): cú pháp nhận dữ liệu và lựa chọn API write.
- [Flux — types.isType()](https://docs.influxdata.com/flux/v0/stdlib/types/istype/): kiểm tra kiểu trong query 2.x có hỗ trợ Flux.

**Ghi nhớ cốt lõi:** `"text"` là string; `true`/`false` là boolean; `12.5` hoặc `12` không hậu tố là float64; `12i` là signed int64; `12u` là unsigned uint64 **khi engine hỗ trợ**. Tag value luôn là chuỗi, timestamp là thành phần riêng. Giữ **cùng field key → cùng kiểu và ngữ nghĩa** từ sensor/Telegraf/SDK đến database giúp phép tính, cảnh báo và truy vấn thời gian hoạt động chính xác.
