# map(), toán tử số học và chuyển đổi kiểu

> **Chương:** Flux cơ bản (2.x). **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng dẫn biến đổi từng dòng dữ liệu Flux bằng hàm `map()`, thực hiện phép tính số học trên field và chuyển đổi kiểu dữ liệu đúng cách. Trọng tâm là cấu trúc record, cách giữ cột bằng `with`, tác động tới group key, khác biệt giữa `toFloat()` và `float()`, quy tắc tương thích kiểu số, và các lỗi thường gặp khi xử lý metrics trong InfluxDB OSS 2.x.

## 1. Mục tiêu và phạm vi

Trong một pipeline Flux, dữ liệu thường cần được chuẩn hóa hoặc tính thêm giá trị trước khi hiển thị, tổng hợp hay gửi sang hệ thống khác. Ví dụ:

- Đổi giá trị nhiệt độ từ Celsius sang Fahrenheit.
- Chuyển counter dạng string thành integer để tính toán.
- Tính phần trăm sử dụng CPU từ các giá trị idle/user/system.
- Tính tốc độ truyền dữ liệu từ byte sang KiB hoặc MiB.
- Chuẩn hóa trạng thái `0/1` thành boolean.
- Tạo cột mới nhưng vẫn giữ `_time`, tags và các cột gốc để đối chiếu.

Flux xử lý dữ liệu theo **stream of tables**. Mỗi table chứa các record; mỗi record là một hàng gồm các cột như `_time`, `_measurement`, `_field`, `_value` và tag columns. `map()` nhận từng record, áp dụng một hàm và trả về record mới. Các toán tử số học làm việc trên giá trị có kiểu tương thích; các hàm chuyển đổi giúp đưa dữ liệu về cùng kiểu trước khi tính.

Sau bài này, người học có thể:

1. Viết `map(fn: (r) => ...)` để thay đổi field, thêm cột và tạo giá trị dẫn xuất.
2. Phân biệt tạo record mới với cập nhật record bằng `with`.
3. Giải thích vì sao `map()` có thể làm mất cột hoặc thay đổi group key.
4. Dùng `+`, `-`, `*`, `/`, `^`, `%` đúng với kiểu số.
5. Chuyển đổi scalar bằng `float()`, `int()`, `uint()`, `bool()`, `string()`, `time()` và `duration()`.
6. Chọn `toFloat()`, `toInt()`, `toUInt()`, `toBool()`, `toString()` hoặc `toTime()` khi cần chuyển toàn bộ cột `_value`.
7. Kết hợp `filter()`, `pivot()` và `map()` để tính từ nhiều field cùng một record.
8. Xử lý null, giá trị không hợp lệ, chia cho 0 và mất chính xác khi chuyển kiểu.

**Phạm vi:** các ví dụ hướng tới Flux trong InfluxDB OSS 2.x. Bài tập trung vào `map()`, phép tính và chuyển đổi kiểu; không đi sâu vào aggregateWindow, join nhiều nguồn, task/alert hay thiết kế schema tổng thể.

## 2. Record, table và cột trong Flux

### 2.1. Một record là một hàng

Giả sử query đọc measurement `temperature`:

~~~flux
from(bucket: "iot")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and r._field == "celsius"
    )
~~~

Một record có thể có dạng:

| _time | _measurement | _field | _value | site | sensor |
| --- | --- | --- | ---: | --- | --- |
| 2026-12-07T05:00:00Z | temperature | celsius | 26.7 | hn-01 | th-07 |

Trong hàm `map()`, record này được truyền vào biến `r`:

- `r._time` là timestamp của hàng.
- `r._value` là giá trị phép đo.
- `r._field` là tên field được lưu theo dạng long/narrow.
- `r.site`, `r.sensor` là tag columns.
- `r._measurement` là measurement nguồn.

Tên cột được truy cập qua dấu chấm, ví dụ `r._value`. Tên cột cần tồn tại trong record đầu vào; nếu không, truy cập trực tiếp có thể gây lỗi.

### 2.2. Stream of tables và group key

`from()` thường trả nhiều table, mỗi table tương ứng một nhóm theo group key. Group key có thể chứa `_measurement`, `_field` và các tag. Các record cùng group key được xếp trong một table.

Ví dụ dữ liệu hai sensor có thể thành hai table:

| Table | site | sensor | _field |
| --- | --- | --- | --- |
| 1 | hn-01 | th-07 | celsius |
| 2 | hn-01 | th-08 | celsius |

`map()` chạy trên từng record của từng table. Nó không tự ghép hai table hoặc tìm record khác có cùng timestamp. Nếu cần thao tác trên nhiều field đang nằm ở các record khác nhau, cần đổi hình dạng dữ liệu, thường bằng `pivot()`, trước khi gọi `map()`.

## 3. map(): biến đổi từng record

### 3.1. Cú pháp cơ bản

`map()` nhận một hàm có tham số record và phải trả về một record:

~~~flux
data
    |> map(fn: (r) => ({r with _value: r._value * 2.0}))
~~~

Trong đó:

- `data` là stream table được truyền vào.
- `fn` là hàm được gọi cho từng record.
- `r` đại diện cho record hiện tại.
- `({r with ...})` tạo record mới dựa trên `r`, đồng thời cập nhật hoặc thêm thuộc tính.

Hàm `map()` không sửa dữ liệu đã lưu trong bucket. Nó tạo stream kết quả mới trong quá trình query. Muốn ghi kết quả đã biến đổi trở lại InfluxDB, cần thêm bước ghi phù hợp; chỉ xem kết quả query không làm thay đổi dữ liệu nguồn.

### 3.2. Thay đổi _value

Ví dụ nhân đôi từng giá trị:

~~~flux
from(bucket: "iot")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and r._field == "celsius"
    )
    |> toFloat()
    |> map(fn: (r) => ({r with _value: r._value * 2.0}))
~~~

Nếu `_value` là integer, biểu thức `r._value * 2.0` có thể gây lỗi do một toán hạng là integer và toán hạng còn lại là float. Pipeline dùng `toFloat()` trước để thống nhất kiểu. Ví dụ này minh họa phép biến đổi số, không phải công thức chuyển đổi nhiệt độ thực tế.

### 3.3. Thêm cột mới

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and r._field == "usage_idle"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        usage_busy: 100.0 - r._value
    }))
~~~

Kết quả giữ `_time`, `_measurement`, `_field`, `_value` và tags; đồng thời thêm cột `usage_busy`. Cột mới là kết quả tính trên mỗi record. Nếu `usage_idle` là 96.5, `usage_busy` là 3.5.

### 3.4. Đổi tên hoặc cập nhật một cột

Có thể dùng `with` để tạo thuộc tính mới từ cột cũ:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        _value: r._value,
        _field: "temperature_f"
    }))
~~~

Ví dụ thay `_field` thành tên mới. Vì `_field` thường thuộc group key, thay đổi nó có thể làm các record được regroup vào table khác. Đổi tên `_field` trong query không tự ghi đè field gốc trong InfluxDB.

### 3.5. Tạo record mới và nguy cơ mất cột

Nếu không dùng `with`, chỉ những cột được liệt kê trong record mới được giữ:

~~~flux
data
    |> map(fn: (r) => ({
        _time: r._time,
        host: r.host,
        scaled_value: r._value * 10.0
    }))
~~~

Record kết quả chỉ còn `_time`, `host` và `scaled_value`. Những cột như `_measurement`, `_field`, `_value`, `_start`, `_stop` hoặc tag khác bị loại nếu không được khai báo.

Đây là lỗi thường gặp khi viết `map()` để thêm một field nhưng vô tình làm mất tags hoặc metadata. Khi mục tiêu là cập nhật một phần record, ưu tiên:

~~~flux
map(fn: (r) => ({r with scaled_value: r._value * 10.0}))
~~~

### 3.6. Thay đổi group key

Các record kết quả được phân vào table dựa trên group key của stream. Nếu `map()` thay đổi giá trị của một cột group key, record có thể được chuyển sang table tương ứng với group key mới. Nếu record bỏ một cột group key, cột đó bị loại khỏi group key.

Ví dụ:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        site: "all-sites"
    }))
~~~

Nếu `site` là group key, các record trước đây thuộc từng site có thể được regroup về cùng giá trị `all-sites`. Điều này thay đổi cách dữ liệu được phân bảng cho các bước sau. Nếu muốn thay đổi group key có chủ đích, hãy kiểm tra kết quả bằng `keys()` hoặc `group()` và sắp xếp lại khi cần.

### 3.7. map() không phải filter()

`map()` biến đổi record và thường phát một record cho mỗi record đầu vào. `filter()` quyết định record có được giữ lại hay không:

~~~flux
data
    |> filter(fn: (r) => r._value >= 0.0)
    |> map(fn: (r) => ({r with _value: r._value / 100.0}))
~~~

Ở đây `filter()` loại các giá trị âm; `map()` chuẩn hóa các record còn lại. Không dùng `map()` thay cho filter bằng cách trả một record rỗng hoặc một giá trị giả.

## 4. Tính toán số học trong Flux

### 4.1. Các toán tử

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `+` | Cộng | `4.0 + 2.0` → `6.0` |
| `-` | Trừ | `4.0 - 2.0` → `2.0` |
| `*` | Nhân | `4.0 * 2.0` → `8.0` |
| `/` | Chia | `5.0 / 2.0` → `2.5` |
| `^` | Lũy thừa | `2.0 ^ 3.0` → `8.0` |
| `%` | Chia lấy dư | `10 % 3` → `1` |

Flux còn có toán tử so sánh (`==`, `!=`, `<`, `<=`, `>`, `>=`), logic (`and`, `or`, `not`) và toán tử nối chuỗi `+`. Phép toán số học yêu cầu hai toán hạng cùng kiểu số; không tự động ép `int` thành `float`.

### 4.2. Cùng kiểu số mới tính được

Ví dụ hợp lệ:

~~~flux
10 + 5
10.0 + 5.0
~~~

Ví dụ không tương thích kiểu:

~~~flux
// Không dùng int cộng float trực tiếp
10 + 5.0
~~~

Khi một field là integer và hằng số là float, chuyển đổi rõ ràng:

~~~flux
float(v: 10) + 5.0
~~~

Hoặc chuyển cột `_value` trước:

~~~flux
data
    |> toFloat()
    |> map(fn: (r) => ({r with _value: r._value + 5.0}))
~~~

### 4.3. Phép chia và đơn vị

Với tỷ lệ phần trăm, dùng float để giữ phần thập phân:

~~~flux
data
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 100.0
    }))
~~~

Nếu chia hai số integer, kết quả đi theo kiểu integer và không giữ phần thập phân như phép chia float. Khi tính rate, ratio hoặc percentage, chuyển các toán hạng sang float trước phép chia.

### 4.4. Chia cho 0

Chia integer cho 0 hoặc dùng modulo với divisor bằng 0 gây lỗi. Phép chia float cho 0 tuân theo quy tắc IEEE-754 và có thể tạo `+Inf` hoặc `-Inf`. Với metrics, giá trị vô cực thường không hữu ích cho dashboard/alert.

Lọc mẫu có mẫu số khác 0 trước khi tính:

~~~flux
data
    |> filter(fn: (r) => r.denominator != 0.0)
    |> map(fn: (r) => ({
        r with
        ratio: r.numerator / r.denominator
    }))
~~~

Nếu cột có thể null, kiểm tra `exists` trước khi so sánh hoặc tính. Không thay mẫu số 0 bằng một số tùy tiện nếu điều đó làm thay đổi ý nghĩa nghiệp vụ.

### 4.5. Thứ tự ưu tiên và ngoặc

Flux ưu tiên gọi hàm/member access trước, sau đó lũy thừa, nhân/chia/modulo, cộng/trừ, so sánh và logic. Dùng ngoặc để làm rõ công thức:

~~~flux
// Chuyển Celsius sang Fahrenheit
(r.temp_c * 9.0 / 5.0) + 32.0
~~~

Việc viết rõ ngoặc giúp người đọc kiểm tra công thức và giảm nhầm lẫn khi thêm điều kiện.

## 5. Chuyển đổi kiểu: scalar function và column function

Flux có hai nhóm hàm chuyển đổi cần phân biệt:

| Nhóm | Hàm tiêu biểu | Đầu vào | Phạm vi tác động |
| --- | --- | --- | --- |
| Scalar conversion | `float(v:)`, `int(v:)`, `uint(v:)`, `bool(v:)`, `string(v:)`, `time(v:)`, `duration(v:)` | Một giá trị | Chuyển một scalar trong biểu thức hoặc bên trong `map()` |
| Column conversion | `toFloat()`, `toInt()`, `toUInt()`, `toBool()`, `toString()`, `toTime()` | Stream table | Chuyển toàn bộ cột `_value` của các record |

Ví dụ: `float(v: r.temperature)` chuyển một thuộc tính của record; `toFloat()` chuyển cột `_value` trong stream. Dùng sai nhóm hàm là nguyên nhân phổ biến khiến query báo lỗi kiểu hoặc không đổi được cột mong muốn.

### 5.1. float(): chuyển sang số thực

`float(v:)` chuyển các kiểu cơ bản như string số, integer, unsigned integer và boolean sang float:

~~~flux
float(v: "26.7")     // 26.7
float(v: 12)         // 12.0
float(v: true)       // 1.0
float(v: false)      // 0.0
float(v: "1.2e+3")   // 1200.0
~~~

Chuỗi phải biểu diễn được số hoặc scientific notation. Chuỗi `"26.7 C"` không phải số hợp lệ và không thể chuyển trực tiếp bằng `float()`. Hãy parse/chuẩn hóa chuỗi ở nguồn hoặc xử lý hậu tố trước khi chuyển.

### 5.2. int(): chuyển sang số nguyên có dấu

`int(v:)` chuyển numeric string, bool, duration, time, float và uint sang integer:

~~~flux
int(v: "42")          // 42
int(v: true)          // 1
int(v: false)         // 0
int(v: 12.98)         // 12
int(v: -12.98)        // -12
int(v: 1m)            // 60000000000
~~~

Khi chuyển float, phần thập phân bị **cắt bỏ về phía 0**; đây không phải làm tròn gần nhất. Ví dụ `int(v: -12.98)` là `-12`, không phải `-13`. Nếu cần làm tròn, dùng hàm trong package `math`, ví dụ `math.round()`, rồi mới chuyển kiểu khi phù hợp.

`int` là integer có dấu 64-bit. Nếu dữ liệu có thể vượt phạm vi của signed 64-bit, cần chọn kiểu/biểu diễn khác.

### 5.3. uint(): chuyển sang số nguyên không dấu

`uint(v:)` chuyển giá trị sang unsigned integer. Phù hợp với counter, byte count hoặc sequence number luôn không âm:

~~~flux
uint(v: "42")        // 42
uint(v: 12.98)       // 12
uint(v: true)        // 1
~~~

**Cảnh báo:** chuyển số âm sang uint có thể tạo giá trị unsigned rất lớn do quy tắc biểu diễn số, không phải lỗi nghiệp vụ được tự động sửa. Ví dụ `uint(v: -1)` cho một giá trị gần giới hạn uint64. Không dùng uint cho nhiệt độ, độ lệch, balance có thể âm hoặc metric signed.

### 5.4. bool(): chuyển sang boolean

`bool(v:)` nhận boolean, string `"true"`/`"false"` và các giá trị số 0 hoặc 1:

~~~flux
bool(v: "true")   // true
bool(v: "false")  // false
bool(v: 1)        // true
bool(v: 0)        // false
bool(v: 1.0)      // true
bool(v: 0.0)      // false
~~~

Không coi mọi số khác 0 là true. Với counter có thể là 2, 5 hoặc 100, cần định nghĩa điều kiện nghiệp vụ rõ ràng, ví dụ `r.status_code == 200`, thay vì gọi `bool()` trực tiếp.

### 5.5. string(): chuyển sang chuỗi

`string(v:)` chuyển boolean, bytes, duration, float, int, uint và time sang string:

~~~flux
string(v: 42)                       // "42"
string(v: true)                     // "true"
string(v: 1m)                       // "1m"
string(v: now())                   // chuỗi timestamp hiện tại
~~~

String hữu ích cho nhãn hiển thị hoặc ghép chuỗi. Sau khi chuyển thành string, giá trị không còn phù hợp để tính số nếu chưa parse ngược.

### 5.6. time(): chuyển thành thời điểm

`time(v:)` chuyển chuỗi RFC3339 hoặc số integer/uint sang kiểu time. Số được hiểu là Unix epoch **nanoseconds**:

~~~flux
time(v: "2026-12-07T05:00:00Z")
time(v: 1796619600000000000)
~~~

Không truyền số giây hoặc millisecond vào `time()` rồi kỳ vọng Flux tự suy đoán đơn vị. Nếu nguồn đang lưu epoch seconds, nhân đúng hệ số để chuyển sang nanoseconds trước, hoặc parse chuỗi RFC3339 ở nguồn.

### 5.7. duration(): chuyển thành khoảng thời gian

`duration(v:)` chuyển chuỗi duration như `"1h30m"` hoặc số integer/uint (được hiểu là nanoseconds) sang kiểu duration:

~~~flux
duration(v: "1h30m")
duration(v: 1000000)  // 1ms
~~~

Flux không hỗ trợ cột kiểu duration trong table. Nếu cần đưa khoảng thời gian vào cột kết quả, chuyển thành string:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        elapsed_text: string(v: duration(v: r.elapsed_ns))
    }))
~~~

Ở đây `elapsed_ns` phải là integer/uint biểu diễn nanoseconds. Đừng ghi một duration scalar trực tiếp thành cột record; map chỉ hỗ trợ các kiểu cột như float, integer, unsigned integer, string, boolean và time.

## 6. Chuyển toàn bộ cột _value bằng các hàm to*

Các hàm `to*()` được thiết kế để chuyển cột `_value` trên toàn bộ stream:

| Hàm | Kiểu _value sau chuyển đổi | Ghi chú |
| --- | --- | --- |
| `toFloat()` | float | Nhận string số, bool, int, uint |
| `toInt()` | int | Float bị cắt phần thập phân; bool thành 0/1 |
| `toUInt()` | uint | Cẩn thận khi dữ liệu có số âm |
| `toBool()` | bool | Numeric chỉ chấp nhận 0/1; string true/false |
| `toString()` | string | Chuyển giá trị _value thành văn bản |
| `toTime()` | time | Numeric được hiểu là epoch nanoseconds |

Ví dụ chuyển `_value` từ integer sang float:

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "network" and r._field == "bytes_sent"
    )
    |> toFloat()
~~~

`toFloat()` chỉ tác động `_value`; nó không chuyển các cột khác như `bytes_recv`, `retry_count` hoặc `duration_ns`.

### 6.1. Chuyển một cột không phải _value

Nếu cần chuyển cột khác, dùng `map()` kết hợp scalar conversion:

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "jobs")
    |> map(fn: (r) => ({
        r with
        retry_count_int: int(v: r.retry_count),
        duration_seconds: float(v: r.duration_ns) / 1000000000.0
    }))
~~~

Ở đây `retry_count_int` và `duration_seconds` là cột mới; cột nguồn được giữ lại nhờ `with`. Nếu muốn thay chính cột cũ, dùng cùng tên thuộc tính ở phía trái:

~~~flux
map(fn: (r) => ({r with retry_count: int(v: r.retry_count)}))
~~~

### 6.2. Chuyển đổi trước hay sau map?

Chuyển đổi trước khi map nếu phần lớn phép tính đều cần cùng kiểu:

~~~flux
data
    |> toFloat()
    |> map(fn: (r) => ({r with _value: r._value * 1.1}))
~~~

Chuyển đổi bên trong map nếu chỉ một cột cần đổi kiểu:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        bytes_mib: float(v: r.bytes) / 1048576.0
    }))
~~~

Không chuyển cả `_value` sang float chỉ để xử lý một tag hoặc một field phụ nếu các bước sau cần giữ kiểu gốc.

## 7. map() với nhiều field: dùng pivot khi cần cùng một record

### 7.1. Dạng dữ liệu mặc định thường là narrow

InfluxDB thường trả mỗi field thành một record riêng:

| _time | _field | _value | host |
| --- | --- | ---: | --- |
| 05:00:00Z | usage_idle | 96.0 | app-01 |
| 05:00:00Z | usage_user | 3.0 | app-01 |
| 05:00:00Z | usage_system | 1.0 | app-01 |

Trong mỗi record, chỉ có một `_value`. Vì vậy không thể viết `r.usage_idle + r.usage_user` ngay sau `from()` nếu các field vẫn nằm ở các record riêng.

### 7.2. Pivot để đưa field thành cột

`pivot()` chuyển các giá trị `_field` thành cột, tạo record có nhiều field cùng timestamp/tag:

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_idle" or
         r._field == "usage_user" or
         r._field == "usage_system")
    )
    |> toFloat()
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

Sau pivot, mỗi hàng có thể chứa `usage_idle`, `usage_user` và `usage_system`, miễn là các field có dữ liệu ở cùng `_time` và group key. Khi đó `map()` có thể tính từ nhiều cột trong cùng record.

### 7.3. Tính tổng CPU busy từ nhiều field

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_idle" or
         r._field == "usage_user" or
         r._field == "usage_system")
    )
    |> toFloat()
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> filter(fn: (r) =>
        exists r.usage_idle and
        exists r.usage_user and
        exists r.usage_system
    )
    |> map(fn: (r) => ({
        r with
        usage_busy: r.usage_user + r.usage_system,
        usage_check: 100.0 - r.usage_idle
    }))
~~~

`usage_busy` cộng hai field busy; `usage_check` tính phần bù từ idle. Hai kết quả có thể được so sánh để phát hiện sai lệch do dữ liệu thiếu hoặc semantics của plugin. Bộ lọc `exists` bảo đảm các cột cần thiết có giá trị trước khi tính.

### 7.4. Vì sao pivot không phải luôn cần thiết?

- Nếu chỉ tính từ `_value` của từng record, dùng `map()` trực tiếp.
- Nếu tính từ nhiều field đang nằm ở các record riêng, dùng `pivot()` trước.
- Pivot có thể tăng độ rộng bảng và chi phí bộ nhớ; chỉ chọn field cần thiết và time range phù hợp.
- Các field không có cùng timestamp/tag group có thể tạo giá trị null sau pivot; kiểm tra `exists` trước khi tính.

## 8. Null, chuỗi không hợp lệ và dữ liệu bất thường

### 8.1. Null khác chuỗi rỗng

Null biểu thị giá trị thiếu hoặc chưa biết; chuỗi rỗng `""` vẫn là một string hợp lệ. Dùng `exists` để kiểm tra cột:

~~~flux
data
    |> filter(fn: (r) => exists r._value)
~~~

Với record sau pivot:

~~~flux
data
    |> filter(fn: (r) =>
        exists r.numerator and exists r.denominator
    )
~~~

Nếu không kiểm tra null, truy cập hoặc tính toán trên cột thiếu có thể gây lỗi hoặc tạo kết quả không như mong đợi.

### 8.2. Chuỗi không chuyển được thành số

Ví dụ `float(v: "unknown")` không thể tạo float. Đừng giả định hàm chuyển đổi sẽ tự đổi chuỗi sai thành 0. Hãy:

1. Chuẩn hóa dữ liệu ngay tại producer/parser.
2. Lọc giá trị hợp lệ trước khi chuyển đổi nếu có thể nhận diện bằng schema.
3. Đưa dữ liệu lỗi vào nhánh điều tra riêng thay vì âm thầm thay bằng 0.

Với string số có định dạng ổn định, có thể chuyển bằng `float()` hoặc `int()`. Nếu string chứa đơn vị như `"26.7C"`, cần loại phần hậu tố bằng logic chuỗi trước; không parse bằng cách đoán.

### 8.3. Tránh mất độ chính xác

| Chuyển đổi | Hệ quả cần biết |
| --- | --- |
| float → int | Cắt phần thập phân về phía 0 |
| float → uint | Cắt phần thập phân; số âm trở thành unsigned rất lớn |
| int lớn → float | Có thể mất độ chính xác với số nguyên rất lớn |
| seconds → time | Sai đơn vị vì `time()` hiểu số là nanoseconds |
| duration → int | Trả số nanoseconds |
| duration → string | Giữ cách biểu diễn khoảng thời gian dễ đọc |

Đối với byte counter, request count hoặc sequence lớn, giữ integer/uint nếu không cần phép tính thập phân. Đối với ratio, rate hoặc phần trăm, chuyển sang float khi cần giữ phần lẻ.

### 8.4. Làm tròn có chủ đích

`int()` cắt phần thập phân, không làm tròn. Nếu cần làm tròn số float tới số nguyên gần nhất:

~~~flux
import "math"

data
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        rounded_value: math.round(x: r._value)
    }))
~~~

Nếu cần số chữ số thập phân cố định, dùng hàm làm tròn phù hợp trong package `math` hoặc tính theo hệ số, nhưng phải xét sai số floating-point. Không dùng `int()` thay cho round nếu quy tắc nghiệp vụ yêu cầu làm tròn.

## 9. Ví dụ thực tế: chuẩn hóa metrics cảm biến

Giả sử bucket `factory` chứa measurement `environment` với các field:

- `temperature_c`: số đo Celsius.
- `humidity_pct`: phần trăm độ ẩm.
- `battery_mv`: điện áp pin dạng integer millivolt.
- `sensor_ok`: trạng thái boolean hoặc integer 0/1.

### 9.1. Chuyển Celsius sang Fahrenheit

~~~flux
from(bucket: "factory")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: (r._value * 9.0 / 5.0) + 32.0,
        _field: "temperature_f"
    }))
~~~

Query lọc đúng một field trước khi đổi kiểu, nên toàn bộ `_value` trong stream có kiểu số nhất quán. `_field` được đổi thành `temperature_f` để biểu thị đơn vị mới trong kết quả query. Đây vẫn là stream kết quả; không làm thay đổi field Celsius đã lưu.

### 9.2. Chuyển millivolt sang volt

~~~flux
from(bucket: "factory")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "battery_mv"
    )
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        _value: r._value / 1000.0,
        _field: "battery_v"
    }))
~~~

`toFloat()` bảo đảm phép chia giữ phần thập phân. Nếu giữ integer và chuyển sang volt, các phần nhỏ hơn một volt có thể bị mất tùy cách thực hiện phép toán.

### 9.3. Chuẩn hóa cột phụ không phải _value

Nếu dữ liệu đã được pivot hoặc đến từ một bảng wide có các cột `battery_mv` và `retry_count`, dùng scalar conversion trong `map()`:

~~~flux
wideData
    |> map(fn: (r) => ({
        r with
        battery_v: float(v: r.battery_mv) / 1000.0,
        retry_count_int: int(v: r.retry_count)
    }))
~~~

`battery_v` và `retry_count_int` là cột mới; các cột đầu vào vẫn được giữ nhờ `with`. Nếu cột `retry_count` đã là integer, không cần chuyển đổi thêm.

### 9.4. Chuẩn hóa trạng thái thành boolean

Nếu `sensor_ok` là integer chỉ nhận 0 hoặc 1:

~~~flux
wideData
    |> map(fn: (r) => ({
        r with
        is_healthy: bool(v: r.sensor_ok)
    }))
~~~

Nếu nguồn có thể gửi 2 hoặc 3, không dùng `bool()` trực tiếp. Thay bằng điều kiện nghiệp vụ, ví dụ `r.sensor_ok == 1`, hoặc ánh xạ enum rõ ràng.

## 10. Chuỗi và toán tử cộng

Trong Flux, toán tử `+` có thể nối hai string:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        sensor_label: r.site + "/" + r.sensor
    }))
~~~

Ví dụ tạo nhãn `hn-01/th-07` từ hai tag. Hai toán hạng phải là string; nếu cột không phải string, chuyển rõ ràng:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        label: r.host + "-" + string(v: r.port)
    }))
~~~

Không dùng `+` để nối string với số trực tiếp. Chuyển số sang string bằng `string(v:)` trước khi ghép.

## 11. Lab: map(), arithmetic và type conversion

Lab dùng package `sampledata` để tạo dữ liệu mẫu, không cần bucket hoặc token thật.

### Bước 1. Thêm cột và giữ record gốc

~~~flux
import "sampledata"

sampledata.int()
    |> map(fn: (r) => ({
        r with
        doubled: r._value * 2,
        squared: r._value * r._value
    }))
~~~

Kết quả giữ `_time`, `_value`, tag và thêm `doubled`, `squared`. Kiểm tra hai tag group vẫn được tách riêng.

### Bước 2. Quan sát map làm mất cột

~~~flux
import "sampledata"

sampledata.int()
    |> map(fn: (r) => ({
        _time: r._time,
        result: r._value * 2
    }))
~~~

Kết quả chỉ giữ `_time` và `result`. Tag và `_value` bị bỏ vì record mới không liệt kê chúng. So sánh với bước 1 để thấy tác dụng của `with`.

### Bước 3. Chuyển float thành int

~~~flux
import "sampledata"

sampledata.float()
    |> toInt()
~~~

Quan sát các giá trị như `10.92` thành `10` và `-3.75` thành `-3`. Phép chuyển cắt phần thập phân về phía 0.

### Bước 4. Chuyển int thành float rồi chia

~~~flux
import "sampledata"

sampledata.int()
    |> toFloat()
    |> map(fn: (r) => ({
        r with
        half_value: r._value / 2.0
    }))
~~~

Kiểm tra giá trị như 7 thành 3.5. Nếu bỏ `toFloat()`, kiểu integer và float literal không tương thích.

### Bước 5. Chuyển một cột khác _value

Tạo một stream wide đơn giản:

~~~flux
import "array"

array.from(rows: [
    {host: "app-01", retry_text: "3", port: 8086},
    {host: "app-02", retry_text: "12", port: 8087},
])
    |> map(fn: (r) => ({
        r with
        retry_count: int(v: r.retry_text),
        endpoint: r.host + ":" + string(v: r.port)
    }))
~~~

Kết quả giữ `host`, `retry_text`, `port` và thêm `retry_count`, `endpoint`. Ví dụ cho thấy `int()` và `string()` xử lý từng cột cụ thể trong record, không cần đổi `_value`.

### Bước 6. Thử dữ liệu không hợp lệ

Thay một `retry_text` thành `"many"` rồi chạy lại bước 5. Hàm `int()` không thể parse chuỗi này thành số. Ghi nhận lỗi và khôi phục dữ liệu hợp lệ; không tự coi chuỗi sai là 0.

### Tiêu chí hoàn thành lab

- Tạo được hai cột số dẫn xuất bằng `map()`.
- Giải thích được vì sao record không dùng `with` làm mất cột.
- Chuyển được `_value` bằng `toInt()`/`toFloat()`.
- Chuyển được cột khác `_value` bằng scalar conversion trong `map()`.
- Nhận diện được lỗi khi chuỗi không phải số.

## 12. Chẩn đoán lỗi theo dấu hiệu

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `map()` báo thiếu cột | Record không có thuộc tính đang truy cập | Kiểm tra schema đầu vào, filter đúng measurement/field, dùng `exists` |
| Kết quả mất tag hoặc metadata | Record mới không giữ các cột ngoài danh sách | Dùng `{r with ...}` hoặc liệt kê đầy đủ cột cần giữ |
| Lỗi type khi cộng/nhân | Một toán hạng int, một toán hạng float hoặc kiểu khác | Chuyển đổi tường minh trước phép tính |
| `toFloat()` không đổi cột mong muốn | Hàm chỉ tác động `_value` | Dùng `map()` + `float(v:)` cho cột khác |
| `int()` làm mất phần lẻ | Hành vi truncation theo thiết kế | Dùng `math.round()` nếu cần làm tròn |
| `uint()` tạo số rất lớn | Đầu vào âm bị chuyển sang unsigned | Không dùng uint với metric có thể âm |
| `bool()` lỗi với số 2 | Numeric bool conversion chỉ nhận 0 hoặc 1 | Dùng điều kiện/enum mapping theo nghiệp vụ |
| `time()` cho thời điểm sai | Epoch seconds/ms bị hiểu là nanoseconds | Chuẩn hóa timestamp về nanoseconds hoặc parse RFC3339 |
| `duration()` không tạo được cột | Flux không hỗ trợ duration column | Chuyển duration sang string nếu cần cột kết quả |
| Pivot tạo cột null | Field không tồn tại ở mọi timestamp/group | Kiểm tra `exists` trước map |
| Chia tạo Inf hoặc lỗi | Divisor bằng 0 | Filter divisor khác 0 trước khi tính |
| Table bị regroup ngoài ý muốn | map thay đổi cột thuộc group key | Kiểm tra group key; chỉ đổi tag/group key khi có chủ đích |

## 13. Checklist khi viết map và phép tính

- [ ] Đã filter đúng measurement/field trước khi biến đổi.
- [ ] Đã xác định kiểu dữ liệu của từng toán hạng.
- [ ] Hai toán hạng số đã cùng kiểu trước khi tính.
- [ ] Đã dùng `toFloat()`/`toInt()` cho `_value` hoặc scalar conversion cho cột khác.
- [ ] Đã dùng `with` nếu cần giữ các cột gốc.
- [ ] Đã kiểm tra map có thay đổi group key hay không.
- [ ] Đã pivot nếu phép tính cần nhiều field đang ở các record riêng.
- [ ] Đã kiểm tra `exists` với cột có thể null hoặc thiếu.
- [ ] Đã xử lý divisor bằng 0.
- [ ] Đã xác minh đơn vị timestamp và duration.
- [ ] Đã đánh giá mất chính xác khi float/int/uint chuyển đổi.
- [ ] Đã kiểm tra kết quả query trước khi dùng trong dashboard/task.

## 14. Câu hỏi tự kiểm tra

1. **`map()` nhận và trả gì?** Nhận từng record và trả về một record mới.
2. **Vì sao nên dùng `with`?** Để cập nhật/thêm thuộc tính và giữ các cột hiện có.
3. **Nếu tạo record mới chỉ có `_time` và `result`, điều gì xảy ra?** Các cột khác bị loại khỏi kết quả.
4. **`map()` có tự ghép hai field nằm ở hai record không?** Không; dùng `pivot()` để đưa field thành cột trước.
5. **`toFloat()` đổi cột nào?** Chỉ cột `_value`.
6. **Muốn đổi `retry_count` thì dùng gì?** `map()` kết hợp `int(v: r.retry_count)` hoặc kiểu chuyển đổi phù hợp.
7. **Vì sao `10 + 5.0` không hợp lệ?** Hai toán hạng số khác kiểu integer và float.
8. **`int(v: -12.98)` trả gì?** `-12`, do cắt phần thập phân về phía 0.
9. **`bool(v: 2)` có hợp lệ không?** Không; numeric bool conversion chỉ nhận 0 hoặc 1.
10. **`time(v: 1700000000)` hiểu đơn vị gì?** Nanoseconds, không phải seconds.
11. **Có thể tạo cột kiểu duration bằng `map()` không?** Không; chuyển duration thành string nếu cần cột kết quả.
12. **Khi nào cần filter `exists` sau pivot?** Khi không phải mọi timestamp/group đều có đủ các field cần tính.

## 15. Tài liệu tham khảo chính thức

- [map() function](https://docs.influxdata.com/flux/v0/stdlib/universe/map/): map record, giữ cột bằng `with`, output types và group key.
- [Flux operators](https://docs.influxdata.com/flux/v0/spec/operators/): arithmetic, comparison, string operators và precedence.
- [float() function](https://docs.influxdata.com/flux/v0/stdlib/universe/float/): chuyển scalar sang float.
- [int() function](https://docs.influxdata.com/flux/v0/stdlib/universe/int/): chuyển scalar sang integer và hành vi truncation.
- [uint() function](https://docs.influxdata.com/flux/v0/stdlib/universe/uint/): chuyển scalar sang unsigned integer.
- [bool() function](https://docs.influxdata.com/flux/v0/stdlib/universe/bool/): chuyển scalar sang boolean.
- [string() function](https://docs.influxdata.com/flux/v0/stdlib/universe/string/): chuyển scalar sang string.
- [time() function](https://docs.influxdata.com/flux/v0/stdlib/universe/time/): chuyển giá trị sang time và quy ước epoch nanoseconds.
- [duration() function](https://docs.influxdata.com/flux/v0/stdlib/universe/duration/): chuyển scalar sang duration và giới hạn duration columns.
- [toFloat()](https://docs.influxdata.com/flux/v0/stdlib/universe/tofloat/), [toInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/toint/), [toUInt()](https://docs.influxdata.com/flux/v0/stdlib/universe/touint/), [toBool()](https://docs.influxdata.com/flux/v0/stdlib/universe/tobool/), [toString()](https://docs.influxdata.com/flux/v0/stdlib/universe/tostring/), [toTime()](https://docs.influxdata.com/flux/v0/stdlib/universe/totime/): chuyển đổi cột `_value`.
- [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/): stream of tables, record, group key và null.
- [group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/): regroup table và lưu ý thứ tự.

**Kết quả cần nhớ:** `map()` là công cụ biến đổi từng record; `with` giúp giữ cột; thay đổi group key có thể làm table được regroup. Toán tử số học cần kiểu tương thích. Dùng `to*()` cho cột `_value`, dùng scalar conversion trong `map()` cho cột khác, và kiểm tra null/đơn vị/phạm vi kiểu trước khi đưa kết quả vào dashboard hoặc tác vụ tự động.
