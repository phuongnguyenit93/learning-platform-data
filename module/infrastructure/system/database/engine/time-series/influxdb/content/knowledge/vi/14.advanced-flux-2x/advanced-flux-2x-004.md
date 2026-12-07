# difference(), derivative(), increase() và bộ đếm bị đặt lại

> **Chương:** Flux nâng cao (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Tính chênh lệch giữa các lần đo, tốc độ thay đổi theo thời gian và tổng mức tăng của counter bằng Flux trên InfluxDB 2.x. Trọng tâm là phân biệt gauge với counter, xử lý counter reset, giữ đúng ranh giới từng series và tránh sai số khi cửa sổ truy vấn cắt mất mẫu trước đó.

## 1. Vì sao không thể lấy giá trị counter cuối làm lượng phát sinh?

Một dịch vụ web ghi metric `http_requests_total`. Bộ đếm tăng từ 4.302 lên 5.091 khi dịch vụ chạy. Sau một lần restart, process khởi động lại và counter trở về 13. Nếu dashboard chỉ lấy giá trị mới nhất, người vận hành sẽ thấy 13 request và có thể kết luận tải gần như bằng không. Nếu lấy hiệu giữa hai mẫu liên tiếp, phép tính `13 - 5091 = -5078` cũng không phản ánh số request thực sự phát sinh.

Cần phân biệt ba câu hỏi:

1. **Chênh lệch giữa hai mẫu là bao nhiêu?** Dùng `difference()`.
2. **Giá trị thay đổi nhanh đến mức nào theo thời gian?** Dùng `derivative()`.
3. **Counter đã tăng tổng cộng bao nhiêu, kể cả qua các lần reset?** Dùng `increase()`.

Ba hàm đều biến đổi dữ liệu giữa các record liên tiếp, nhưng semantics khác nhau. Chọn sai hàm có thể tạo spike âm, bỏ mất lượng tăng hoặc biến gauge thành một tổng không có ý nghĩa.

## 2. Phân biệt gauge và counter trước khi tính toán

### 2.1. Gauge: giá trị có thể tăng hoặc giảm

Gauge biểu diễn trạng thái tại một thời điểm. Giá trị có thể thay đổi theo cả hai chiều:

- Nhiệt độ cảm biến: 28.5°C, 29.1°C, 27.8°C.
- RAM đang sử dụng: 4.2 GiB, 5.0 GiB, 4.6 GiB.
- Số request đang chờ trong queue: 15, 22, 18.
- Số kết nối đang hoạt động: 80, 91, 73.

Với gauge, chênh lệch âm thường là thông tin có ý nghĩa. Ví dụ queue giảm từ 22 xuống 18 nghĩa là số request đang chờ giảm 4.

### 2.2. Counter: giá trị tích lũy, thường chỉ tăng

Counter biểu diễn tổng số sự kiện kể từ khi bắt đầu hoặc từ lần reset gần nhất:

- Tổng request đã xử lý.
- Tổng byte đã gửi/nhận.
- Tổng packet hoặc lỗi.
- Tổng số tác vụ hoàn tất.

Counter thường tăng đơn điệu, nhưng có thể trở về 0 hoặc một giá trị nhỏ khi process restart, thiết bị reboot hoặc bộ đếm phần cứng wrap tại giới hạn. Vì vậy, một bước giảm cần được xem là dấu hiệu có thể reset/wrap, không tự động là hoạt động âm.

| Đặc điểm | Gauge | Counter |
|---|---|---|
| Có thể tăng | Có | Có |
| Có thể giảm bình thường | Có | Thường không |
| Reset/restart | Giá trị trạng thái mới | Có thể bắt đầu lại từ 0 |
| Ví dụ | RAM used, temperature, queue depth | requests_total, bytes_total |
| Hàm thường dùng | difference, derivative | increase, sau đó difference/derivative nếu cần |

**Quy tắc:** đừng áp dụng `increase()` cho gauge. Hàm này loại bỏ các mức giảm và tích lũy mức tăng không âm, vì vậy một gauge lên xuống sẽ bị diễn giải sai thành tổng mức tăng.

## 3. Flux xử lý theo từng table, không trộn mọi series

Trước khi dùng các hàm biến đổi, cần hiểu dữ liệu được nhóm thế nào. Trong InfluxDB 2.x, `from()` và `range()` thường trả về stream of tables; group key giữ các cột nhận diện series như measurement, tag và field.

Ví dụ dữ liệu:

```text
http,host=api-01,service=checkout requests_total=4302i 1760000000000000000
http,host=api-01,service=checkout requests_total=4844i 1760000010000000000
http,host=api-01,service=checkout requests_total=5091i 1760000020000000000
http,host=api-01,service=checkout requests_total=13i   1760000030000000000
http,host=api-01,service=checkout requests_total=215i  1760000040000000000
http,host=api-02,service=checkout requests_total=800i  1760000000000000000
http,host=api-02,service=checkout requests_total=910i  1760000010000000000
```

Hai host tạo hai series khác nhau. Các hàm `difference()`, `derivative()` và `increase()` được thực thi độc lập trên từng table đầu vào. Với dữ liệu InfluxDB mặc định, group key thường đã tách series theo measurement, tag set và field.

Điều này quan trọng vì không được tính hiệu giữa counter của `api-01` và counter của `api-02`. Nếu dùng `group(columns: [])` hoặc thay đổi group key để gộp nhiều host vào một table trước khi tính, phép tính có thể trừ giá trị của hai máy khác nhau.

**Giữ đúng danh tính counter:** mỗi counter phải được tính riêng theo host, service, device hoặc tag nhận diện thực thể. Nếu có bước `group()`, phải giữ lại các cột định danh cần thiết và kiểm tra group key trước khi tính.

## 4. difference(): chênh lệch giữa hai giá trị liên tiếp

### 4.1. Công thức

`difference()` trả hiệu giữa giá trị hiện tại và giá trị liền trước trong cùng table:

\[
\Delta_i = value_i - value_{i-1}
\]

Mặc định hàm thao tác trên cột `_value`. Nếu table có \(n\) record, mặc định output có \(n-1\) record vì record đầu tiên chưa có giá trị trước đó để so sánh.

Ví dụ:

| Thời điểm | _value đầu vào | difference() |
|---|---:|---:|
| 10:00:00 | 100 | — |
| 10:00:10 | 115 | 15 |
| 10:00:20 | 111 | -4 |
| 10:00:30 | 120 | 9 |

Kết quả âm không phải lỗi nếu dữ liệu là gauge. Với queue depth, mức giảm 4 là thông tin hữu ích.

### 4.2. Cú pháp và tham số

```flux
data
    |> difference()
```

Các tham số quan trọng:

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `columns` | `["_value"]` | Các cột số cần tính chênh lệch |
| `nonNegative` | `false` | Nếu true, không xuất chênh lệch âm; trường hợp giảm được trả null |
| `keepFirst` | `false` | Nếu true, giữ record đầu tiên với giá trị difference null |
| `initialZero` | `false` | Khi kết hợp `nonNegative: true`, dùng 0 làm baseline nếu giá trị sau nhỏ hơn giá trị trước |

Ví dụ chỉ định cột:

```flux
data
    |> difference(columns: ["requests_total"])
```

Trong dạng dữ liệu mặc định của InfluxDB, field value nằm ở `_value`, vì vậy thường không cần chỉ định `columns`.

### 4.3. Giữ hoặc bỏ record đầu tiên

Mặc định:

```flux
data
    |> difference()
```

Record đầu tiên của mỗi table bị bỏ vì không có predecessor. Nếu cần giữ vị trí thời gian đầu để căn chỉnh với dữ liệu khác:

```flux
data
    |> difference(keepFirst: true)
```

Khi `keepFirst: true`, record đầu tiên vẫn tồn tại nhưng giá trị chênh lệch là null. Đây không phải số 0; nó có nghĩa là không tính được hiệu do thiếu mẫu trước đó.

Nếu sau này dùng `fill(value: 0)` hoặc thay null thành 0, hãy làm có chủ đích: record đầu tiên không chứng minh rằng mức tăng bằng 0.

### 4.4. Không âm và initialZero

Với counter, chênh lệch âm thường báo hiệu reset hoặc wrap. Có thể bỏ các chênh lệch âm:

```flux
data
    |> difference(nonNegative: true)
```

Nếu một counter giảm từ 5.091 xuống 13, output tại mẫu giảm là null. Hàm không tự khẳng định 13 là lượng tăng sau reset.

Nếu muốn giả định counter đã reset về 0 và giá trị hiện tại là lượng tăng kể từ reset, dùng:

```flux
data
    |> difference(
        nonNegative: true,
        initialZero: true,
    )
```

Khi giá trị sau nhỏ hơn giá trị trước, phép tính dùng 0 làm giá trị trước. Ví dụ 5.091 → 13 tạo chênh lệch 13 thay vì -5.078 hoặc null.

Cách này chỉ trả **chênh lệch từng khoảng**. Nó không tạo tổng tích lũy xuyên suốt nhiều lần reset; nếu cần tổng mức tăng trong cửa sổ, xem `increase()`.

So sánh ba chế độ tại thời điểm counter giảm từ 5.091 xuống 13:

| Cách tính | Kết quả cho chuyển tiếp 5.091 → 13 | Ý nghĩa |
|---|---:|---|
| `difference()` | -5.078 | Giữ nguyên delta đại số, thể hiện bước giảm |
| `difference(nonNegative: true)` | null | Không xuất delta âm |
| `difference(nonNegative: true, initialZero: true)` | 13 | Giả định counter bắt đầu lại từ 0 |

### 4.5. Xử lý null

`difference()` xử lý null theo quy tắc của Flux:

- Giá trị hiện tại là null thì chênh lệch là null.
- Nếu giá trị trước là null, Flux dùng giá trị khác null gần nhất trước đó để tính với giá trị hiện tại.
- Nếu chưa từng có giá trị khác null trước đó, kết quả là null.

Vì vậy, khoảng cách giữa hai record đầu vào có thể lớn hơn một chu kỳ scrape nếu có mẫu null ở giữa. Không coi difference luôn là chênh lệch của hai timestamp sát nhau trong dữ liệu gốc; hãy xem timestamp output và nguồn dữ liệu.

## 5. derivative(): tốc độ thay đổi theo thời gian

### 5.1. Công thức

`derivative()` tính tốc độ thay đổi giữa hai record liên tiếp:

\[
rate_i = \frac{value_i - value_{i-1}}{time_i - time_{i-1}} \times unit
\]

`unit` là khoảng thời gian dùng để biểu diễn rate. Mặc định `unit: 1s`, nên kết quả là mức thay đổi trên giây.

Ví dụ queue depth:

| Thời điểm | Queue depth | Thay đổi | Khoảng thời gian | derivative (mỗi giây) |
|---|---:|---:|---:|---:|
| 10:00:00 | 10 | — | — | — |
| 10:00:10 | 30 | +20 | 10 giây | +2.0 |
| 10:00:20 | 20 | -10 | 10 giây | -1.0 |
| 10:00:40 | 40 | +20 | 20 giây | +1.0 |

Ở đây record cuối cách record trước 20 giây, nên rate là 20/20 = 1 đơn vị/giây, không phải 2. Nếu scrape interval không đều, derivative dùng khoảng thời gian thực giữa timestamp của các record.

### 5.2. Cú pháp và tham số

```flux
data
    |> derivative()
```

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `columns` | `["_value"]` | Cột cần tính rate |
| `unit` | `1s` | Đơn vị thời gian của rate |
| `timeColumn` | `"_time"` | Cột timestamp dùng tính delta time |
| `nonNegative` | `false` | Trả null cho rate âm |
| `initialZero` | `false` | Khi dùng nonNegative, lấy 0 làm baseline nếu giá trị sau giảm |

Ví dụ đổi sang số request mỗi phút:

```flux
data
    |> derivative(unit: 1m)
```

Nếu counter tăng 120 request trong 30 giây, derivative mặc định là 4 request/giây; với `unit: 1m`, kết quả là 240 request/phút. Chú ý `unit` chỉ đổi cách chuẩn hóa rate, không thay đổi khoảng lấy mẫu.

### 5.3. Thứ tự thời gian

`derivative()` giả định các record được sắp theo `_time`. Dữ liệu từ InfluxDB thường đã có thứ tự thời gian phù hợp trong từng table, nhưng một bước biến đổi hoặc `group()` có thể làm thứ tự không còn như mong đợi.

Với `n` record trong một table, derivative thông thường cũng trả `n-1` record vì record đầu tiên chưa có cặp giá trị/thời gian trước đó để tính rate.

Nếu pipeline đã thay đổi thứ tự, sắp xếp trước khi tính:

```flux
data
    |> sort(columns: ["_time"])
    |> derivative(unit: 1s)
```

`difference()` cũng cần các record theo đúng thứ tự thời gian để phép trừ có ý nghĩa. Việc sort có chi phí, nên chỉ thêm khi cần; trước hết kiểm tra thứ tự đầu vào và group key.

### 5.4. Gauge có thể có rate âm

Với gauge, thường giữ `nonNegative: false` để quan sát cả tăng và giảm:

```flux
from(bucket: "service_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "runtime" and
        r._field == "queue_depth"
    )
    |> derivative(unit: 1m)
```

Nếu queue giảm 60 request trong 2 phút, kết quả là -30 request/phút. Đây là tín hiệu queue đang được xử lý, không phải dữ liệu lỗi. Nếu đặt `nonNegative: true`, các đoạn giảm sẽ thành null và thông tin đó biến mất.

### 5.5. Khoảng scrape không đều và missing sample

Derivative tính trung bình thay đổi trên khoảng thời gian giữa hai record không null liên tiếp. Nếu collector bỏ lỡ ba lần scrape và mẫu kế tiếp cách mẫu trước 40 giây, rate được chia cho 40 giây. Nó không nội suy các giá trị bị mất và cũng không biết chính xác sự kiện xảy ra ở giây nào trong khoảng.

Khi dùng rate để cảnh báo, cần theo dõi scrape interval, độ trễ ingest và missing sample. Một rate thấp có thể do hệ thống ít hoạt động hoặc do collector mất dữ liệu; cần đối chiếu tình trạng thu thập.

## 6. increase(): chuẩn hóa counter qua reset và wrap

### 6.1. Ý nghĩa

`increase()` trả tổng tích lũy của các chênh lệch không âm giữa các giá trị liên tiếp. Đây là hàm dành cho counter có thể reset hoặc wrap.

Khác với `difference()`, output của `increase()` giữ dạng tích lũy trong khoảng truy vấn. Record đầu tiên được đặt thành 0 làm baseline; các record tiếp theo cộng phần tăng không âm.

Ví dụ input:

| Timestamp | Counter thô |
|---|---:|
| 00:00:00 | 4.302 |
| 00:00:10 | 4.844 |
| 00:00:20 | 5.091 |
| 00:00:30 | 13 |
| 00:00:40 | 215 |
| 00:00:50 | 762 |
| 00:01:00 | 1.108 |

Tại 00:00:30, counter giảm từ 5.091 xuống 13 do process reset. Chênh lệch thô là -5.078, nhưng mức tăng quan sát được sau reset là 13. `increase()` chuẩn hóa chuỗi thành:

| Timestamp | Counter đã chuẩn hóa bằng increase() |
|---|---:|
| 00:00:00 | 0 |
| 00:00:10 | 542 |
| 00:00:20 | 789 |
| 00:00:30 | 802 |
| 00:00:40 | 1.004 |
| 00:00:50 | 1.551 |
| 00:01:00 | 1.897 |

Tổng tăng chuẩn hóa trong phần quan sát sau baseline đầu tiên là 1.897 request. Giá trị tuyệt đối ban đầu 4.302 không được cộng vào tổng; hàm đo mức tăng kể từ mẫu đầu tiên của table trong input range.

### 6.2. Cú pháp

```flux
data
    |> increase()
```

Hàm nhận tham số `columns`, mặc định là `["_value"]`. Nó trả cumulative sum của các difference không âm. Khác với `difference()` và `derivative()`, `increase()` không có tham số `unit` vì kết quả là tổng mức tăng, không phải rate.

### 6.3. Reset được xử lý như thế nào?

Khi giá trị mới nhỏ hơn giá trị trước, `increase()` xem đó là reset/wrap và giả định phần tăng kể từ lần đọc trước ít nhất bằng giá trị mới không âm. Ví dụ 5.091 → 13 được tính thêm 13.

Điều này hữu ích nhưng không thể khôi phục thông tin đã mất giữa hai lần scrape. Nếu counter tăng thêm 500 request sau lần scrape cuối, rồi process restart và collector chỉ đọc được 13 sau restart, không có cách suy ra 500 request trước reset từ hai mẫu đó. Hàm chỉ có thể dùng dữ liệu đã quan sát.

Với counter phần cứng wrap tại một modulus đã biết, `increase()` không tự biết modulus hoặc số vòng wrap đã xảy ra. Nếu thiết bị có thể wrap nhiều lần giữa hai lần scrape, cần tăng tần suất thu thập hoặc bổ sung logic theo giới hạn counter đã biết.

### 6.4. Vì sao output bắt đầu bằng 0?

Mẫu đầu tiên trong mỗi table không có predecessor trong input, nên không thể tính phần tăng trước nó. `increase()` đặt baseline tích lũy tại 0. Vì thế:

- Output không phải giá trị counter tuyệt đối.
- Output là tổng phần tăng đã tính từ mẫu đầu tiên trong cửa sổ.
- Nếu cần delta chính xác ở đầu cửa sổ, phải lấy thêm mẫu trước thời điểm bắt đầu và thiết kế xử lý ranh giới phù hợp.

Không diễn giải 0 đầu tiên là counter nguồn thực sự bằng 0.

## 7. Chọn hàm theo câu hỏi cần trả lời

| Câu hỏi | Hàm | Kết quả | Lưu ý |
|---|---|---|---|
| Mức đo tăng/giảm bao nhiêu giữa hai lần lấy mẫu? | `difference()` | Delta có thể âm hoặc dương | Mặc định bỏ record đầu |
| Chỉ cần delta không âm, giảm thì bỏ qua? | `difference(nonNegative: true)` | Delta âm thành null | Không tự tính lại sau reset |
| Counter giảm thì giả định reset về 0? | `difference(nonNegative: true, initialZero: true)` | Delta từng khoảng, reset dùng current value | Không tích lũy toàn cửa sổ |
| Gauge thay đổi bao nhiêu mỗi giây/phút? | `derivative()` | Rate có thể âm | Unit mặc định 1s |
| Counter tổng tăng bao nhiêu qua reset? | `increase()` | Cumulative non-negative increase | Baseline đầu table là 0 |
| Counter tăng bao nhiêu mỗi giây, kể cả reset? | `increase() |> derivative()` | Rate đã chuẩn hóa | Cần có predecessor trong range để tránh mất delta biên |

Có thể nhớ ngắn gọn:

- **difference = delta.**
- **derivative = delta / elapsed time.**
- **increase = cumulative sum of non-negative deltas, có xử lý reset.**

## 8. Pipeline chuẩn để xử lý counter

### 8.1. Bước 1 — Chọn đúng counter và giữ series riêng

Ví dụ measurement `http` có field `requests_total` và tag `host`, `service`:

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
```

Filter trước để tránh áp dụng hàm counter lên gauge hoặc field không liên quan. Không gộp host/service khác nhau vào cùng table trước khi tính.

### 8.2. Bước 2 — Chuẩn hóa reset bằng increase()

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
```

Kết quả là tổng mức tăng đã chuẩn hóa theo từng series trong khoảng. Đây là nền tảng để tính delta theo lần scrape hoặc tốc độ.

### 8.3. Bước 3A — Tính delta giữa các lần scrape

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> difference()
```

Kết quả là phần tăng giữa các lần scrape kế tiếp, đã tính đến reset theo giả định của `increase()`. Record đầu tiên bị bỏ vì `difference()` không có mẫu trước đó trong output chuẩn hóa.

### 8.4. Bước 3B — Tính request mỗi giây

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> derivative(unit: 1s)
```

Đây là mẫu phổ biến để tính rate của counter đã chuẩn hóa. Nếu hai sample cách nhau 10 giây và counter tăng 542 request, rate là 54,2 request/giây. Với chu kỳ scrape thay đổi, derivative dùng khoảng thời gian thực giữa các timestamp.

### 8.5. Tính theo phút

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> derivative(unit: 1m)
```

Kết quả có đơn vị request/phút. Ghi rõ unit trên biểu đồ và cảnh báo để tránh nhầm request/s với request/min.

## 9. Cửa sổ truy vấn và mẫu đầu tiên: tránh mất delta ở ranh giới

Một lỗi tinh vi xảy ra khi truy vấn bắt đầu đúng tại thời điểm dashboard muốn hiển thị. Giả sử counter được scrape mỗi 10 giây, nhưng query dùng `range(start: -5m)`. `increase()` chỉ thấy các sample trong năm phút đó. Mẫu đầu tiên làm baseline 0, nên mức tăng từ sample ngay trước cửa sổ tới sample đầu tiên trong cửa sổ không được tính.

Ví dụ:

| Thời điểm | Counter | Vai trò |
|---|---:|---|
| 09:59:50 | 10.000 | Sample trước cửa sổ |
| 10:00:00 | 10.120 | Sample đầu cửa sổ |
| 10:00:10 | 10.170 | Sample tiếp theo |

Nếu range bắt đầu 10:00:00, `increase()` tạo:

| Thời điểm | increase |
|---|---:|
| 10:00:00 | 0 |
| 10:00:10 | 50 |

Mức tăng 120 từ 09:59:50 tới 10:00:00 bị thiếu khỏi output vì sample 09:59:50 không nằm trong input. Nếu muốn tính chênh lệch tại điểm biên, cần truy vấn thêm ít nhất một sample trước thời điểm bắt đầu, rồi chỉ hiển thị phần output trong khoảng mong muốn.

Ví dụ trong dashboard có biến thời gian:

```flux
windowStart = v.timeRangeStart
lookbackStart = windowStart - 1m

from(bucket: "service_metrics")
    |> range(
        start: lookbackStart,
        stop: v.timeRangeStop,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> increase()
    |> derivative(unit: 1s)
    |> filter(fn: (r) => r._time >= windowStart)
```

`1m` chỉ là ví dụ; chọn lookback đủ dài để chứa ít nhất một sample trước cửa sổ với scrape interval thực tế, kể cả khi có jitter hoặc mất scrape. Bộ lọc thời gian đặt sau phép tính để sample predecessor vẫn tham gia tính delta. Cách này giúp tránh mất rate tại điểm đầu, nhưng không tái tạo được sự kiện xảy ra giữa hai lần scrape.

## 10. Group key, sort và chất lượng dữ liệu

### 10.1. Không tính chéo giữa các host

Nếu hai host có counter độc lập, phải giữ chúng ở các table khác nhau hoặc nhóm theo cột định danh:

```flux
data
    |> group(columns: ["host", "service", "_measurement", "_field"])
    |> sort(columns: ["_time"])
    |> increase()
```

Đây là ví dụ minh họa khi pipeline trước đó đã thay đổi group key. Nếu group key mặc định từ InfluxDB đã giữ series đúng, không cần group lại. Không dùng `group(columns: [])` trước increase/difference/derivative nếu mục tiêu là tính riêng từng host/device.

### 10.2. Thứ tự thời gian phải đúng

`difference()` và `derivative()` so sánh các record liên tiếp; nếu thứ tự bị đảo, kết quả sẽ sai. `derivative()` giả định record được sắp theo cột thời gian. Sau một bước thay đổi group hoặc sắp xếp khác, dùng `sort(columns: ["_time"])` khi cần.

### 10.3. Missing samples và reset giữa hai lần scrape

Nếu collector ngừng hoạt động, một khoảng thời gian có thể không có sample. Khi sample quay lại:

- `difference()` tính hiệu giữa hai giá trị khác null gần nhất theo table.
- `derivative()` chia hiệu cho khoảng thời gian thực giữa hai timestamp.
- `increase()` tính tổng mức tăng không âm được quan sát; không thể biết chính xác số lần reset hoặc mức tăng bị mất giữa hai sample.

Vì thế, rate có thể là trung bình trên một khoảng dài bất thường. Theo dõi scrape health và khoảng cách timestamp cùng với rate counter.

### 10.4. Field phải có kiểu số phù hợp

Ba hàm mặc định thao tác trên `_value`. Hãy lọc đúng field trước khi áp dụng. Nếu một field là string/boolean, phép trừ hoặc rate không có ý nghĩa và có thể gây lỗi kiểu. Không chọn toàn bộ field của measurement rồi áp dụng hàm số lên mọi giá trị.

## 11. Bài thực hành: xử lý counter HTTP có restart

### 11.1. Dữ liệu mẫu

Giả sử bucket `service_metrics` có measurement `http`, tag `host=api-01`, `service=checkout` và field integer `requests_total`:

```text
http,host=api-01,service=checkout requests_total=4302i 1760000000000000000
http,host=api-01,service=checkout requests_total=4844i 1760000010000000000
http,host=api-01,service=checkout requests_total=5091i 1760000020000000000
http,host=api-01,service=checkout requests_total=13i   1760000030000000000
http,host=api-01,service=checkout requests_total=215i  1760000040000000000
http,host=api-01,service=checkout requests_total=762i  1760000050000000000
http,host=api-01,service=checkout requests_total=1108i 1760000060000000000
```

Timestamp cách nhau 10 giây. Mẫu thứ tư phản ánh process đã restart và counter bắt đầu lại từ 13.

### 11.2. Query normalize

```flux
from(bucket: "service_metrics")
    |> range(
        start: 2025-10-09T08:53:00Z,
        stop: 2025-10-09T08:55:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total" and
        r.host == "api-01" and
        r.service == "checkout"
    )
    |> increase()
```

Khoảng thời gian phải bao phủ timestamp thực trong bucket; nếu timestamp mẫu không nằm trong khoảng, query có thể trả rỗng dù Flux đúng cú pháp.

### 11.3. Query delta mỗi 10 giây

```flux
from(bucket: "service_metrics")
    |> range(
        start: 2025-10-09T08:53:00Z,
        stop: 2025-10-09T08:55:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total" and
        r.host == "api-01" and
        r.service == "checkout"
    )
    |> increase()
    |> difference()
```

Kết quả delta: 542, 247, 13, 202, 547, 346. Các giá trị đều không âm; bước giảm counter do restart được xử lý như phần tăng 13 kể từ reset.

### 11.4. Query request/giây

```flux
from(bucket: "service_metrics")
    |> range(
        start: 2025-10-09T08:53:00Z,
        stop: 2025-10-09T08:55:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total" and
        r.host == "api-01" and
        r.service == "checkout"
    )
    |> increase()
    |> derivative(unit: 1s)
```

Vì các sample cách nhau 10 giây, rate lần lượt là:

| Khoảng | Delta đã chuẩn hóa | Rate |
|---|---:|---:|
| 00:00:00 → 00:00:10 | 542 | 54,2 request/s |
| 00:00:10 → 00:00:20 | 247 | 24,7 request/s |
| 00:00:20 → 00:00:30 | 13 | 1,3 request/s |
| 00:00:30 → 00:00:40 | 202 | 20,2 request/s |
| 00:00:40 → 00:00:50 | 547 | 54,7 request/s |
| 00:00:50 → 00:01:00 | 346 | 34,6 request/s |

Mẫu đầu tiên không có rate vì không có sample trước đó trong input. Đây là hành vi đúng, không phải lỗi query.

### 11.5. So sánh với counter thô

Nếu chạy:

```flux
from(bucket: "service_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http" and
        r._field == "requests_total"
    )
    |> derivative(unit: 1s)
```

mà không normalize reset, lần restart tạo rate âm rất lớn. Không dùng rate âm này để cảnh báo traffic giảm; đó là hệ quả của counter reset, không phải request rate thực tế.

## 12. Bài thực hành: gauge queue depth có tăng và giảm

Giả sử queue depth của một service được ghi mỗi phút:

| Timestamp | queue_depth |
|---|---:|
| 10:00 | 10 |
| 10:01 | 22 |
| 10:02 | 18 |
| 10:03 | 30 |

Tính chênh lệch:

```flux
from(bucket: "service_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "runtime" and
        r._field == "queue_depth"
    )
    |> difference()
```

Kết quả: +12, -4, +12. Giá trị -4 cho biết queue đã giảm.

Tính tốc độ mỗi phút:

```flux
from(bucket: "service_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "runtime" and
        r._field == "queue_depth"
    )
    |> derivative(unit: 1m)
```

Kết quả: +12, -4, +12 item/phút nếu sample đúng cách nhau một phút. Không dùng `increase()` cho queue depth vì hàm sẽ tích lũy các đoạn tăng và bỏ qua các đoạn giảm, làm sai câu hỏi “queue hiện tại đang tăng hay giảm?”.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Chênh lệch đầu tiên không xuất hiện | `difference()` mặc định bỏ record đầu table | Dùng `keepFirst: true` nếu cần giữ dòng null; bảo đảm có predecessor nếu cần delta |
| Có delta âm rất lớn | Counter đã reset nhưng dùng difference/derivative thô | Normalize bằng `increase()` trước |
| difference(nonNegative: true) trả null ở điểm reset | Negative delta bị loại theo đúng cấu hình | Dùng `initialZero: true` nếu chấp nhận giả định reset về 0, hoặc dùng `increase()` |
| Rate counter âm | derivative chạy trên counter chưa normalize | `increase()` trước `derivative()` |
| Rate có đơn vị sai | Nhầm `unit` hoặc khoảng timestamp | Đặt rõ `unit: 1s`/`1m` và kiểm tra scrape interval |
| increase() bắt đầu từ 0 dù counter thô lớn | Mẫu đầu trong table là baseline | Không coi output là counter tuyệt đối |
| Tổng tăng thiếu ở đầu time range | Không có sample predecessor trong range | Mở rộng range để lấy mẫu trước, sau đó lọc output |
| Counter host này ảnh hưởng host khác | Group key đã gộp nhiều series | Giữ tag định danh hoặc group riêng theo host/service |
| derivative có spike sau khoảng mất scrape | Delta được chia cho khoảng thời gian bất thường | Theo dõi sample gap, không coi rate là tức thời |
| increase() thấp hơn thực tế sau nhiều lần reset | Mức tăng giữa hai lần scrape không thể khôi phục | Tăng tần suất scrape, theo dõi reset và giới hạn wrap |
| Hàm báo lỗi kiểu dữ liệu | Áp dụng lên field không phải numeric | Lọc đúng `_field` trước khi tính |
| Output bị đảo thời gian | Upstream transform thay đổi thứ tự record | Sort theo `_time` trong từng table trước phép tính |

## 14. Chọn tham số và phiên bản Flux

Các hàm thuộc Flux standard library và có version introduction khác nhau:

| Hàm | Phiên bản Flux tối thiểu theo tài liệu | Ghi chú |
|---|---:|---|
| `derivative()` | 0.7.0+ | Rate theo thời gian; mặc định 1s |
| `difference()` | 0.7.1+ | Delta giữa record liền kề |
| `increase()` | 0.71.0+ | Cumulative non-negative difference, xử lý reset/wrap |

Phiên bản Flux đi kèm từng bản InfluxDB OSS 2.x có thể khác nhau. Kiểm tra ma trận Flux/InfluxDB của đúng bản triển khai nếu một hàm hoặc tham số không được nhận diện. Không suy ra version Flux chỉ từ cú pháp query hoặc phiên bản Telegraf.

Bài này dùng Flux trên InfluxDB 2.x. Không mặc định các hàm Flux có cùng API trên InfluxDB 3 Core hoặc SQL/InfluxQL. Với InfluxDB 3, cần dùng ngôn ngữ và API được sản phẩm hỗ trợ; bài này không thay thế cách tính counter bằng SQL.

## 15. Bài tập và lời giải

### Bài 1 — Chọn hàm cho RAM used

Field `memory_used_bytes` thay đổi 4 GiB → 5 GiB → 4,5 GiB. Cần biết RAM tăng/giảm bao nhiêu mỗi phút.

**Đáp án:** dùng `difference()` để lấy delta hoặc `derivative(unit: 1m)` để lấy tốc độ. Giữ giá trị âm vì RAM giảm là thay đổi hợp lệ. Không dùng `increase()`.

### Bài 2 — Counter reset

Counter `requests_total` có các giá trị 100, 130, 170, 5, 25. Hãy tính mức tăng từng khoảng sau reset.

**Đáp án:** mức tăng là 30, 40, 5, 20. Có thể dùng `difference(nonNegative: true, initialZero: true)` để giả định reset về 0, hoặc dùng `increase()` rồi `difference()` để lấy các delta sau chuẩn hóa.

### Bài 3 — Tính rate mỗi giây

Counter tăng từ 1.000 lên 1.900 trong 30 giây, không có reset.

**Đáp án:** rate trung bình là \((1900-1000)/30 = 30\) đơn vị/giây. Flux dùng `derivative(unit: 1s)` trên chuỗi đã normalize nếu counter có khả năng reset.

### Bài 4 — Tại sao increase bắt đầu bằng 0?

Một table có counter đầu tiên là 50.000 rồi tăng lên 50.020.

**Đáp án:** `increase()` đặt mẫu đầu tiên làm baseline 0 và output mẫu tiếp theo là 20. Hàm đo mức tăng từ mẫu đầu tiên của input range, không trả lại giá trị counter tuyệt đối 50.000.

### Bài 5 — Tại sao cần sample trước cửa sổ?

Bạn muốn tính request rate từ 10:00 nhưng query range cũng bắt đầu đúng 10:00. Sample gần nhất trước đó là 09:59:50.

**Đáp án:** mở rộng range để lấy sample 09:59:50, chạy `increase()`/`derivative()` rồi lọc output từ 10:00. Nếu không có predecessor, rate đầu cửa sổ không thể tính từ một mẫu đơn lẻ.

### Câu hỏi tự kiểm tra

1. **difference() trả gì?** Hiệu giữa giá trị hiện tại và giá trị liền trước trong cùng table.
2. **difference() mặc định giữ record đầu không?** Không; output mặc định có \(n-1\) record.
3. **keepFirst: true làm gì?** Giữ record đầu với giá trị difference null.
4. **nonNegative: true xử lý delta âm thế nào?** Trả null cho chênh lệch âm.
5. **initialZero: true có tác dụng gì?** Khi kết hợp nonNegative, dùng 0 làm baseline nếu giá trị mới nhỏ hơn giá trị trước.
6. **derivative() khác difference() ở đâu?** Chia delta cho khoảng thời gian và chuẩn hóa theo unit.
7. **unit mặc định của derivative() là gì?** 1 giây.
8. **derivative() giả định dữ liệu có thứ tự nào?** Theo timestamp tăng dần trong table.
9. **increase() trả tổng hay rate?** Tổng tích lũy của các delta không âm đã chuẩn hóa.
10. **Vì sao increase() phù hợp counter?** Nó xử lý các lần giảm do reset/wrap theo giả định reset về 0.
11. **increase() có khôi phục được lượng tăng giữa hai lần scrape khi process restart không?** Không; dữ liệu không được quan sát không thể suy ra.
12. **Có dùng increase() cho temperature hoặc queue depth không?** Không nên; đây là gauge có thể giảm hợp lệ.
13. **Vì sao phải giữ group key theo host/device?** Tránh tính chênh lệch giữa các counter độc lập.
14. **Vì sao cần sample trước time range?** Hàm sai phân cần predecessor; nếu thiếu, delta đầu cửa sổ bị mất.
15. **Pipeline phổ biến để tính request/s qua reset?** Lọc counter → increase() → derivative(unit: 1s).

## 16. Tài liệu tham khảo chính thức

- [Flux — difference() function](https://docs.influxdata.com/flux/v0/stdlib/universe/difference/).
- [Flux — derivative() function](https://docs.influxdata.com/flux/v0/stdlib/universe/derivative/).
- [Flux — increase() function](https://docs.influxdata.com/flux/v0/stdlib/universe/increase/).
- [InfluxDB OSS 2.x — Calculate the increase](https://docs.influxdata.com/influxdb/v2/query-data/flux/increase/).
- [Flux — Work with Prometheus counters](https://docs.influxdata.com/flux/v0/prometheus/metric-types/counter/).
- [Flux — Flux versions in InfluxDB](https://docs.influxdata.com/influxdb/v2/reference/flux/versions/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).

**Ghi nhớ:** `difference()` trả delta; `derivative()` trả delta theo thời gian; `increase()` cộng dồn các delta không âm để chuẩn hóa counter qua reset. Gauge cần giữ cả mức giảm; counter cần xử lý reset trước khi tính rate. Luôn lọc đúng field, giữ riêng từng series, bảo đảm thứ tự timestamp và lấy thêm sample predecessor khi cửa sổ query bắt đầu giữa chuỗi dữ liệu.
