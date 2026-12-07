# group(), sort(), limit() và ảnh hưởng đến từng bảng

> **Chương:** Flux cơ bản (2.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài học giải thích cách Flux chia một luồng dữ liệu thành các bảng theo group key, cách sắp xếp hàng trong từng bảng và cách giới hạn số hàng. Trọng tâm là tác động của thứ tự pipeline: `group()`, `sort()` và `limit()` không phải ba thao tác độc lập trên một danh sách phẳng.

Khi truy vấn metrics của nhiều host, kết quả Flux thường không phải một bảng duy nhất. Một stream có thể chứa nhiều bảng, mỗi bảng đại diện cho một nhóm tag/field/time range. `sort()` sắp xếp các hàng bên trong từng bảng; `limit()` lấy số hàng giới hạn từ **mỗi bảng đầu vào**. Do đó, truy vấn “lấy 3 điểm lớn nhất của mỗi host” và “lấy 3 điểm lớn nhất của toàn hệ thống” phải có cách nhóm khác nhau.

Hiểu được **group key** và ranh giới bảng là điều kiện để tránh dashboard hiển thị sai top-N, thiếu host hoặc lấy nhầm các hàng đầu tiên.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích stream, table và group key trong Flux.
2. Dự đoán bảng đầu ra khi dùng `group(columns:, mode:)` với chế độ `by` hoặc `except`.
3. Dùng `group()` để bỏ group key và gộp các bảng thành một bảng.
4. Dùng `sort(columns:, desc:)` để sắp xếp hàng theo một hoặc nhiều cột trong từng bảng.
5. Dùng `limit(n:, offset:)` để lấy số hàng đầu tiên sau offset của từng bảng.
6. Kết hợp các hàm đúng thứ tự để lấy top-N theo host hoặc top-N toàn cục.
7. Nhận diện lỗi do group key không như dự kiến, sort bị thay đổi sau group và limit chạy trên sai số bảng.
8. Tối ưu truy vấn bằng cách lọc dữ liệu và giảm số cột trước khi thực hiện các thao tác tốn tài nguyên.

## 2. Mô hình stream, table và group key

### 2.1. Flux không xử lý toàn bộ kết quả như một danh sách duy nhất

Một truy vấn Flux thường tạo ra một **stream of tables**. Stream là tập các bảng; mỗi bảng có schema và group key. Mọi hàng trong cùng một bảng có cùng giá trị ở các cột thuộc group key.

Ví dụ dữ liệu CPU có các cột:

| _time | _measurement | _field | host | region | _value |
| --- | --- | --- | --- | --- | ---: |
| 10:00 | cpu | usage_pct | web01 | hcm | 20 |
| 10:01 | cpu | usage_pct | web01 | hcm | 35 |
| 10:00 | cpu | usage_pct | web02 | hcm | 40 |
| 10:01 | cpu | usage_pct | web02 | hcm | 55 |

Nếu group key là `[_measurement, _field, host, region]`, Flux tạo hai bảng:

- Bảng có `host=web01` chứa các hàng của web01.
- Bảng có `host=web02` chứa các hàng của web02.

Các giá trị trong group key không đổi bên trong bảng. Những cột khác có thể thay đổi theo từng hàng.

### 2.2. Group key là gì?

Group key là danh sách các cột dùng để xác định một bảng. Ví dụ:

~~~text
[_start, _stop, _field, _measurement, host]
~~~

Có nghĩa mọi hàng trong bảng có chung các giá trị `_start`, `_stop`, `_field`, `_measurement` và `host`. Hai hàng có host khác nhau sẽ thuộc các bảng khác nhau nếu `host` nằm trong group key.

Group key không phải là tên bảng hoặc một giá trị duy nhất được ghi trong dữ liệu. Nó là metadata mô tả cách Flux phân chia stream. Khi hàm biến đổi thay đổi group key, ranh giới và số bảng đầu ra cũng có thể thay đổi.

Trong truy vấn `from() |> range()`, group key thường bao gồm các cột phạm vi thời gian, measurement, field và tags. Vì thế, một measurement có nhiều tag combinations có thể tạo nhiều bảng trước khi bạn gọi `group()`.

### 2.3. Bảng và group key ảnh hưởng trực tiếp đến hàm phía sau

Hãy tưởng tượng một stream gồm hai bảng:

~~~text
Stream
  +-- Table A: group key [host=web01]
  |     20, 35, 50
  +-- Table B: group key [host=web02]
        40, 55, 60
~~~

Nếu gọi `sort()` rồi `limit(n: 2)`, mỗi bảng được xử lý riêng. Kết quả là hai hàng từ web01 và hai hàng từ web02. Nếu trước đó gọi `group()` để gộp stream thành một bảng, cùng hai hàm phía sau chỉ trả hai hàng cho toàn bộ stream.

Đây là nguyên tắc xuyên suốt bài:

- **Số bảng đầu vào quyết định số lần áp dụng limit.**
- **Group key quyết định hàng nào cùng thuộc một bảng.**
- **Sort order của hàng trong bảng quyết định hàng nào được limit giữ lại.**

### 2.4. Nhìn group key trong kết quả

Khi chạy truy vấn trong Data Explorer hoặc CLI, output thường hiển thị từng bảng cùng group key, ví dụ:

~~~text
Table: keys: [host]
host:string  _time:time  _value:float
web01        10:00       20
web01        10:01       35

Table: keys: [host]
host:string  _time:time  _value:float
web02        10:00       40
web02        10:01       55
~~~

Nếu chỉ nhìn phần hàng mà bỏ qua dòng `Table: keys`, bạn có thể tưởng dữ liệu đã được gộp. Khi debug các truy vấn group/sort/limit, hãy kiểm tra số bảng và danh sách group key trước khi diễn giải kết quả.

## 3. Chuẩn bị dataset thực hành

### 3.1. Dữ liệu CPU của ba host

Các ví dụ dùng bucket `ops`, measurement `cpu`, field `usage_pct` và tag `host`. Giả sử dữ liệu trong một khoảng thời gian có các giá trị:

| host | _time | _value (usage_pct) |
| --- | --- | ---: |
| web01 | 10:00 | 20 |
| web01 | 10:01 | 50 |
| web01 | 10:02 | 35 |
| web01 | 10:03 | 70 |
| web02 | 10:00 | 30 |
| web02 | 10:01 | 60 |
| web02 | 10:02 | 40 |
| web02 | 10:03 | 55 |
| web03 | 10:00 | 45 |
| web03 | 10:01 | 25 |
| web03 | 10:02 | 65 |
| web03 | 10:03 | 50 |

Mục tiêu là lấy:

- Hai giá trị CPU cao nhất cho **mỗi host**.
- Ba giá trị CPU cao nhất cho **toàn bộ host**.
- Hai mẫu gần nhất theo thời gian cho mỗi host.

### 3.2. Pipeline cơ sở

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
~~~

Trong InfluxDB OSS 2.x, `from()` đọc dữ liệu từ bucket, `range()` giới hạn thời gian, `filter()` chọn measurement và field. Với dữ liệu này, stream ban đầu thường có một bảng cho mỗi tổ hợp group key hiện hữu; do tag `host` khác nhau nên tối thiểu có bảng riêng cho từng host.

Không giả định luôn có đúng ba bảng: nếu còn tags như `region`, `cpu`, `service` hoặc các cột group key khác, một host có thể có nhiều bảng hơn. Phần thực hành tiếp theo chủ động thay đổi group key để tạo đúng phạm vi mong muốn.

### 3.3. Dùng dữ liệu mẫu không cần sửa database

Có thể thử các thao tác trên stream mẫu trong Flux với `array.from()`:

~~~flux
import "array"

sample = array.from(rows: [
    {_time: time(v: "2025-01-01T10:00:00Z"), host: "web01", _value: 20.0},
    {_time: time(v: "2025-01-01T10:01:00Z"), host: "web01", _value: 50.0},
    {_time: time(v: "2025-01-01T10:02:00Z"), host: "web01", _value: 35.0},
    {_time: time(v: "2025-01-01T10:03:00Z"), host: "web01", _value: 70.0},
    {_time: time(v: "2025-01-01T10:00:00Z"), host: "web02", _value: 30.0},
    {_time: time(v: "2025-01-01T10:01:00Z"), host: "web02", _value: 60.0},
    {_time: time(v: "2025-01-01T10:02:00Z"), host: "web02", _value: 40.0},
    {_time: time(v: "2025-01-01T10:03:00Z"), host: "web02", _value: 55.0},
    {_time: time(v: "2025-01-01T10:00:00Z"), host: "web03", _value: 45.0},
    {_time: time(v: "2025-01-01T10:01:00Z"), host: "web03", _value: 25.0},
    {_time: time(v: "2025-01-01T10:02:00Z"), host: "web03", _value: 65.0},
    {_time: time(v: "2025-01-01T10:03:00Z"), host: "web03", _value: 50.0},
])

sample
~~~

Dữ liệu mẫu ban đầu là một bảng. Để mô phỏng bảng riêng theo host, gọi `group(columns: ["host"])`. Phần tiếp theo sẽ giải thích tại sao bước này thay đổi kết quả của `sort()` và `limit()`.

## 4. group(): thay đổi cách chia bảng

### 4.1. Cú pháp và tham số

~~~flux
data
    |> group(columns: ["host"])
~~~

Chữ ký khái quát:

~~~text
group(
    columns: ["columnA", "columnB"],
    mode: "by"
)
~~~

| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `columns` | Danh sách cột dùng để tạo group key | `[]` |
| `mode` | Chọn cách giữ hoặc loại các cột khỏi group key | `"by"` |
| `tables` | Stream đầu vào, thường được truyền qua pipe | Bắt buộc theo ngữ cảnh |

Hai mode chính:

- `mode: "by"`: group key gồm đúng các cột liệt kê trong `columns`.
- `mode: "except"`: group key gồm tất cả cột hiện có, ngoại trừ các cột liệt kê.

### 4.2. Group theo một tag

~~~flux
data
    |> group(columns: ["host"])
~~~

Với dataset ba host, kết quả có ba bảng, group key tương ứng:

~~~text
Table 1: [host=web01]
Table 2: [host=web02]
Table 3: [host=web03]
~~~

Nếu stream trước đó có các group key như `_start`, `_stop`, `_field`, `_measurement`, `region` và `host`, gọi `group(columns: ["host"])` thay group key thành chỉ `[host]`. Các hàng từ những bảng trước đó có cùng host sẽ được gom vào cùng một bảng mới.

Điều này hữu ích khi cần tính toán trên tất cả series của cùng một host, chẳng hạn CPU từ nhiều core nhưng muốn top-N theo host. Tuy nhiên, nếu cần giữ riêng kết quả theo region hoặc core, phải đưa những cột đó vào danh sách:

~~~flux
data
    |> group(columns: ["host", "region", "cpu"])
~~~

Group key lúc này là `[host, region, cpu]`. Mỗi tổ hợp host-region-cpu là một bảng. Bỏ một chiều khỏi group key đồng nghĩa các giá trị của chiều đó có thể cùng xuất hiện trong một bảng; nếu không còn cần phân biệt, điều đó là chủ ý, còn nếu vẫn cần báo cáo theo chiều đó thì grouping đã quá rộng.

### 4.3. Group theo nhiều cột

Ví dụ muốn giữ mỗi host trong từng region:

~~~flux
data
    |> group(columns: ["region", "host"])
~~~

Thứ tự tên cột trong `columns` không làm thay đổi ý nghĩa nhóm; điều quan trọng là tập cột được giữ trong group key và giá trị của chúng trên từng hàng.

Khi một tag có nhiều giá trị, số bảng có thể tăng theo số tổ hợp của các tag được chọn. Group theo `host`, `region` và `cpu` có thể tạo nhiều bảng hơn group chỉ theo host. Cần chọn đủ chiều nghiệp vụ, không thêm mọi tag một cách máy móc.

### 4.4. Group theo tất cả cột ngoại trừ một số cột

Mode `except` hữu ích khi muốn giữ hầu hết chiều phân nhóm nhưng loại bỏ một vài cột khỏi group key:

~~~flux
data
    |> group(columns: ["_time"], mode: "except")
~~~

Ở đây group key gồm tất cả các cột của bảng ngoại trừ `_time`. Những hàng có cùng các giá trị của mọi cột còn lại sẽ thuộc cùng một bảng; timestamp có thể thay đổi giữa các hàng trong bảng đó.

Một ví dụ khác là loại bỏ `_start` và `_stop` để gom các cửa sổ khác nhau nếu pipeline và nghiệp vụ cho phép:

~~~flux
data
    |> group(columns: ["_start", "_stop"], mode: "except")
~~~

Không dùng `except` chỉ vì muốn “gom ít bảng hơn”. Hãy xem schema và group key trước, vì cột bị loại khỏi group key vẫn còn là cột dữ liệu; giá trị của nó có thể khác nhau giữa các hàng trong cùng bảng.

### 4.5. Ungroup: gộp tất cả bảng thành một bảng

Khi `columns` là danh sách rỗng, `group()` bỏ group key và gộp dữ liệu thành một bảng:

~~~flux
data
    |> group()
~~~

Tương đương:

~~~flux
data
    |> group(columns: [])
~~~

Kết quả:

~~~text
Trước group():
  Table [host=web01]
  Table [host=web02]
  Table [host=web03]

Sau group():
  Table []
    rows từ web01
    rows từ web02
    rows từ web03
~~~

Các cột `host` vẫn là cột dữ liệu trong các hàng, nhưng không còn là group key. Vì vậy, ungroup không xóa cột host và cũng không gộp các hàng có cùng timestamp thành một point; nó chỉ thay cách phân chia stream thành bảng.

**Cảnh báo:** `group()` không bảo đảm thứ tự hàng sau khi regroup. Nếu bước tiếp theo cần dữ liệu có thứ tự, phải gọi `sort()` sau `group()`.

### 4.6. Group không phải aggregate

`group(columns: ["host"])` không tính trung bình, tổng hoặc số lượng. Nó chỉ gom các hàng có cùng giá trị host vào bảng. Muốn tính trung bình theo host, mới gọi thêm hàm aggregate:

~~~flux
data
    |> group(columns: ["host"])
    |> mean()
~~~

Phân biệt hai thao tác:

- `group()` xác định hàng nào cùng một bảng.
- `mean()` tính giá trị tổng hợp trong từng bảng.

Tương tự, `count()` sau group đếm số hàng của từng host, còn `sum()` cộng giá trị trong từng host. Group key quyết định phạm vi mà aggregate xử lý.


## 5. sort(): sắp xếp các hàng bên trong từng bảng

### 5.1. Cú pháp và tham số

~~~flux
data
    |> sort(columns: ["_value"])
~~~

Chữ ký khái quát:

~~~flux
sort(
    columns: ["_value"],
    desc: false
)
~~~

| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `columns` | Danh sách cột dùng để sắp xếp | `["_value"]` |
| `desc` | Sắp xếp giảm dần nếu `true`, tăng dần nếu `false` | `false` |
| `tables` | Stream đầu vào | Được truyền qua pipe |

Ví dụ tăng dần theo CPU:

~~~flux
data
    |> sort(columns: ["_value"])
~~~

Ví dụ giảm dần, giá trị cao nhất đứng đầu mỗi bảng:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
~~~

### 5.2. sort() chỉ sắp xếp trong từng bảng

Giả sử stream đang có group key `[host]` và hai bảng:

~~~text
Table [host=web01]
_time  _value
10:00  20
10:01  50
10:02  35
10:03  70

Table [host=web02]
_time  _value
10:00  30
10:01  60
10:02  40
10:03  55
~~~

Sau:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
~~~

Kết quả:

~~~text
Table [host=web01]
_time  _value
10:03  70
10:01  50
10:02  35
10:00  20

Table [host=web02]
_time  _value
10:01  60
10:03  55
10:02  40
10:00  30
~~~

Mỗi bảng vẫn là một bảng riêng, schema không đổi. Flux không so sánh giá trị 70 của web01 với 60 của web02 để tạo một thứ tự chung. Đó là lý do sort giảm dần trên stream nhiều bảng chưa phải là global sort.

### 5.3. Sắp xếp theo nhiều cột

Danh sách `columns` xác định độ ưu tiên từ trái sang phải:

~~~flux
data
    |> sort(columns: ["_value", "_time"], desc: true)
~~~

Flux ưu tiên `_value`; khi hai hàng có cùng `_value` thì dùng `_time` để phân định. Tham số `desc` áp dụng cho thứ tự sắp xếp của các cột được liệt kê; nó không phải một danh sách hướng tăng/giảm riêng cho từng cột.

Ví dụ sắp xếp theo thời gian mới nhất:

~~~flux
data
    |> sort(columns: ["_time"], desc: true)
~~~

Nếu muốn sắp xếp theo host rồi theo giá trị, cần nhớ host có thể đang là group key và không đổi trong một bảng. Khi mọi hàng trong bảng cùng host, đưa `host` vào `columns` không tạo thêm thứ tự có ý nghĩa bên trong bảng; hãy chọn cột thực sự thay đổi giữa các hàng như `_time` hoặc `_value`.

### 5.4. Null trong sort

`sort()` xử lý giá trị null theo hướng:

- `desc: false` (tăng dần): null đứng cuối.
- `desc: true` (giảm dần): null đứng đầu.

Nếu null không nên tham gia bảng xếp hạng, hãy lọc chúng trước khi sort:

~~~flux
data
    |> filter(fn: (r) => exists r._value)
    |> sort(columns: ["_value"], desc: true)
~~~

Đối với dữ liệu chuỗi thời gian, null hoặc field không có giá trị có thể mang ý nghĩa “không có phép đo”. Loại bỏ null trước khi xếp hạng là quyết định nghiệp vụ; đừng tự thay chúng thành 0 nếu 0 là một giá trị hợp lệ.

### 5.5. group() có thể làm mất thứ tự trước đó

Tài liệu Flux nêu rõ `group()` không bảo đảm thứ tự hàng sau khi thay group key. Vì vậy, pipeline:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> group(columns: ["host"])
~~~

không bảo đảm các bảng host vẫn giữ thứ tự giảm dần. Cách đúng là:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
~~~

Quy tắc thực hành: **sắp xếp sau lần group cuối cùng** nếu bước tiếp theo phụ thuộc vào thứ tự hàng.

## 6. limit(): giới hạn số hàng trên từng bảng

### 6.1. Cú pháp và tham số

~~~flux
data
    |> limit(n: 10)
~~~

Chữ ký khái quát:

~~~flux
limit(
    n: 10,
    offset: 0
)
~~~

| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `n` | Số hàng tối đa muốn trả từ mỗi bảng | Bắt buộc |
| `offset` | Số hàng bỏ qua ở đầu mỗi bảng trước khi lấy `n` hàng | `0` |
| `tables` | Stream đầu vào | Được truyền qua pipe |

**Điểm quan trọng:** `limit(n: 10)` lấy tối đa 10 hàng từ **mỗi bảng đầu vào**, không phải 10 hàng cho toàn stream. Nếu có 5 bảng và mỗi bảng có ít nhất 10 hàng, kết quả có thể có tới 50 hàng.

### 6.2. Ví dụ limit trên nhiều bảng

~~~flux
data
    |> limit(n: 2)
~~~

Với hai bảng web01 và web02 ở ví dụ trên, Flux trả hai hàng đầu tiên của web01 và hai hàng đầu tiên của web02. Nếu chưa sort, “hai hàng đầu tiên” phụ thuộc thứ tự hiện có của từng bảng; không được diễn giải là hai giá trị lớn nhất, nhỏ nhất hoặc mới nhất.

Nếu cần hai điểm gần nhất theo thời gian, phải sắp xếp trước:

~~~flux
data
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

Đoạn trên vẫn lấy hai điểm mới nhất **cho mỗi bảng hiện tại**. Nếu stream còn group key theo host và các chiều khác, kết quả là hai điểm mỗi tổ hợp group key, không nhất thiết chỉ hai điểm mỗi host.

### 6.3. Offset được tính riêng cho từng bảng

~~~flux
data
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 5, offset: 10)
~~~

Flux bỏ qua 10 hàng đầu của **mỗi bảng**, sau đó lấy tối đa 5 hàng kế tiếp. Đây là phân trang theo từng bảng, không phải phân trang toàn cục của toàn stream.

Nếu một bảng có ít hơn `offset + n` hàng, hàm trả về tất cả các hàng còn lại sau offset. Ví dụ bảng có 12 hàng, `limit(n: 5, offset: 10)` trả hai hàng cuối.

### 6.4. limit() không tự sắp xếp

`limit()` chỉ giữ lại các hàng theo thứ tự chúng nhận được. Nó không tự gọi `sort()`, không chọn giá trị lớn nhất và không đảm bảo timestamp mới nhất. Các mẫu sau có ý nghĩa khác nhau:

~~~flux
// Hai hàng đầu tiên theo thứ tự hiện tại của mỗi bảng
data
    |> limit(n: 2)

// Hai giá trị lớn nhất trong mỗi bảng
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)

// Hai timestamp mới nhất trong mỗi bảng
data
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

Trước khi dùng limit, hãy nói rõ “đầu tiên” theo thứ tự nào: thời gian tăng dần, thời gian giảm dần, giá trị tăng dần hay giá trị giảm dần.

## 7. Kết hợp group(), sort() và limit() đúng mục tiêu

### 7.1. Top 2 CPU cao nhất cho từng host

Yêu cầu: mỗi host phải có hai điểm CPU cao nhất trong khoảng thời gian.

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Pipeline thực hiện theo thứ tự:

1. `from` và `range` đọc dữ liệu trong một giờ.
2. `filter` giữ measurement CPU và field usage.
3. `group(columns: ["host"])` tạo một bảng cho mỗi host.
4. `sort(desc: true)` xếp giá trị lớn nhất lên đầu trong từng bảng.
5. `limit(n: 2)` giữ hai hàng đầu của mỗi bảng.

Kết quả theo dataset mẫu:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web01 | 10:01 | 50 |
| web02 | 10:01 | 60 |
| web02 | 10:03 | 55 |
| web03 | 10:02 | 65 |
| web03 | 10:03 | 50 |

Có ba bảng đầu ra, mỗi bảng tối đa hai hàng. Tổng cộng có tối đa sáu hàng.

Nếu muốn top 2 riêng cho từng host và từng core CPU, thay group key thành `["host", "cpu"]`. Nếu muốn gộp các core thành một tập cho mỗi host, chỉ group theo `["host"]`. Quyết định này ảnh hưởng trực tiếp đến số bảng và kết quả limit.

### 7.2. Top 3 CPU cao nhất trên toàn hệ thống

Yêu cầu: bỏ qua ranh giới host, lấy đúng ba giá trị cao nhất trên toàn bộ dữ liệu.

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
    |> group()
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

Khác biệt nằm ở `group()` không có columns: tất cả bảng được ungroup thành một bảng duy nhất. Khi đó `sort()` xếp hạng toàn bộ hàng trong một bảng, `limit(n: 3)` mới trả đúng ba hàng cho toàn stream.

Kết quả theo dataset mẫu:

| Thứ hạng | host | _time | _value |
| ---: | --- | --- | ---: |
| 1 | web01 | 10:03 | 70 |
| 2 | web03 | 10:02 | 65 |
| 3 | web02 | 10:01 | 60 |

Cột `host` vẫn tồn tại trong dữ liệu để biết giá trị đến từ host nào. Nó chỉ không còn nằm trong group key sau ungroup.

### 7.3. Hai mẫu mới nhất cho từng host

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

Kết quả có hai mẫu cuối cùng theo thời gian cho từng host. Truy vấn này khác top-N theo giá trị: một truy vấn sắp xếp theo `_time`, truy vấn còn lại sắp xếp theo `_value`.

### 7.4. Giữ top-N theo host và region

Nếu dữ liệu được phân chia theo region, top 2 cho mỗi tổ hợp host-region:

~~~flux
data
    |> group(columns: ["region", "host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Mỗi bảng là một cặp region-host. Nếu chỉ group theo host, dữ liệu từ nhiều region của cùng host sẽ được đưa vào cùng một bảng. Hãy chọn group key theo đúng phạm vi mà báo cáo cần thể hiện.

### 7.5. Vì sao không thể bỏ group() khi muốn global top-N?

Nếu stream có 3 host và mỗi host là một bảng:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

Kết quả có thể lên tới 9 hàng (3 hàng mỗi bảng), chứ không phải 3 hàng toàn hệ thống. Sort không gộp bảng, limit cũng không gộp bảng. Cần ungroup trước sort và limit:

~~~flux
data
    |> group()
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

Đây là khác biệt cốt lõi giữa **top-N theo từng nhóm** và **top-N toàn cục**.


## 8. Thứ tự pipeline: các lỗi thường gặp

### 8.1. Sort trước rồi group

Pipeline:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> group(columns: ["host"])
    |> limit(n: 2)
~~~

Dễ bị hiểu sai vì người viết đã sort trước khi phân chia bảng theo host. Nhưng `group()` không bảo đảm giữ thứ tự hàng. Kết quả sau group không được cam kết vẫn giảm dần, nên limit có thể giữ hai hàng không phải top 2.

Sửa lại:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

### 8.2. Limit trước khi sort

Pipeline:

~~~flux
data
    |> limit(n: 2)
    |> sort(columns: ["_value"], desc: true)
~~~

Nó chỉ chọn hai hàng đầu theo thứ tự đầu vào của mỗi bảng rồi mới sắp xếp hai hàng đã chọn. Những giá trị cao hơn nằm ở phần hàng bị loại sẽ không còn cơ hội xuất hiện. Muốn lấy top 2, phải sort toàn bộ tập đủ điều kiện trước rồi limit:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Nếu mục tiêu là global top 2, vẫn cần ungroup trước sort và limit.

### 8.3. Dùng limit nhưng quên group key ban đầu

Một truy vấn có thể đang có group key `[_start, _stop, _field, _measurement, host, cpu]`. Gọi:

~~~flux
data
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

sẽ trả tối đa hai hàng cho **mỗi tổ hợp group key hiện tại**, có thể là mỗi host-core-field-window. Nếu mong đợi hai hàng mỗi host, phải gom các core và chiều không cần phân biệt:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Không sửa bằng cách tăng hoặc giảm `n`. Hãy sửa group key sao cho mỗi bảng tương ứng đúng một đơn vị báo cáo.

### 8.4. Ungroup quá sớm hoặc quá rộng

`group()` gộp toàn bộ bảng thành một bảng. Điều này phù hợp cho global top-N, nhưng có thể không phù hợp nếu cần thống kê riêng theo host hoặc region. Nếu ungroup trước khi tạo báo cáo per-host, sau đó chỉ gọi limit, truy vấn không còn ranh giới bảng theo host.

Hãy giữ lại group key theo dimension cần báo cáo. Chỉ ungroup khi chủ đích là so sánh hàng giữa các nhóm trên cùng một bảng, ví dụ global ranking.

### 8.5. Sort cột sai hoặc kiểu dữ liệu sai

- Nếu muốn giá trị CPU, sort `_value` sau khi filter đúng `_field`.
- Nếu muốn mẫu mới nhất, sort `_time` theo `desc: true`.
- Nếu cột cần sort không tồn tại trong schema sau các bước `keep()`, `drop()` hoặc `pivot()`, kiểm tra schema trước khi gọi sort.
- Nếu một số giá trị số được lưu dưới dạng string, thứ tự có thể là thứ tự từ điển thay vì thứ tự số. Chuẩn hóa kiểu dữ liệu trước khi xếp hạng.

Ví dụ, chuỗi `"100"` và `"20"` có thứ tự từ điển khác với số 100 và 20. Đừng dùng sort chuỗi để tạo bảng xếp hạng số.

### 8.6. Giá trị bằng nhau tại ranh giới top-N

Nếu hàng thứ hai và thứ ba có cùng `_value`, `limit(n: 2)` vẫn chỉ trả hai hàng. Muốn kết quả lặp lại ổn định hơn, thêm cột phụ để phân định:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_value", "_time"], desc: true)
    |> limit(n: 2)
~~~

Ở đây `_value` là khóa xếp hạng chính; `_time` là khóa phụ khi giá trị bằng nhau. Nếu cả hai cột vẫn trùng, cần một dimension khác có ý nghĩa để phân định hoặc chấp nhận rằng thứ tự giữa các hàng đồng hạng không được xác định bởi truy vấn.

## 9. Tối ưu hiệu năng và khả năng đọc

### 9.1. Lọc sớm trước khi group và sort

Một truy vấn tốt thường giới hạn thời gian và chọn measurement/field trước:

~~~flux
from(bucket: "ops")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_pct" and
        r.region == "hcm"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 5)
~~~

Lọc sớm giảm số hàng phải regroup và sort. Nếu dashboard chỉ cần 30 phút gần nhất, không truy vấn cả năm rồi mới giới hạn kết quả.

### 9.2. Chọn group key tối thiểu nhưng đủ ý nghĩa

Group key càng nhiều dimension thì càng có thể tạo nhiều bảng. Group key quá ít lại làm mất ranh giới nghiệp vụ.

Ví dụ:

- Top 5 cho mỗi host: `["host"]`.
- Top 5 cho mỗi host và region: `["host", "region"]`.
- Top 5 cho mỗi host-core: `["host", "cpu"]`.
- Top 5 toàn hệ thống: `group()` để tạo một bảng.

Không có group key “tốt nhất” cho mọi truy vấn. Hãy bắt đầu từ câu hỏi báo cáo: mỗi bảng đầu ra cần đại diện cho một host, một host-core hay toàn hệ thống?

### 9.3. Global sort có thể tốn tài nguyên

Khi gọi `group()`, tất cả các bảng được hợp thành một bảng. Sau đó `sort()` phải sắp xếp tập hàng lớn hơn trước khi `limit()` giữ top-N. Nếu dữ liệu có hàng triệu points, ungroup và sort toàn bộ một khoảng thời gian rộng có thể tốn bộ nhớ và thời gian.

Một số cách giảm chi phí:

1. Giới hạn `range()` theo thời gian cần thiết.
2. Filter measurement, field và tags sớm.
3. Chỉ giữ những cột cần cho ranking và hiển thị.
4. Chỉ ungroup khi thực sự cần global ranking.
5. Nếu bài toán là top/bottom theo từng nhóm, giữ group key và limit riêng cho mỗi bảng.
6. Đo thời gian chạy trên lượng dữ liệu gần với production; một dataset nhỏ không phản ánh chi phí toàn hệ thống.

`limit(n: 10)` sau global sort không đồng nghĩa engine chỉ đọc hoặc sort 10 points. Để biết query có thể tối ưu tới đâu, kiểm tra execution plan/trace và hành vi của phiên bản Flux đang chạy.

### 9.4. Khi nào cân nhắc top() hoặc bottom()?

Flux có `top()` và `bottom()` để chọn các giá trị cao nhất/thấp nhất trong mỗi bảng. Chúng là lựa chọn gọn khi yêu cầu đúng là chọn top/bottom theo một cột. Tuy nhiên, hiểu `group()`, `sort()` và `limit()` vẫn cần thiết vì:

- `top()`/`bottom()` vẫn chịu ảnh hưởng của group key và phạm vi từng bảng.
- Khi cần sắp xếp theo nhiều cột hoặc thêm offset, pipeline sort/limit diễn đạt rõ hơn.
- Khi cần global top-N, vẫn phải tổ chức stream thành một bảng trước khi chọn top.

Không thay đổi group key chỉ để làm query ngắn hơn; xác định phạm vi từng bảng trước, sau đó mới chọn hàm phù hợp.

## 10. Bài lab: chạy ba yêu cầu trên cùng dataset

Dùng biến `sample` ở mục 3.3 trong cùng một script Flux. Mỗi truy vấn có thể chạy độc lập bằng cách đặt pipeline sau biến sample.

### Bước 1: kiểm tra stream ban đầu

~~~flux
sample
~~~

Xác nhận có 12 hàng, các cột `_time`, `host`, `_value` và một bảng đầu vào. Bảng này chưa được phân chia theo host.

### Bước 2: tạo bảng theo host

~~~flux
sample
    |> group(columns: ["host"])
~~~

Kỳ vọng có ba bảng với group key `[host]`, mỗi bảng bốn hàng. Đây là phạm vi để tính top-N per-host.

### Bước 3: lấy top 2 mỗi host

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 2)
~~~

Kết quả:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web01 | 10:01 | 50 |
| web02 | 10:01 | 60 |
| web02 | 10:03 | 55 |
| web03 | 10:02 | 65 |
| web03 | 10:03 | 50 |

Ba bảng, mỗi bảng hai hàng.

### Bước 4: lấy top 3 toàn cục

~~~flux
sample
    |> group()
    |> sort(columns: ["_value"], desc: true)
    |> limit(n: 3)
~~~

Kết quả:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web03 | 10:02 | 65 |
| web02 | 10:01 | 60 |

Một bảng duy nhất, ba hàng. Cột host còn nguyên để nhận diện nguồn của từng điểm.

### Bước 5: lấy hai timestamp mới nhất cho từng host

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"], desc: true)
    |> limit(n: 2)
~~~

Kết quả:

| host | _time | _value |
| --- | --- | ---: |
| web01 | 10:03 | 70 |
| web01 | 10:02 | 35 |
| web02 | 10:03 | 55 |
| web02 | 10:02 | 40 |
| web03 | 10:03 | 50 |
| web03 | 10:02 | 65 |

Đây là hai điểm gần nhất theo thời gian, không phải hai giá trị cao nhất. web03 có giá trị 65 ở 10:02, nhưng giá trị lớn nhất của host này vẫn là 65 ở 10:02; web01 có giá trị 50 ở 10:01 nhưng không nằm trong hai timestamp mới nhất.

### Bước 6: kiểm tra offset theo từng bảng

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> limit(n: 1, offset: 2)
~~~

Kết quả là một hàng ở vị trí thứ ba theo thời gian của mỗi host: web01 10:02/35, web02 10:02/40 và web03 10:02/65. Offset 2 được áp dụng riêng cho từng bảng.

## 11. Bảng quyết định: chọn pipeline nào?

| Mục tiêu | Pipeline | Số hàng tối đa |
| --- | --- | --- |
| Hai điểm bất kỳ đầu tiên của mỗi bảng | `limit(n: 2)` | 2 × số bảng |
| Hai điểm có giá trị cao nhất mỗi host | `group(host) → sort(_value desc) → limit(2)` | 2 × số host |
| Ba điểm cao nhất toàn hệ thống | `group() → sort(_value desc) → limit(3)` | 3 |
| Hai điểm mới nhất mỗi host | `group(host) → sort(_time desc) → limit(2)` | 2 × số host |
| Năm điểm sau 10 điểm đầu mỗi host | `group(host) → sort(_time) → limit(n: 5, offset: 10)` | 5 × số host |
| Hai điểm cao nhất mỗi host-core | `group(host, cpu) → sort(_value desc) → limit(2)` | 2 × số tổ hợp host-core |

Đọc cột “số hàng tối đa” để kiểm tra truy vấn có phù hợp yêu cầu không. Nếu yêu cầu đúng 3 hàng toàn hệ thống mà truy vấn có thể trả 3 × số host, cần ungroup trước khi sort và limit.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Kết quả top-N có nhiều hơn N hàng | Stream có nhiều bảng; limit áp dụng trên từng bảng | Ungroup trước nếu cần global top-N |
| Một host trả nhiều hơn N hàng | Group key còn các chiều khác như cpu, region hoặc field | Group lại theo đúng dimension cần báo cáo |
| Giá trị cao nhất bị thiếu | Limit chạy trước sort hoặc sort bị thay đổi sau group | Group cuối cùng, sort sau group, limit sau sort |
| Dữ liệu không theo thời gian | Sort đang dùng _value hoặc chưa sort _time | Sort theo _time với desc phù hợp |
| Kết quả chỉ có hàng đầu vào bất kỳ | Dùng limit mà không sort | Chọn cột và hướng sort trước limit |
| Group thành một bảng nhưng top-N vẫn không đúng | Sort bị gọi trước ungroup hoặc filter chưa chọn đúng field | Ungroup, sort, limit theo đúng thứ tự; filter field trước |
| Nhiều bảng hơn dự kiến | Group key giữ nhiều tag/field/window | Xem group key, chọn lại columns |
| Thứ tự hàng thay đổi sau group | group() không bảo đảm sort order | Gọi sort() sau group() |
| Null đứng đầu khi sort giảm dần | Quy tắc null của sort(desc: true) | Filter null nếu không muốn xếp hạng chúng |
| Các giá trị số sắp xếp như chuỗi | Field có kiểu string | Chuẩn hóa kiểu số trước khi sort |

### Checklist trước khi dùng top-N trong dashboard

- [ ] Xác nhận measurement và field đã được filter đúng.
- [ ] Xác định mỗi bảng đầu ra đại diện cho host, host-core, region hay toàn hệ thống.
- [ ] Kiểm tra group key trước khi gọi sort và limit.
- [ ] Đặt group cuối cùng trước sort.
- [ ] Sort theo đúng cột và hướng tăng/giảm.
- [ ] Gọi limit sau sort.
- [ ] Kiểm tra số bảng × n có đúng với số hàng mong muốn không.
- [ ] Xử lý null và tie values theo quy tắc nghiệp vụ.

## 13. Bài tập tự kiểm tra

### Bài 1 — limit trên ba bảng

Stream có ba bảng, mỗi bảng 20 hàng. Truy vấn `data |> limit(n: 5)` trả tối đa bao nhiêu hàng?

**Đáp án:** 15 hàng (5 hàng mỗi bảng), nếu cả ba bảng đều có ít nhất năm hàng. limit áp dụng độc lập cho từng bảng.

### Bài 2 — top 2 mỗi host

Có bốn host và cần hai giá trị CPU cao nhất mỗi host. Nên dùng group key nào và thứ tự pipeline nào?

**Đáp án:** `group(columns: ["host"])`, sau đó `sort(columns: ["_value"], desc: true)` rồi `limit(n: 2)`. Tối đa tám hàng, chia thành bốn bảng.

### Bài 3 — global top 5

Cùng bốn host, cần đúng năm giá trị cao nhất toàn hệ thống. Vì sao `sort() |> limit(n: 5)` có thể trả 20 hàng?

**Đáp án:** Vì stream vẫn có bốn bảng. Mỗi bảng có thể trả năm hàng. Cần `group()` để gộp thành một bảng trước khi sort và limit.

### Bài 4 — group sau sort

Một truy vấn sort giảm dần theo `_value` rồi group theo host. Vì sao không nên tin kết quả vẫn giảm dần?

**Đáp án:** `group()` thay đổi group key và không bảo đảm thứ tự hàng. Phải group trước, sau đó sort trên các bảng mới.

### Bài 5 — mẫu mới nhất

Cần lấy ba timestamp mới nhất cho từng host. Dùng sort theo `_value` hay `_time`? Hướng nào?

**Đáp án:** Sort `_time` với `desc: true`, rồi limit 3 sau khi group theo host. Sort theo value sẽ chọn giá trị cao nhất, không phải thời điểm mới nhất.

### Bài 6 — offset

Mỗi bảng có 15 hàng. `limit(n: 4, offset: 10)` trả bao nhiêu hàng mỗi bảng?

**Đáp án:** Bốn hàng ở vị trí 11 đến 14 nếu đếm từ 1; hàng thứ 15 còn lại không được lấy. Offset bỏ 10 hàng đầu rồi lấy tối đa 4 hàng tiếp theo.

### Bài 7 — group theo host và cpu

Một host có 8 CPU cores. Group theo `["host", "cpu"]` rồi limit 2 sẽ trả tối đa bao nhiêu hàng cho host đó?

**Đáp án:** 16 hàng nếu mỗi core có ít nhất hai hàng, vì có tám bảng core và mỗi bảng lấy hai hàng. Nếu yêu cầu hai hàng cho toàn host, group chỉ theo `["host"]`.

### Bài 8 — null và sort giảm dần

Một bảng có các giá trị `10`, `null` và `30`. Khi `sort(columns: ["_value"], desc: true)`, null nằm ở đâu?

**Đáp án:** Null đứng đầu khi sort giảm dần. Nếu null biểu thị không có phép đo và không nên được xếp hạng, filter null trước khi sort.

## 14. Ghi nhớ

- Flux xử lý stream gồm nhiều tables; mỗi bảng có group key xác định các cột có giá trị chung.
- `group(columns: [...], mode: "by")` giữ các cột liệt kê trong group key; `mode: "except"` giữ mọi cột trừ các cột liệt kê.
- `group()` hoặc `group(columns: [])` bỏ group key và gộp các bảng thành một bảng. Nó không aggregate hoặc xóa cột dữ liệu.
- `group()` không bảo đảm sort order. Nếu cần thứ tự, luôn sort sau lần group cuối cùng.
- `sort()` sắp xếp các hàng bên trong từng bảng, không tạo thứ tự chung giữa nhiều bảng. Thứ tự cột trong columns quyết định ưu tiên; desc áp dụng cho thứ tự sort.
- `limit(n, offset)` lấy n hàng sau offset của **mỗi bảng**. Không có sort thì không biết “đầu tiên” có ý nghĩa gì.
- Top-N mỗi host: group theo host → sort theo value giảm dần → limit.
- Top-N toàn cục: ungroup → sort toàn bộ hàng → limit.
- Lọc thời gian, measurement, field và tags trước khi group/sort; global sort trên stream lớn có thể tốn tài nguyên.
- Kiểm tra group key và số bảng đầu ra trước khi kết luận truy vấn trả quá nhiều hoặc quá ít hàng.

## Tài liệu tham khảo chính thức

1. [Flux — group() function: columns, mode by/except, ungroup và sort-order caveat](https://docs.influxdata.com/flux/v0/stdlib/universe/group/)
2. [Flux — sort() function: sort trong từng bảng, columns, desc và null ordering](https://docs.influxdata.com/flux/v0/stdlib/universe/sort/)
3. [Flux — limit() function: n và offset áp dụng trên từng bảng](https://docs.influxdata.com/flux/v0/stdlib/universe/limit/)
4. [InfluxDB OSS 2.x — Group data in InfluxDB with Flux: group keys và thay đổi cấu trúc bảng](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/)
5. [InfluxDB OSS 2.x — Sort and limit data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/sort-limit/)

*Các ví dụ tập trung vào Flux trên InfluxDB OSS 2.x và các môi trường hỗ trợ Flux tương ứng. Kiểm tra phiên bản Flux của server và schema thực tế trước khi áp dụng. InfluxDB 3 dùng SQL/InfluxQL cho truy vấn; không mặc định có thể chạy pipeline Flux này trên InfluxDB 3. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
