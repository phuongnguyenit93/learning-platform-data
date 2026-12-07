# stateDuration(), stateCount() và phân tích trạng thái

> **Chương:** Flux nâng cao (2.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài này dùng Flux để phân tích những chuỗi trạng thái liên tiếp trong metrics và events: thiết bị đang bình thường hay cảnh báo, cửa đang mở hay đóng, dịch vụ đang healthy hay failed, máy đang idle hay busy. Trọng tâm là hai câu hỏi: trạng thái đã kéo dài bao lâu và trạng thái đó đã xuất hiện liên tiếp bao nhiêu bản ghi.

Trong dữ liệu chuỗi thời gian, một giá trị đơn lẻ thường chưa đủ để hiểu tình trạng vận hành. Một server báo `critical` một lần có thể chỉ là spike ngắn; server báo `critical` trong 10 mẫu liên tiếp hoặc suốt 5 phút là tín hiệu khác. `stateCount()` đếm số bản ghi liên tiếp thỏa điều kiện, còn `stateDuration()` cộng khoảng thời gian giữa các bản ghi liên tiếp thỏa điều kiện.

Hai hàm làm việc theo từng bảng Flux. Vì vậy, phải xác định đúng thiết bị/đối tượng bằng group key và sắp xếp dữ liệu theo thời gian trước khi phân tích. Nếu trộn nhiều thiết bị vào cùng bảng, hoặc lọc mất các hàng thể hiện trạng thái chuyển tiếp, kết quả có thể sai dù cú pháp vẫn hợp lệ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả state bằng một predicate trả về `true` hoặc `false` cho mỗi record.
2. Phân biệt số bản ghi liên tiếp với thời lượng trạng thái liên tiếp.
3. Dùng `stateCount()` để đếm số lần đo liên tục thỏa một điều kiện.
4. Dùng `stateDuration()` để tính thời gian cộng dồn giữa các record thỏa điều kiện.
5. Dùng `stateTracking()` khi cần đồng thời count và duration trong cùng pipeline.
6. Chia stream theo thiết bị/host, sắp xếp theo timestamp và tránh trộn state của nhiều đối tượng.
7. Nhận diện ảnh hưởng của dữ liệu thiếu, khoảng lấy mẫu không đều, ranh giới `range()` và predicate lỗi.
8. Dùng kết quả để phát hiện sự cố kéo dài, số lần kiểm tra lỗi liên tiếp và thời gian thiết bị ở một trạng thái.

## 2. Phân tích trạng thái trong chuỗi thời gian

### 2.1. State là điều kiện trên từng record

Một state được định nghĩa bởi predicate `fn`. Predicate nhận record hiện tại `r` và trả về boolean.

Ví dụ trạng thái nhiệt độ cao:

~~~flux
fn: (r) => r._value >= 85.0
~~~

Ví dụ trạng thái máy đang bận:

~~~flux
fn: (r) => r.machine_state == "busy"
~~~

Ví dụ trạng thái dịch vụ lỗi:

~~~flux
fn: (r) => r.health == "failed"
~~~

Mỗi record được phân loại là:

- `true`: record thuộc trạng thái đang theo dõi.
- `false`: record không thuộc trạng thái đó; chuỗi liên tiếp được reset.
- Predicate phát sinh lỗi: record có thể bị loại khỏi kết quả và không tham gia bộ đếm/trạng thái.

Predicate có thể dựa trên field, tag hoặc nhiều cột trong record. Với dữ liệu dạng long trong InfluxDB, cần filter đúng measurement và field trước, rồi dùng `_value` làm giá trị để kiểm tra.

### 2.2. Ví dụ vận hành

Giả sử hệ thống kiểm tra health của ba máy chủ mỗi phút. Field `state` có các giá trị `healthy`, `warning` và `critical`.

| Thời điểm | Host | State |
| --- | --- | --- |
| 10:00 | api-01 | healthy |
| 10:01 | api-01 | critical |
| 10:02 | api-01 | critical |
| 10:03 | api-01 | critical |
| 10:04 | api-01 | healthy |

Có hai cách nhìn:

- **Theo số lần kiểm tra:** api-01 có ba record `critical` liên tiếp.
- **Theo thời gian:** từ record critical đầu tiên lúc 10:01 đến record critical tiếp theo lúc 10:03, trạng thái được quan sát liên tiếp qua 2 phút.

Nếu cần cảnh báo khi có ít nhất ba lần kiểm tra critical liên tiếp, dùng state count. Nếu cần cảnh báo khi critical kéo dài ít nhất 120 giây, dùng state duration. Hai điều kiện có thể cho kết quả khác nhau khi lịch lấy mẫu không đều.

### 2.3. Phân biệt state, transition và event

`stateCount()` và `stateDuration()` không trực tiếp đếm số lần chuyển trạng thái. Chúng theo dõi chuỗi record thỏa một predicate.

Ví dụ chuỗi:

~~~text
healthy -> critical -> critical -> critical -> healthy -> critical
~~~

Predicate `state == "critical"` tạo chuỗi boolean:

~~~text
false -> true -> true -> true -> false -> true
~~~

Kết quả count:

~~~text
-1 -> 1 -> 2 -> 3 -> -1 -> 1
~~~

Kết quả duration (đơn vị phụ thuộc cấu hình):

~~~text
-1 -> 0 -> +delta -> +delta -> -1 -> 0
~~~

Nếu mục tiêu là đếm số lần trạng thái thay đổi từ healthy sang critical, cần phân tích transition (ví dụ so sánh state hiện tại với state trước đó). Không diễn giải tổng số record có stateCount lớn hơn 0 thành số lần chuyển trạng thái.

## 3. So sánh stateDuration(), stateCount() và stateTracking()

### 3.1. Bảng so sánh

| Hàm | Đo lường | Record true đầu tiên | Record true liên tiếp | Record false |
| --- | --- | ---: | --- | ---: |
| `stateCount()` | Số record liên tiếp | 1 | Tăng 1 mỗi record | -1 và reset |
| `stateDuration()` | Thời gian cộng dồn | 0 | Cộng delta thời gian giữa record hiện tại và record trước | -1 và reset |
| `stateTracking()` | Count và duration cùng lúc | Count = 1, duration = 0 | Cập nhật cả hai | Cả hai = -1 |

Các giá trị `-1` là sentinel có nghĩa record hiện tại không thuộc state đang theo dõi. Chúng không phải số lượng âm hoặc thời lượng âm theo nghiệp vụ. Khi dùng kết quả cho dashboard hoặc alert, hãy xử lý `-1` như “không ở state này”.

### 3.2. Khi nào chọn hàm nào?

- Dùng `stateCount()` khi số lần kiểm tra liên tiếp quan trọng hơn thời gian, ví dụ 3 lần probe thất bại liên tiếp.
- Dùng `stateDuration()` khi cần thời gian liên tiếp của trạng thái, ví dụ thiết bị ở critical ít nhất 5 phút.
- Dùng `stateTracking()` khi muốn một pipeline thêm cả cột số mẫu và cột thời lượng, giúp đối chiếu “bao nhiêu mẫu” với “bao nhiêu thời gian”.
- Dùng truy vấn transition riêng khi cần timestamp bắt đầu/kết thúc event hoặc đếm số lần state đổi từ giá trị A sang B.

### 3.3. Chú ý về khả năng hỗ trợ stateDuration() trong InfluxDB

Tài liệu Flux hiện có một điểm không nhất quán cần biết trước khi triển khai:

- Trang hướng dẫn **Monitor states của InfluxDB OSS v2** vẫn đưa ví dụ dùng `stateDuration()`.
- Nhưng trang tham chiếu hàm `stateDuration()` hiện ghi rõ rằng không có phiên bản InfluxDB nào hỗ trợ hàm này.

Vì vậy, không nên suy luận chỉ từ việc hàm có trong Flux standard library rằng nó chắc chắn được nạp trong mọi bản InfluxDB OSS 2.x. Hãy chạy smoke test trên đúng server build trước khi dùng trong production. Nếu runtime báo không tìm thấy hàm hoặc không hỗ trợ, kiểm tra `stateTracking()` như lựa chọn kết hợp count/duration; hàm này có tham số riêng và được mô tả trong Flux reference. `stateCount()` có trang hỗ trợ riêng cho các phiên bản InfluxDB OSS.

Bài vẫn giải thích `stateDuration()` để bạn hiểu semantics của state-duration và đọc các pipeline Flux hiện có; các ví dụ vận hành ưu tiên thêm phần thay thế bằng `stateTracking()` để có phương án kiểm chứng.

## 4. stateCount(): đếm số record liên tiếp trong một state

### 4.1. Cú pháp và tham số

~~~flux
data
    |> stateCount(
        fn: (r) => r._value == "critical",
        column: "critical_count",
    )
~~~

| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `fn` | Predicate xác định record có thuộc state hay không | Bắt buộc |
| `column` | Tên cột mới chứa số đếm liên tiếp | `"stateCount"` |
| `tables` | Stream đầu vào | Được truyền qua pipe |

`stateCount()` không nhận tham số thời gian. Nó tăng theo số record liên tiếp thỏa predicate, không tăng theo số giây giữa các record.

### 4.2. Ví dụ đếm ba lần probe lỗi liên tiếp

~~~flux
from(bucket: "ops")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "service_health" and
        r._field == "state"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(
        fn: (r) => r._value == "failed",
        column: "failed_checks",
    )
~~~

Mỗi host có một bảng riêng. Khi record của host là `failed`, cột `failed_checks` lần lượt nhận 1, 2, 3... Khi record chuyển sang `healthy` hoặc state khác, cột nhận -1 và chuỗi failed liên tiếp được reset.

Lọc measurement và field trước khi gọi hàm là cần thiết. Tuy nhiên, không filter riêng `_value == "failed"` trước `stateCount()`, vì như vậy các record healthy/warning sẽ biến mất và hàm không còn nhìn thấy điểm reset.

### 4.3. Ví dụ kết quả

| _time | _value (state) | failed_checks |
| --- | --- | ---: |
| 10:00 | healthy | -1 |
| 10:01 | failed | 1 |
| 10:02 | failed | 2 |
| 10:03 | failed | 3 |
| 10:04 | healthy | -1 |
| 10:05 | failed | 1 |
| 10:06 | failed | 2 |

Có thể dùng kết quả để lọc các lần kiểm tra đạt ngưỡng:

~~~flux
data
    |> stateCount(
        fn: (r) => r._value == "failed",
        column: "failed_checks",
    )
    |> filter(fn: (r) => r.failed_checks >= 3)
~~~

Kết quả chỉ còn các record failed từ lần thứ ba liên tiếp trở đi. Nếu muốn chỉ phát một cảnh báo ở đúng thời điểm chạm ngưỡng, cần thêm bước phát hiện transition `failed_checks` từ dưới 3 sang 3; nếu không, query sẽ trả mọi record tiếp theo trong cùng đợt lỗi.

### 4.4. StateCount đếm record, không đếm thời gian

Giả sử hai lần kiểm tra failed cách nhau 10 giây hoặc 10 phút, `stateCount()` đều tăng thêm 1. Vì vậy, ba lần thất bại liên tiếp không đồng nghĩa dịch vụ lỗi liên tục trong ba phút.

Dùng count khi nguồn phát mẫu ổn định và số lần quan sát là tiêu chí. Nếu khoảng lấy mẫu thay đổi hoặc bị trễ, kết hợp thêm thời gian giữa các record để tránh hiểu nhầm số lần liên tiếp thành thời lượng.

## 5. stateDuration(): cộng thời gian của các record liên tiếp thỏa điều kiện

### 5.1. Cú pháp và tham số

~~~flux
data
    |> stateDuration(
        fn: (r) => r._value == "critical",
        column: "critical_seconds",
        unit: 1s,
        timeColumn: "_time",
    )
~~~

| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `fn` | Predicate xác định state | Bắt buộc |
| `column` | Cột integer chứa duration theo unit | `"stateDuration"` |
| `timeColumn` | Cột time dùng để tính khoảng cách giữa record | `"_time"` |
| `unit` | Đơn vị thời gian của kết quả | `1s` |
| `tables` | Stream đầu vào | Được truyền qua pipe |

Các đơn vị thường dùng: `1ms`, `1s`, `1m`, `1h`, `1d`. Kết quả là số nguyên theo unit đã chọn. Ví dụ `unit: 1s` trả số giây; `unit: 1m` trả số phút.

### 5.2. Cách tính duration

Với các record liên tiếp thỏa predicate:

1. Record true đầu tiên nhận 0 vì chưa có record trước đó trong cùng state để tính delta.
2. Record true tiếp theo cộng khoảng thời gian từ timestamp record trước.
3. Mỗi record true tiếp tục cộng delta giữa hai timestamp liên tiếp.
4. Record false nhận -1 và reset bộ tích lũy.
5. Khi state bắt đầu lại sau một record false, record true đầu tiên của chuỗi mới lại nhận 0.

Ví dụ lấy mẫu mỗi phút:

| Thời điểm | State | critical_seconds |
| --- | --- | ---: |
| 10:00 | healthy | -1 |
| 10:01 | critical | 0 |
| 10:02 | critical | 60 |
| 10:03 | critical | 120 |
| 10:04 | healthy | -1 |
| 10:05 | critical | 0 |

Ở 10:03, hệ thống đã có hai phút giữa record critical đầu tiên và record critical hiện tại. Giá trị 120 không phải tổng thời gian tồn tại trong cả ngày; nó chỉ là thời lượng cộng dồn trong chuỗi liên tiếp hiện tại nằm trong tập record được truy vấn.

### 5.3. Ví dụ tìm thiết bị quá nhiệt liên tục

Nếu field `temperature_c` là số, predicate có thể kiểm tra ngưỡng:

~~~flux
from(bucket: "factory")
    |> range(start: -2h)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "temperature_c"
    )
    |> group(columns: ["device_id"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r._value >= 85.0,
        column: "overheat_seconds",
        unit: 1s,
    )
    |> filter(fn: (r) => r.overheat_seconds >= 300)
~~~

Pipeline trên nhằm tìm các record mà chuỗi quan sát liên tiếp có nhiệt độ từ 85°C trở lên đã tích lũy ít nhất 300 giây. Trên runtime không hỗ trợ `stateDuration()`, thay bằng `stateTracking()` với `durationColumn` và `durationUnit` tương ứng.

### 5.4. Duration không phải thời gian chính xác của một event nếu lấy mẫu thưa

Giả sử cảm biến ghi critical lúc 10:00 và lần tiếp theo lúc 10:10 vẫn critical. `stateDuration()` cộng 600 giây giữa hai record. Điều này giả định state vẫn giữ nguyên trong toàn bộ khoảng đó.

Nếu cảm biến thực tế đã trở về healthy lúc 10:02 rồi lại critical lúc 10:09, dữ liệu chỉ có hai mẫu không thể cho biết các transition đã xảy ra. Kết quả 600 giây là thời lượng suy ra từ hai lần quan sát, không phải bằng chứng trạng thái liên tục không gián đoạn.

Với yêu cầu SLA hoặc kiểm toán cần thời điểm chuyển trạng thái chính xác, phải thu thập event transition đầy đủ hoặc tăng tần suất lấy mẫu. Không dùng state duration để khẳng định độ chính xác cao hơn dữ liệu nguồn.

## 6. stateTracking(): tính count và duration trong cùng một pipeline

### 6.1. Khi nào nên dùng?

`stateTracking()` theo dõi cả số record liên tiếp và thời lượng liên tiếp thỏa predicate. Đây là lựa chọn hữu ích khi cần kiểm tra đồng thời:

- Có bao nhiêu lần probe failed liên tiếp?
- Chuỗi failed đã kéo dài bao nhiêu giây?
- Một cảnh báo có đủ cả điều kiện số lần và thời lượng hay chưa?

### 6.2. Cú pháp

~~~flux
data
    |> stateTracking(
        fn: (r) => r._value == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
        timeColumn: "_time",
    )
~~~

| Tham số | Ý nghĩa |
| --- | --- |
| `fn` | Predicate xác định state |
| `countColumn` | Tên cột chứa số record liên tiếp; bỏ qua nếu không cần count |
| `durationColumn` | Tên cột chứa duration; bỏ qua nếu không cần duration |
| `durationUnit` | Đơn vị duration, mặc định `1s` |
| `timeColumn` | Cột thời gian dùng tính delta, mặc định `_time` |

Nếu chỉ khai báo `countColumn`, hàm chỉ tạo count. Nếu chỉ khai báo `durationColumn`, hàm chỉ tạo duration. Khi predicate false, cột count/duration đã khai báo nhận -1.

### 6.3. Ví dụ cảnh báo kết hợp

~~~flux
from(bucket: "ops")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "service_health" and
        r._field == "state"
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r._value == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
    |> filter(fn: (r) =>
        r.critical_samples >= 3 and
        r.critical_seconds >= 120
    )
~~~

Một record chỉ vượt ngưỡng khi vừa có ít nhất ba mẫu critical liên tiếp, vừa có duration ít nhất 120 giây. Điều này giúp tránh cảnh báo do một spike ngắn hoặc một mẫu lỗi đơn lẻ. Ngưỡng thực tế phải dựa trên interval thu thập và yêu cầu vận hành.


## 7. Group key và thứ tự thời gian quyết định kết quả

### 7.1. Tính riêng cho từng thiết bị

Các hàm state chạy trên từng bảng đầu vào. Nếu stream có nhiều host, hãy group theo khóa định danh của đối tượng cần theo dõi:

~~~flux
data
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(fn: (r) => r.state == "failed")
~~~

Nếu một host có nhiều service độc lập, dùng `["host", "service"]`. Nếu cảm biến có nhiều kênh, group theo `["device_id", "sensor_id"]`. Không group chỉ theo host nếu nhiều chuỗi state độc lập sẽ bị trộn với nhau.

### 7.2. Sắp xếp tăng dần theo timestamp

`stateDuration()` cần delta thời gian giữa các record; `stateCount()` cần thứ tự record để biết chuỗi liên tiếp. Vì vậy, hãy sắp xếp tăng dần theo time:

~~~flux
data
    |> group(columns: ["device_id"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "busy",
        countColumn: "busy_samples",
        durationColumn: "busy_seconds",
        durationUnit: 1s,
    )
~~~

Nếu sort giảm dần, record mới nhất sẽ đứng trước record cũ hơn; chuỗi state và phép tính delta không còn phản ánh tiến trình thời gian theo hướng mong muốn. Nếu group sau khi sort, cần sort lại sau group vì thay đổi group key có thể làm thay đổi thứ tự hàng.

### 7.3. Không filter bỏ các record thể hiện trạng thái khác

Ví dụ sau là sai nếu mục tiêu là reset chuỗi critical khi thiết bị trở lại healthy:

~~~flux
data
    |> filter(fn: (r) => r.state == "critical")
    |> stateCount(fn: (r) => r.state == "critical")
~~~

Bước filter loại mọi record healthy/warning. State function chỉ nhìn thấy các record critical còn lại và có thể coi chúng là một chuỗi liên tục dù giữa chúng từng có trạng thái khác.

Cách đúng là chỉ filter theo measurement, thiết bị, field và time range; giữ tất cả giá trị state rồi để predicate trong state function quyết định true/false:

~~~flux
data
    |> filter(fn: (r) => r._measurement == "machine_health")
    |> group(columns: ["device_id"])
    |> sort(columns: ["_time"])
    |> stateCount(fn: (r) => r.state == "critical")
~~~

Với dữ liệu line protocol dạng long, nếu state được lưu trong một field riêng, filter `_field` đó nhưng không filter `_value` theo state mục tiêu trước khi gọi hàm.

## 8. Dataset thực hành: hai API servers

### 8.1. Dữ liệu đầu vào

Ta theo dõi trạng thái dịch vụ của hai host. Host api-01 có một khoảng lấy mẫu cách nhau hai phút giữa 10:02 và 10:04; api-02 có khoảng cách hai phút giữa 10:03 và 10:05.

| Thời điểm UTC | host | state |
| --- | --- | --- |
| 2025-01-01 00:00 | api-01 | healthy |
| 2025-01-01 00:01 | api-01 | critical |
| 2025-01-01 00:02 | api-01 | critical |
| 2025-01-01 00:04 | api-01 | critical |
| 2025-01-01 00:05 | api-01 | healthy |
| 2025-01-01 00:06 | api-01 | critical |
| 2025-01-01 00:00 | api-02 | critical |
| 2025-01-01 00:01 | api-02 | critical |
| 2025-01-01 00:02 | api-02 | healthy |
| 2025-01-01 00:03 | api-02 | critical |
| 2025-01-01 00:05 | api-02 | critical |

### 8.2. Tạo stream bằng array.from()

~~~flux
import "array"

sample = array.from(rows: [
    {_time: time(v: "2025-01-01T00:00:00Z"), host: "api-01", state: "healthy"},
    {_time: time(v: "2025-01-01T00:01:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:02:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:04:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:05:00Z"), host: "api-01", state: "healthy"},
    {_time: time(v: "2025-01-01T00:06:00Z"), host: "api-01", state: "critical"},
    {_time: time(v: "2025-01-01T00:00:00Z"), host: "api-02", state: "critical"},
    {_time: time(v: "2025-01-01T00:01:00Z"), host: "api-02", state: "critical"},
    {_time: time(v: "2025-01-01T00:02:00Z"), host: "api-02", state: "healthy"},
    {_time: time(v: "2025-01-01T00:03:00Z"), host: "api-02", state: "critical"},
    {_time: time(v: "2025-01-01T00:05:00Z"), host: "api-02", state: "critical"},
])

sample
~~~

### 8.3. Chạy stateTracking()

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
~~~

Kết quả mong đợi:

| host | _time | state | critical_samples | critical_seconds |
| --- | --- | --- | ---: | ---: |
| api-01 | 00:00 | healthy | -1 | -1 |
| api-01 | 00:01 | critical | 1 | 0 |
| api-01 | 00:02 | critical | 2 | 60 |
| api-01 | 00:04 | critical | 3 | 180 |
| api-01 | 00:05 | healthy | -1 | -1 |
| api-01 | 00:06 | critical | 1 | 0 |
| api-02 | 00:00 | critical | 1 | 0 |
| api-02 | 00:01 | critical | 2 | 60 |
| api-02 | 00:02 | healthy | -1 | -1 |
| api-02 | 00:03 | critical | 1 | 0 |
| api-02 | 00:05 | critical | 2 | 120 |

Ở api-01, khoảng từ 00:02 đến 00:04 là 120 giây nên duration tăng từ 60 lên 180. Ở api-02, khoảng từ 00:03 đến 00:05 là 120 giây nên duration tăng từ 0 lên 120. State function dùng timestamp thực tế thay vì giả định mọi lần lấy mẫu cách nhau đúng một phút.

Kết quả không chứng minh state chắc chắn không đổi giữa hai timestamp cách nhau hai phút. Nó chỉ cộng delta giữa hai lần quan sát cùng thỏa predicate.

### 8.4. Đối chiếu riêng stateCount() và stateDuration()

Nếu runtime hỗ trợ cả hai hàm riêng:

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(
        fn: (r) => r.state == "critical",
        column: "critical_samples",
    )
~~~

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r.state == "critical",
        column: "critical_seconds",
        unit: 1s,
    )
~~~

Hai kết quả phải khớp với hai cột tương ứng của `stateTracking()` nếu các hàm đều có mặt trong runtime và cùng xử lý một stream giống nhau. Đây cũng là cách smoke test khả năng hỗ trợ của đúng bản InfluxDB trước khi đưa hàm vào query production.

## 9. Diễn giải kết quả để phân tích vận hành

### 9.1. Phát hiện lỗi theo số lần kiểm tra

Ví dụ: cảnh báo khi có ba lần health check failed liên tiếp:

~~~flux
data
    |> stateCount(
        fn: (r) => r.state == "failed",
        column: "failed_count",
    )
    |> filter(fn: (r) => r.failed_count >= 3)
~~~

Dùng khi nguồn gửi record đều đặn và quy tắc nghiệp vụ dựa trên số lần thất bại. Nếu probe chạy mỗi 30 giây, ba lần failed liên tiếp là ba lần quan sát; không tự suy ra sự cố đã kéo dài chính xác 90 giây.

### 9.2. Phát hiện trạng thái critical kéo dài

Ví dụ: cảnh báo khi critical được quan sát liên tiếp ít nhất 5 phút:

~~~flux
data
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_count",
        durationColumn: "critical_duration",
        durationUnit: 1s,
    )
    |> filter(fn: (r) => r.critical_duration >= 300)
~~~

Nếu dùng `stateDuration()` thay thế, đặt `unit: 1s` và lọc cột duration tương ứng. Ngưỡng 300 giây chỉ là ví dụ; cần đặt theo SLO, chu kỳ ingest và độ trễ cảnh báo chấp nhận được.

### 9.3. Theo dõi nhiều state

Nếu cần theo dõi riêng `critical` và `warning`, có thể dùng hai cặp cột độc lập:

~~~flux
data
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_count",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
    |> stateTracking(
        fn: (r) => r.state == "warning",
        countColumn: "warning_count",
        durationColumn: "warning_seconds",
        durationUnit: 1s,
    )
~~~

Khi record là critical, cột critical có count/duration; cột warning nhận -1. Khi record là warning, điều ngược lại xảy ra. Cách này phù hợp khi muốn theo dõi các state mục tiêu riêng rẽ; nó không tự phân loại toàn bộ state thành một chuỗi event transition duy nhất.

### 9.4. State duration khác tổng thời gian trong một ngày

Nếu một thiết bị có ba đợt critical trong ngày, `stateDuration()` reset sau mỗi lần false. Nó không cộng tổng thời lượng của cả ba đợt vào một số duy nhất. Muốn tổng thời gian critical trong ngày, cần lấy duration tại cuối mỗi đợt, sau đó tổng hợp các đợt; không cộng toàn bộ giá trị duration ở từng record vì sẽ đếm lặp các phần thời gian trước đó.

Ví dụ một đợt có duration lần lượt 0, 60, 120, 180 giây. Tổng của các giá trị này là 360, nhưng thời lượng đợt chỉ là 180 giây. Chọn record cuối của mỗi run rồi mới cộng duration giữa các run.

## 10. Những giới hạn cần hiểu trước khi dùng trong alert hoặc SLA

### 10.1. range() cắt mất lịch sử trước cửa sổ truy vấn

Nếu truy vấn dùng `range(start: -5m)` và record đầu tiên trong cửa sổ đã là critical, `stateDuration()`/`stateTracking()` khởi tạo duration bằng 0 và count bằng 1 tại record đó. Hàm không tự biết critical đã bắt đầu từ 20 phút trước cửa sổ.

Nếu cần thời lượng thực của state đang tiếp diễn, phải truy vấn đủ dữ liệu trước ranh giới báo cáo để tìm lần chuyển state gần nhất, hoặc duy trì state/checkpoint ở hệ thống khác. Đừng diễn giải duration bắt đầu từ 0 trong cửa sổ truy vấn là state thực sự vừa bắt đầu.

### 10.2. Không có record không có nghĩa là state false

Khi agent ngừng gửi dữ liệu, không có record mới để predicate đánh giá. State function không tự tạo một hàng false khi dữ liệu bị mất. Vì vậy, chuỗi true có thể tiếp tục từ lần quan sát trước sang lần tiếp theo nếu record mới lại thỏa predicate.

Nếu cần phân biệt “state vẫn critical” với “sensor mất liên lạc”, theo dõi khoảng cách giữa timestamps hoặc dùng cơ chế deadman/stale-data riêng. State duration không thay thế giám sát freshness của nguồn.

### 10.3. Khoảng lấy mẫu không đều có thể làm duration bị diễn giải quá mức

StateDuration cộng delta giữa hai record true liền nhau. Nếu giữa hai record có khoảng trống dài, toàn bộ khoảng đó được cộng vào duration. Điều này chỉ đúng khi giả định state không đổi trong thời gian thiếu quan sát.

Đối với máy móc quan trọng, hãy:
- Giữ lịch lấy mẫu ổn định.
- Đặt ngưỡng khoảng trống tối đa mà nghiệp vụ chấp nhận.
- Phát hiện sensor stale riêng.
- Không dùng duration suy ra từ một khoảng gap dài làm bằng chứng tuyệt đối rằng trạng thái giữ nguyên.

### 10.4. Predicate lỗi làm record bị loại

Nếu predicate truy cập cột không tồn tại hoặc ép kiểu sai, phép đánh giá có thể phát sinh lỗi. Record lỗi bị bỏ qua và không làm state reset. Kiểm tra schema, field type và sự tồn tại của cột trước khi chạy state function.

Nếu field có thể null/không tồn tại, viết predicate an toàn theo schema thực tế; đồng thời quyết định riêng cách xử lý bản ghi thiếu. Không giả định null luôn tương đương false.

### 10.5. Record trùng timestamp

Hai record cùng timestamp vẫn là hai record riêng đối với `stateCount()`; count có thể tăng thêm 1. Với duration, delta giữa hai timestamp bằng 0 nên duration không tăng. Nếu duplicate do retry của nguồn, count có thể phóng đại số lần quan sát. Hãy xử lý duplicate ở tầng ingest hoặc chuẩn hóa trước khi tính state.

### 10.6. Reset giữa các bảng và giữa các lần truy vấn

State được tính trong phạm vi bảng và stream hiện tại. Khi một query mới bắt đầu, hàm không lưu bộ đếm liên tục từ lần query trước. Nếu cần trạng thái tích lũy qua nhiều lần chạy task hoặc qua ranh giới cửa sổ, phải đưa lịch sử đủ dài vào query hoặc lưu kết quả/checkpoint ra nơi khác.

## 11. Kiểm thử và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Count luôn bằng 1 | Mỗi bảng chỉ có một record true; group key quá chi tiết; các record false xen giữa | Kiểm tra số bảng và group key; xem dữ liệu state theo thời gian |
| Duration luôn bằng 0 | Mỗi bảng chỉ có một record true; timestamps trùng; query cắt mất chuỗi trước đó | Kiểm tra timestamp và range |
| Count/duration không reset | Filter đã loại record false hoặc state khác | Giữ các record trạng thái khác trong stream |
| Duration tăng bất thường | Khoảng cách lấy mẫu lớn hoặc thiếu dữ liệu | Kiểm tra gap và freshness riêng |
| Host này ảnh hưởng host khác | Group key không chứa định danh thiết bị | Group theo host/device/sensor |
| Kết quả sai thứ tự thời gian | Stream chưa sort tăng dần hoặc sort giảm dần | Sort `_time` sau lần group cuối |
| Hàm không được nhận diện | Flux runtime/edition không hỗ trợ function | Kiểm tra server build; thử `stateTracking()` hoặc `stateCount()` phù hợp |
| Alert lặp lại ở mọi record sau ngưỡng | Query lọc count >= N hoặc duration >= T | Phát hiện điểm chạm ngưỡng thay vì gửi lại mọi record |

### Checklist trước khi đưa vào production

- [ ] Filter đúng measurement, field và thiết bị.
- [ ] Không filter mất các record false/state khác trước state function.
- [ ] Group key xác định đúng một đối tượng trạng thái.
- [ ] Sort tăng dần theo time sau bước group cuối cùng.
- [ ] Predicate được kiểm tra trên mọi kiểu dữ liệu có thể xuất hiện.
- [ ] Xác định ngưỡng count hay duration phù hợp với tần suất ingest.
- [ ] Kiểm tra range có chứa điểm bắt đầu thực của state hay không.
- [ ] Theo dõi missing/stale data độc lập với state.
- [ ] Smoke-test function trên đúng phiên bản Flux/InfluxDB.
- [ ] Đối soát kết quả với vài chuỗi trạng thái có đáp án biết trước.

## 12. Bài lab: phân tích chuỗi critical của hai host

Thực hiện lab với `sample` ở mục 8.2.

### Bước 1: kiểm tra record và thứ tự

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

Xác nhận có hai bảng, một bảng cho api-01 và một bảng cho api-02; timestamp tăng dần trong mỗi bảng.

### Bước 2: tính count

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateCount(
        fn: (r) => r.state == "critical",
        column: "critical_samples",
    )
~~~

Đối chiếu api-01 có chuỗi critical dài nhất ba record; api-02 có hai chuỗi, mỗi chuỗi hai record.

### Bước 3: tính duration

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateDuration(
        fn: (r) => r.state == "critical",
        column: "critical_seconds",
        unit: 1s,
    )
~~~

Nếu function không khả dụng trên runtime, dùng stateTracking với `durationColumn` và `durationUnit` tương ứng.

### Bước 4: tính đồng thời

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
~~~

Đối chiếu với bảng kết quả tại mục 8.3. Đặc biệt kiểm tra hai gap hai phút: api-01 duration 180 giây ở 00:04 và api-02 duration 120 giây ở 00:05.

### Bước 5: lọc đợt lỗi đủ ngưỡng

~~~flux
sample
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
    |> stateTracking(
        fn: (r) => r.state == "critical",
        countColumn: "critical_samples",
        durationColumn: "critical_seconds",
        durationUnit: 1s,
    )
    |> filter(fn: (r) =>
        r.critical_samples >= 3 and
        r.critical_seconds >= 120
    )
~~~

Kết quả chỉ có record api-01 lúc 00:04 trong dataset mẫu. api-01 đã có ba mẫu critical và duration 180 giây; api-02 không đạt ba mẫu liên tiếp. Nếu muốn một cảnh báo duy nhất tại thời điểm chạm ngưỡng, cần thêm logic phát hiện crossing threshold.

## 13. Bài tập tự kiểm tra

### Bài 1 — Đếm chuỗi failed

Một host có state lần lượt: healthy, failed, failed, failed, healthy, failed. Kết quả stateCount cho predicate failed là gì?

**Đáp án:** -1, 1, 2, 3, -1, 1. Record healthy reset chuỗi; lần failed sau đó bắt đầu lại từ 1.

### Bài 2 — Tính duration theo thời gian thực

State lần lượt: ok lúc 00:00, critical lúc 00:01, critical lúc 00:03, critical lúc 00:04, ok lúc 00:05. Với unit 1s, duration của critical là bao nhiêu ở từng record?

**Đáp án:** -1, 0, 120, 180, -1. Khoảng 2 phút từ 00:01 đến 00:03 được cộng đủ 120 giây; khoảng tiếp theo cộng thêm 60 giây.

### Bài 3 — Count và duration có giống nhau không?

Một sensor gửi hai record critical cách nhau 15 phút. StateCount và stateDuration tăng bao nhiêu?

**Đáp án:** StateCount tăng từ 1 lên 2; stateDuration tăng thêm 900 giây nếu unit 1s. Count đếm record, duration đo khoảng cách timestamp.

### Bài 4 — Vì sao phải giữ record healthy?

Query filter chỉ giữ `state == "critical"` trước khi gọi stateCount. Sau đó sensor phát healthy rồi critical. Vì sao count có thể không reset?

**Đáp án:** Record healthy đã bị filter loại bỏ. State function không nhìn thấy record false để reset, nên hai record critical ở hai phía của healthy có thể bị coi là liên tiếp.

### Bài 5 — Nhiều host trong cùng stream

Có 2 host, mỗi host có hai record critical liên tiếp. Nếu không group theo host, điều gì có thể xảy ra?

**Đáp án:** State function có thể xử lý các record trong cùng bảng theo thứ tự chung, làm chuỗi của host này ảnh hưởng host kia. Group theo định danh host trước khi tính state.

### Bài 6 — Query bắt đầu giữa sự cố

Một host đã critical từ 09:50. Query bắt đầu 10:00 và record đầu tiên trong query vẫn critical. StateDuration trả 0 ở record đầu tiên. Vì sao?

**Đáp án:** Hàm không có record trước đó trong stream hiện tại để tính delta. Cần truy vấn thêm lịch sử trước 10:00 hoặc lấy state boundary từ checkpoint khác.

### Bài 7 — Thiếu dữ liệu

Sensor báo critical lúc 10:00, không gửi gì trong 20 phút, rồi báo critical lúc 10:20. Có thể khẳng định sensor critical liên tục 20 phút không?

**Đáp án:** Không. StateDuration có thể cộng 1.200 giây giữa hai record true, nhưng khoảng trống không chứng minh state không đổi. Cần giám sát freshness hoặc có event transition đầy đủ.

### Bài 8 — Chọn hàm

Yêu cầu A: cảnh báo sau ba lần kiểm tra lỗi liên tiếp. Yêu cầu B: cảnh báo khi trạng thái lỗi kéo dài ít nhất 5 phút. Chọn hàm nào?

**Đáp án:** A dùng stateCount; B dùng stateDuration hoặc stateTracking với durationColumn. Nếu cần cả hai điều kiện, dùng stateTracking để tạo đồng thời count và duration.

## 14. Ghi nhớ

- Predicate `fn` xác định record có thuộc state đang theo dõi hay không.
- `stateCount()` đếm record true liên tiếp: record đầu tiên = 1, false = -1 và reset.
- `stateDuration()` cộng delta thời gian giữa các record true liên tiếp: record đầu tiên = 0, false = -1 và reset.
- `stateTracking()` có thể trả count và duration cùng lúc bằng `countColumn`, `durationColumn`, `durationUnit` và `timeColumn`.
- Các hàm chạy theo từng input table. Group theo host/device/sensor rồi sort tăng dần theo `_time`.
- Không filter bỏ các record false trước khi state function chạy; nếu bỏ, chuỗi có thể không reset.
- Count đếm số record; duration cộng thời gian giữa timestamp. Hai đại lượng không thay thế nhau.
- Missing samples không tự trở thành false. Duration qua khoảng trống là suy luận từ hai lần quan sát, không phải bằng chứng state giữ nguyên.
- Query range bắt đầu giữa một state đang diễn ra sẽ khởi tạo lại chuỗi từ record đầu tiên trong range.
- Kiểm tra khả năng hỗ trợ `stateDuration()` trên đúng runtime: tài liệu function và hướng dẫn OSS v2 hiện có mô tả không nhất quán. Cân nhắc `stateTracking()` sau khi smoke-test.
- InfluxDB 3 sử dụng SQL/InfluxQL cho truy vấn; không mặc định pipeline Flux này chạy trên InfluxDB 3.

## Tài liệu tham khảo chính thức

1. [Flux — stateCount() function: predicate, consecutive rows và output column](https://docs.influxdata.com/flux/v0/stdlib/universe/statecount/)
2. [Flux — stateDuration() function: duration, unit, timeColumn và giá trị reset](https://docs.influxdata.com/flux/v0/stdlib/universe/stateduration/)
3. [Flux — stateTracking() function: countColumn, durationColumn và durationUnit](https://docs.influxdata.com/flux/v0/stdlib/universe/statetracking/)
4. [InfluxDB OSS v2 — Monitor states: hướng dẫn stateDuration() và stateCount()](https://docs.influxdata.com/influxdb/v2/query-data/flux/monitor-states/)
5. [Flux — Flux versions in InfluxDB: đối chiếu Flux runtime theo phiên bản](https://docs.influxdata.com/flux/v0/influxdb-versions/)
6. [InfluxDB OSS v1 — Monitor states: ví dụ state duration và state count](https://docs.influxdata.com/influxdb/v1/flux/guides/monitor-states/)

*Tài liệu function hiện mô tả stateDuration() nhưng support note của function này không nhất quán với hướng dẫn Monitor states của InfluxDB OSS v2. Hãy kiểm thử trên đúng bản Flux/InfluxDB triển khai. Bài tập trung vào Flux của InfluxDB 1.x/2.x; không áp dụng mặc định cho InfluxDB 3. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
