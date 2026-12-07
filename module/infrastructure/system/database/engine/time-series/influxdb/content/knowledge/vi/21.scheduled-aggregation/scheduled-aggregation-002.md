# Continuous Query và RESAMPLE trong InfluxDB 1.x

> **Chương:** Tổng hợp định kỳ  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Tạo và vận hành Continuous Query (CQ) bằng InfluxQL trong InfluxDB OSS 1.x; hiểu lịch chạy mặc định, cửa sổ dữ liệu, RESAMPLE EVERY/FOR, xử lý dữ liệu đến trễ, giữ tag khi ghi kết quả và kết hợp CQ với retention policy để downsample. Bài không mô tả Flux Task của InfluxDB 2.x hoặc scheduled query của InfluxDB 3.

## 1. Continuous Query là gì?

**Continuous Query (CQ)** là một truy vấn InfluxQL được InfluxDB OSS 1.x thực thi tự động theo chu kỳ trên dữ liệu thời gian thực. Kết quả truy vấn được ghi vào một measurement đích thông qua mệnh đề `INTO`.

CQ thường được dùng để:

- Downsample metrics có độ phân giải cao thành dữ liệu theo phút, giờ hoặc ngày.
- Tính trước các thống kê thường dùng như mean, min, max, sum và count.
- Giảm chi phí truy vấn dashboard bằng cách đọc dữ liệu tổng hợp.
- Chuyển dữ liệu từ retention policy ngắn hạn sang retention policy dài hạn.
- Tạo lớp dữ liệu đã tổng hợp để phục vụ báo cáo và phân tích xu hướng.

Ví dụ, Telegraf ghi CPU mỗi 10 giây. Một CQ có thể tính trung bình CPU theo từng 5 phút và ghi kết quả sang measurement khác. Dashboard dài hạn chỉ cần đọc các điểm 5 phút thay vì hàng nghìn điểm 10 giây.

CQ là tính năng của InfluxQL trong dòng InfluxDB 1.x. Cú pháp `RESAMPLE` là phần mở rộng của câu lệnh tạo CQ, cho phép tách **tần suất thực thi** khỏi **độ dài cửa sổ dữ liệu được tính lại**.

Sau bài học, người học có thể:

- Giải thích CQ tự chạy và lưu kết quả như thế nào.
- Viết CQ cơ bản với `SELECT`, hàm tổng hợp, `INTO` và `GROUP BY time()`.
- Hiểu lịch chạy và cửa sổ thời gian mặc định.
- Dùng `RESAMPLE EVERY` để thay đổi chu kỳ chạy.
- Dùng `RESAMPLE FOR` để tính lại các khoảng thời gian gần đây.
- Kết hợp `EVERY` và `FOR` để xử lý dữ liệu đến trễ.
- Phân biệt CQ cơ bản với CQ dùng `fill()`.
- Giữ tag trong measurement đích và chọn retention policy đích.
- Backfill dữ liệu cũ bằng truy vấn `SELECT INTO` có time range tường minh.
- Kiểm tra, xóa, thay đổi và giám sát CQ trong InfluxDB OSS 1.x.

## 2. Cấu trúc của một CQ cơ bản

### 2.1. Cú pháp

Cấu trúc cơ bản:

~~~sql
CREATE CONTINUOUS QUERY <cq_name> ON <database_name>
BEGIN
    SELECT <function[s]>
    INTO <destination_measurement>
    FROM <source_measurement>
    [WHERE <tag_or_field_filters>]
    GROUP BY time(<interval>)[, <tag_key[s]>]
END
~~~

Một CQ cơ bản cần có ba thành phần chính trong truy vấn bên trong:

1. Một hoặc nhiều hàm tổng hợp.
2. Mệnh đề `INTO` để ghi kết quả.
3. `GROUP BY time()` để chia dữ liệu thành các khoảng thời gian.

Ví dụ:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m)
END
~~~

CQ `cq_cpu_5m` tính trung bình `usage_idle` theo từng bucket 5 phút và ghi kết quả vào measurement `cpu_5m` trong database `telemetry`.

### 2.2. Vai trò của từng thành phần

| Thành phần | Ý nghĩa |
| --- | --- |
| `cq_cpu_5m` | Tên CQ, dùng để quản lý |
| `ON "telemetry"` | Database chứa CQ và là ngữ cảnh mặc định cho truy vấn |
| `mean("usage_idle")` | Hàm tổng hợp dữ liệu nguồn |
| `AS "mean_usage_idle"` | Tên field trong kết quả |
| `INTO "cpu_5m"` | Measurement nhận dữ liệu tổng hợp |
| `FROM "cpu"` | Measurement nguồn |
| `GROUP BY time(5m)` | Chia dữ liệu thành các bucket 5 phút |

CQ được tạo một lần và tiếp tục chạy tự động theo lịch. Người vận hành không cần gửi lại câu `SELECT` mỗi 5 phút.

### 2.3. CQ không cần WHERE time

Khác với truy vấn InfluxQL chạy thủ công, CQ cơ bản không cần khai báo `WHERE time >= ...` hoặc `WHERE time > ...`.

Khi CQ thực thi, InfluxDB tự tạo time range dựa trên lịch chạy và interval. Mọi time range do người dùng tự ghi trong `WHERE` của CQ đều bị hệ thống bỏ qua.

Có thể dùng `WHERE` để lọc tag hoặc field, ví dụ:

~~~sql
CREATE CONTINUOUS QUERY "cq_edge_cpu_5m" ON "telemetry"
BEGIN
    SELECT mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    WHERE "environment" = 'production'
    GROUP BY time(5m), *
END
~~~

Điều kiện `environment = 'production'` vẫn có ý nghĩa. Không thêm time predicate với kỳ vọng giới hạn cửa sổ CQ; hãy dùng `RESAMPLE FOR` để điều khiển cửa sổ hoặc dùng truy vấn thủ công để backfill.

## 3. Lịch chạy và cửa sổ thời gian mặc định

### 3.1. GROUP BY time quyết định lịch CQ cơ bản

Nếu CQ không có `RESAMPLE`, InfluxDB chạy CQ theo cùng interval với `GROUP BY time()`.

| GROUP BY | Lịch thực thi cơ bản |
| --- | --- |
| `time(1m)` | Mỗi phút |
| `time(5m)` | Mỗi 5 phút |
| `time(30m)` | Mỗi 30 phút |
| `time(1h)` | Mỗi giờ |
| `time(1d)` | Mỗi ngày |

CQ chạy theo các mốc thời gian đã được InfluxDB căn chỉnh sẵn, sử dụng thời gian hiện tại của server. Đây không phải lịch cron tùy ý theo ngày trong tuần hoặc giờ làm việc.

Ví dụ `GROUP BY time(1h)` khiến CQ chạy tại đầu mỗi giờ. Nếu mốc thực thi là 09:00, CQ tính khoảng dữ liệu của giờ vừa kết thúc.

### 3.2. Cửa sổ dữ liệu là khoảng trước thời điểm chạy

Với CQ cơ bản có `GROUP BY time(1h)`, tại thời điểm 09:00 InfluxDB truy vấn khoảng:

~~~text
time >= 08:00:00
time <  09:00:00
~~~

Kết quả được ghi với timestamp của đầu bucket, tức 08:00. Timestamp kết quả không phải thời điểm CQ hoàn tất lúc 09:00.

Ví dụ:

| Thời điểm chạy | Cửa sổ được tính | Timestamp điểm đầu ra |
| --- | --- | --- |
| 09:00 | [08:00, 09:00) | 08:00 |
| 10:00 | [09:00, 10:00) | 09:00 |
| 11:00 | [10:00, 11:00) | 10:00 |

Dùng khoảng nửa mở [start, stop) giúp các bucket liên tiếp không đếm trùng point nằm đúng ranh giới.

### 3.3. CQ chỉ xử lý dữ liệu thời gian thực

CQ hoạt động quanh `now()` và các khoảng thời gian tương đối với lịch hiện tại. Nó không tự quét toàn bộ lịch sử khi vừa được tạo.

Ví dụ, tạo CQ hôm nay với `GROUP BY time(1h)` không khiến InfluxDB tự tổng hợp lại dữ liệu từ tháng trước. CQ chỉ bắt đầu xử lý các cửa sổ thời gian khi lịch chạy của nó diễn ra.

Đối với dữ liệu cũ, phải chạy truy vấn backfill riêng có time range cụ thể. Không nhầm việc tạo CQ với thao tác migrate hoặc tái tính toàn bộ dữ liệu lịch sử.

### 3.4. Offset trong GROUP BY time

Có thể thêm offset vào `time()` để dịch các ranh giới bucket và lịch chạy:

~~~sql
CREATE CONTINUOUS QUERY "cq_shifted_hour" ON "telemetry"
BEGIN
    SELECT mean("temperature_c") AS "mean_temperature_c"
    INTO "temperature_hourly"
    FROM "sensor_readings"
    GROUP BY time(1h, 15m)
END
~~~

CQ này chạy theo chu kỳ một giờ nhưng dịch mốc mặc định thêm 15 phút. Ví dụ lịch có thể chạy lúc 08:15 và tính cửa sổ 07:15–08:15.

Offset không phải tên timezone và cũng không thay thế cấu hình thời gian của server. Nếu báo cáo cần ranh giới theo giờ địa phương, hãy kiểm thử timestamp thực tế của bucket và thống nhất cách diễn giải UTC/local time giữa nguồn dữ liệu và dashboard.

## 4. RESAMPLE: tách lịch chạy và cửa sổ tính toán

### 4.1. Cú pháp nâng cao

Cú pháp CQ nâng cao:

~~~sql
CREATE CONTINUOUS QUERY <cq_name> ON <database_name>
RESAMPLE EVERY <interval> FOR <interval>
BEGIN
    <cq_query>
END
~~~

Trong đó:

- `EVERY` xác định khoảng cách giữa các lần CQ thực thi.
- `FOR` xác định độ dài cửa sổ dữ liệu mà mỗi lần thực thi sẽ truy vấn.
- Có thể dùng riêng `EVERY`, riêng `FOR`, hoặc dùng cả hai.
- Nếu có `RESAMPLE`, phải khai báo ít nhất một trong hai thành phần.

`RESAMPLE` không phải một câu lệnh query độc lập và không thay thế `GROUP BY time()`. Nó điều chỉnh lịch chạy và phạm vi dữ liệu mà CQ tính lại.

### 4.2. Phân biệt ba khoảng thời gian

Một CQ có thể có ba interval khác nhau:

| Interval | Được khai báo ở đâu? | Vai trò |
| --- | --- | --- |
| Bucket interval | `GROUP BY time(5m)` | Độ phân giải của kết quả tổng hợp |
| Execution interval | `RESAMPLE EVERY 1m` | Tần suất CQ chạy |
| Lookback interval | `RESAMPLE FOR 10m` | Khoảng dữ liệu CQ đọc lại mỗi lần |

Ví dụ:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_resample" ON "telemetry"
RESAMPLE EVERY 1m FOR 10m
BEGIN
    SELECT mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m), *
END
~~~

CQ chạy mỗi phút, mỗi lần đọc lại 10 phút gần nhất và tổng hợp theo bucket 5 phút. Vì cửa sổ 10 phút dài hơn chu kỳ chạy một phút, nhiều bucket có thể được tính lại ở các lần chạy liên tiếp.

### 4.3. EVERY điều khiển lịch, không điều khiển độ phân giải

`EVERY 1m` không có nghĩa kết quả được tổng hợp theo một phút. Độ phân giải kết quả vẫn do `GROUP BY time()` quyết định.

Ví dụ:

~~~sql
RESAMPLE EVERY 30m
...
GROUP BY time(1h)
~~~

CQ chạy 30 phút một lần, nhưng kết quả vẫn là aggregate theo bucket một giờ. Trong một giờ đang diễn ra, cùng bucket có thể được tính lại nhiều lần với tập point mới hơn.

### 4.4. FOR điều khiển phạm vi đọc lại

`FOR 90m` có nghĩa mỗi lần CQ chạy sẽ truy vấn dữ liệu trong 90 phút gần nhất, tính từ `now()` của lần thực thi.

Ví dụ lúc 10:00, cửa sổ được đọc là:

~~~text
time >= 08:30
time <  10:00
~~~

Nếu `GROUP BY time(30m)`, CQ có thể ghi lại ba bucket 08:30, 09:00 và 09:30. Lần chạy tiếp theo sẽ có cửa sổ mới và có thể ghi lại một số bucket đã xuất hiện ở lần trước.

### 4.5. Giá trị mặc định khi chỉ khai báo một thành phần

- Nếu chỉ có `EVERY`, CQ dùng lịch thực thi theo `EVERY`; phạm vi dữ liệu mặc định vẫn phải đủ để không bỏ qua bucket giữa các lần chạy.
- Nếu chỉ có `FOR`, CQ chạy theo interval của `GROUP BY time()` và đọc lại phạm vi `FOR`.
- Nếu không có `RESAMPLE`, CQ dùng lịch và cửa sổ cơ bản dựa trên `GROUP BY time()`.

Khi `EVERY` lớn hơn `GROUP BY time()` interval, cửa sổ mặc định được mở rộng theo `EVERY` để không bỏ sót khoảng dữ liệu giữa hai lần chạy. Khi cần xác định chính xác độ dài lookback, khai báo `FOR` tường minh thay vì dựa vào mặc định.

## 5. RESAMPLE EVERY: chạy lại thường xuyên hơn

### 5.1. Ví dụ EVERY ngắn hơn bucket interval

Giả sử nguồn ghi passenger count liên tục và muốn tính trung bình theo giờ. CQ sau chạy mỗi 30 phút:

~~~sql
CREATE CONTINUOUS QUERY "cq_passengers_hourly" ON "transportation"
RESAMPLE EVERY 30m
BEGIN
    SELECT mean("passengers") AS "mean_passengers"
    INTO "average_passengers"
    FROM "bus_data"
    GROUP BY time(1h)
END
~~~

Tại 08:00, CQ xử lý bucket 07:00–08:00. Tại 08:30, CQ chạy lần nữa và xử lý bucket giờ hiện tại 08:00–09:00 với dữ liệu đã có tới thời điểm chạy. Tại 09:00, CQ tiếp tục xử lý bucket 08:00–09:00.

Như vậy bucket 08:00 có thể được ghi hai lần:
- Lần đầu là kết quả tạm tính từ các point có sẵn tới 08:30.
- Lần sau là kết quả được tính lại với point có sẵn tới 09:00.

Trong InfluxDB 1.x, các lần ghi trùng cùng measurement, tag set và timestamp sẽ hợp nhất field set; giá trị field trùng được ghi lại bởi write mới. Đây là cơ chế cho phép CQ cập nhật kết quả tổng hợp của bucket đang mở.

### 5.2. Khi nào dùng EVERY nhỏ hơn GROUP BY?

Dùng khi cần cập nhật dashboard thường xuyên hơn độ phân giải tổng hợp:

- Dashboard theo giờ cần cập nhật mỗi 15 phút.
- Dữ liệu cảm biến đến theo batch và cần hiển thị trung bình giờ tạm thời.
- Một cửa sổ đang mở cần được cập nhật trước khi kết thúc.

Không dùng EVERY quá nhỏ nếu mỗi lần chạy phải đọc và tổng hợp một lượng dữ liệu lớn. CQ có thể tiêu thụ CPU, I/O và ghi lại cùng bucket nhiều lần.

### 5.3. EVERY lớn hơn GROUP BY

Nếu `GROUP BY time(5m)` nhưng `EVERY 10m`, CQ chạy mỗi 10 phút và cửa sổ mặc định bao phủ 10 phút gần nhất để tránh bỏ qua dữ liệu giữa hai lần thực thi.

Ví dụ mỗi lần chạy có thể tạo hai bucket 5 phút. Vì vậy `EVERY` lớn hơn bucket interval không có nghĩa hệ thống chỉ tạo một điểm mỗi lần chạy.

Nếu muốn kiểm soát rõ lookback và chấp nhận việc tính lại chồng lấp, hãy khai báo `FOR` và xác minh bằng truy vấn kết quả trong môi trường thử nghiệm.

## 6. RESAMPLE FOR: tính lại dữ liệu đến trễ

### 6.1. Vì sao cần FOR?

Trong hệ thống thực tế, point có thể đến chậm do:
- Telegraf mất kết nối rồi gửi lại batch.
- Gateway lưu dữ liệu tạm và flush sau khi mạng phục hồi.
- Ứng dụng retry write.
- Một nguồn gửi dữ liệu lịch sử sau khi xử lý offline.
- Hàng đợi ingest bị trễ.

CQ cơ bản chỉ xử lý cửa sổ vừa kết thúc. Nếu point đến sau khi CQ đã chạy, point có thể không được đưa vào aggregate đã ghi. `FOR` cho phép CQ đọc lại một khoảng thời gian gần đây trong các lần chạy tiếp theo.

### 6.2. Ví dụ tính lại 90 phút

~~~sql
CREATE CONTINUOUS QUERY "cq_passengers_resampled" ON "transportation"
RESAMPLE EVERY 1h FOR 90m
BEGIN
    SELECT mean("passengers") AS "mean_passengers"
    INTO "average_passengers"
    FROM "bus_data"
    GROUP BY time(30m)
END
~~~

CQ chạy mỗi giờ, nhưng mỗi lần đọc lại 90 phút gần nhất. Vì bucket là 30 phút, một lần chạy có thể tính lại ba bucket. Các bucket nằm trong vùng chồng lấp sẽ được ghi lại bằng kết quả mới.

Ví dụ:
- Lúc 08:00: đọc 06:30–08:00, ghi các bucket 06:30, 07:00 và 07:30.
- Lúc 09:00: đọc 07:30–09:00, ghi lại 07:30 và ghi thêm 08:00, 08:30.

Bucket 07:30 được tính lại vì nó nằm trong cả hai cửa sổ. Nếu có point đến trễ trong khoảng đó trước lần chạy 09:00, kết quả có thể được cập nhật.

### 6.3. Chọn FOR theo độ trễ ingest

Không có một FOR tối ưu cho mọi hệ thống. Hãy đo:
- Độ trễ bình thường từ source tới InfluxDB.
- Độ trễ lớn nhất trong các đợt mất mạng hoặc retry.
- Chu kỳ CQ.
- Kích thước bucket `GROUP BY time()`.
- Số lượng series và point trong lookback.

Nếu 99,9% dữ liệu đến trong 3 phút, `FOR 10m` có thể là điểm bắt đầu hợp lý để thử nghiệm. Nếu gateway có thể offline hàng giờ, một FOR 10 phút không thể bù được dữ liệu đến sau cửa sổ đó.

FOR càng dài thì khả năng bắt được dữ liệu đến muộn càng cao, nhưng mỗi lần CQ chạy phải đọc và tổng hợp nhiều dữ liệu hơn.

### 6.4. Ràng buộc độ dài FOR

InfluxDB yêu cầu `FOR` phải bằng hoặc lớn hơn:
- `GROUP BY time()` interval.
- `EVERY` interval nếu có khai báo.

Nếu `FOR` ngắn hơn một trong hai khoảng trên, CQ bị từ chối với lỗi cho biết `FOR duration must be >= GROUP BY time duration`.

Ví dụ không hợp lệ:

~~~sql
CREATE CONTINUOUS QUERY "cq_invalid_window" ON "telemetry"
RESAMPLE EVERY 10m FOR 5m
BEGIN
    SELECT mean("usage_idle") INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m)
END
~~~

Ở ví dụ này `FOR` 5m nhỏ hơn `EVERY` 10m nên không đủ bao phủ khoảng giữa hai lần thực thi. Sửa thành `FOR 10m` hoặc dài hơn.

### 6.5. FOR không phải cơ chế backfill vô hạn

`FOR 90m` chỉ đọc lại 90 phút gần nhất ở mỗi lần chạy. Một point đến sau 4 giờ sẽ nằm ngoài cửa sổ đó và không được CQ tự động tính lại.

Đối với dữ liệu trễ vượt lookback, chạy backfill bằng truy vấn thủ công có time range rõ ràng. Không tăng FOR lên nhiều ngày chỉ để bù một lần import lịch sử nếu điều đó khiến CQ production phải quét lượng dữ liệu lớn liên tục.

## 7. Kết hợp EVERY và FOR để cập nhật aggregate

### 7.1. Mô hình cửa sổ chồng lấp

Giả sử:
- `GROUP BY time(5m)`.
- `EVERY 1m`.
- `FOR 15m`.

Mỗi phút CQ chạy một lần và đọc lại 15 phút gần nhất. Mỗi lần có thể tính lại ba bucket 5 phút. Một bucket có thể xuất hiện trong nhiều lần thực thi liên tiếp.

~~~text
Thời điểm chạy:  10:00       10:01       10:02       10:03
Lookback:       [09:45-10:00]
                             [09:46-10:01]
                                         [09:47-10:02]
                                                     [09:48-10:03]

Bucket 5m:       09:45  09:50  09:55  10:00 ...
                 <---- các bucket chồng lấp được tính lại ---->
~~~

Cơ chế này hữu ích khi dữ liệu đến trễ trong một khoảng giới hạn. Khi point mới đến trong lookback, lần chạy kế tiếp có thể tính lại aggregate tương ứng.

### 7.2. Chọn khoảng overlap có chủ đích

Một cách thiết kế ban đầu:
- `EVERY`: tần suất dashboard cần được cập nhật.
- `GROUP BY time()`: độ phân giải aggregate cần lưu.
- `FOR`: độ trễ dữ liệu cần bù cộng với khoảng an toàn.

Ví dụ nếu cần cập nhật dashboard 1 phút một lần, bucket 5 phút, và chấp nhận dữ liệu trễ tối đa 10 phút, có thể thử `EVERY 1m FOR 15m`. Cần benchmark với cardinality và write rate thực tế.

### 7.3. Tác động ghi trùng và idempotency

Các lần chạy chồng lấp ghi lại cùng timestamp bucket và cùng tag set. InfluxDB 1.x xử lý duplicate points bằng cách hợp nhất field set và ghi đè field có cùng key. Vì vậy, CQ có thể cập nhật aggregate của bucket chưa ổn định.

Để kết quả dễ dự đoán:
- Dùng cùng một tên measurement và field cho cùng loại aggregate.
- Giữ tag set nhất quán.
- Tránh để hai CQ khác nhau cùng ghi một field vào cùng destination series/time.
- Không dùng CQ output làm nơi nhập dữ liệu thủ công không theo cùng semantics.
- Theo dõi xem các lần chạy có tạo lượng write amplification quá lớn không.

Nếu hai CQ cùng ghi một field vào cùng điểm đích với công thức khác nhau, kết quả phụ thuộc thứ tự ghi. Hãy tách measurement/field hoặc chỉ định một CQ chịu trách nhiệm cho mỗi aggregate.

## 8. fill() và các bucket không có dữ liệu

### 8.1. CQ cơ bản không hỗ trợ fill

Trong CQ cơ bản, nếu không có point nào rơi vào một time interval, CQ không ghi kết quả cho interval đó. `fill()` trong truy vấn CQ cơ bản bị bỏ qua.

Ví dụ:

~~~sql
CREATE CONTINUOUS QUERY "cq_basic_fill_ignored" ON "telemetry"
BEGIN
    SELECT mean("temperature_c") INTO "temperature_hourly"
    FROM "sensor_readings"
    GROUP BY time(1h) fill(0)
END
~~~

Không dựa vào `fill(0)` trong CQ cơ bản để tạo một hàng có giá trị 0 cho giờ không có dữ liệu.

### 8.2. Dùng FOR để mở rộng phạm vi cho fill()

CQ nâng cao có thể kết hợp `FOR` với `fill()`:

~~~sql
CREATE CONTINUOUS QUERY "cq_hourly_fill" ON "telemetry"
RESAMPLE FOR 2h
BEGIN
    SELECT mean("passengers") AS "mean_passengers"
    INTO "average_passengers"
    FROM "bus_data"
    GROUP BY time(1h) fill(0)
END
~~~

Mỗi lần CQ chạy theo interval `GROUP BY time(1h)` và đọc lại 2 giờ gần nhất. Nếu có ít nhất một point trong toàn bộ FOR range, `fill(0)` có thể tạo kết quả cho bucket thiếu dữ liệu trong phạm vi đó.

Nếu không có bất kỳ point nào trong toàn bộ FOR range, CQ không ghi điểm nào vào measurement đích. Vì vậy `fill()` không đảm bảo tạo time series liên tục khi nguồn hoàn toàn im lặng.

### 8.3. fill(previous) có giới hạn

`fill(previous)` lấy giá trị trước đó trong phạm vi query để điền bucket thiếu. Nếu giá trị trước nằm ngoài time range mà CQ đang truy vấn, nó không thể được dùng để điền.

Không xem `fill(previous)` như một cơ chế giữ trạng thái vô hạn. Với thiết bị mất kết nối, giá trị trước đó có thể đã cũ; hãy đưa tuổi dữ liệu và trạng thái collector vào quy tắc hiển thị/cảnh báo.

### 8.4. Chọn giá trị fill theo semantics

| Loại dữ liệu | Cách xử lý khoảng trống |
| --- | --- |
| Event count | Có thể dùng 0 nếu đã biết nguồn hoạt động và thực sự không có event |
| Gauge như nhiệt độ | Cân nhắc NULL/không có điểm; không tự động thay bằng 0 |
| Trạng thái thiết bị | `fill(previous)` chỉ khi trạng thái cũ còn hiệu lực |
| Counter tăng thêm theo bucket | Không tự điền 0 nếu không biết collector có hoạt động |
| Metric uptime | Cần phân biệt 0% uptime với không có quan sát |

Giá trị fill là quy tắc nghiệp vụ. Không dùng `fill(0)` chỉ để làm đường biểu đồ liền mạch vì có thể biến mất dữ liệu thành số đo 0 giả.

## 9. Giữ tag khi ghi CQ output

### 9.1. INTO mặc định có thể biến tag thành field

Một truy vấn `INTO` thông thường chuyển tag của measurement nguồn thành field trong measurement đích nếu tag không tham gia nhóm kết quả.

Ví dụ CQ:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_without_tags" ON "telemetry"
BEGIN
    SELECT mean("usage_idle") INTO "cpu_hourly"
    FROM "cpu"
    GROUP BY time(1h)
END
~~~

Nếu không nhóm theo tag, kết quả có thể gộp nhiều host và không giữ tag `host` như một tag ở destination. Điều này làm mất khả năng lọc/group theo tag ở lớp dữ liệu tổng hợp.

### 9.2. Dùng GROUP BY * để giữ tag

Để giữ các tag của source trong destination, thêm `*` vào GROUP BY:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_hourly" ON "telemetry"
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle",
        max("usage_idle") AS "max_usage_idle"
    INTO "cpu_hourly"
    FROM "cpu"
    GROUP BY time(1h), *
END
~~~

`GROUP BY time(1h), *` giữ các tag trong từng nhóm tổng hợp, ví dụ host, region và environment. Mỗi tổ hợp tag có aggregate riêng.

Nếu chỉ muốn giữ một số tag, có thể liệt kê tag keys cụ thể sau `time()`:

~~~sql
GROUP BY time(1h), "host", "region"
~~~

Chọn các tag thật sự cần thiết ở destination để tránh tạo quá nhiều series không cần thiết.

### 9.3. Kiểm tra destination sau khi tạo CQ

Sau khi CQ chạy:
- Dùng `SHOW MEASUREMENTS` để xác nhận measurement đích.
- Dùng `SHOW FIELD KEYS FROM "cpu_hourly"` để kiểm tra field output.
- Dùng `SHOW TAG KEYS FROM "cpu_hourly"` để kiểm tra tag keys.
- Query một khoảng thời gian đã biết để so sánh số group với source.

Không chỉ kiểm tra measurement có tồn tại. Hãy xác nhận các tag quan trọng vẫn là tag và không bị chuyển thành field.

## 10. Downsample giữa các retention policy

### 10.1. Tách raw và aggregate

Trong InfluxDB 1.x, một database có thể có nhiều retention policy (RP). Có thể giữ raw data trong RP ngắn hạn và aggregate trong RP dài hạn.

Ví dụ:

~~~sql
CREATE DATABASE "telemetry";

CREATE RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_1y"
ON "telemetry"
DURATION 365d
REPLICATION 1;
~~~

`raw_30d` giữ dữ liệu chi tiết 30 ngày và là RP mặc định. `rollup_1y` giữ dữ liệu tổng hợp trong 365 ngày.

Trong single-node OSS, replication factor thường là 1. Với InfluxDB Enterprise cluster, cần đặt replication phù hợp kiến trúc cụm.

### 10.2. CQ ghi sang retention policy dài hơn

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_to_rollup" ON "telemetry"
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle",
        min("usage_idle") AS "min_usage_idle",
        max("usage_idle") AS "max_usage_idle"
    INTO "telemetry"."rollup_1y"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), *
END
~~~

Đích được fully qualify theo dạng:

~~~text
"database"."retention_policy"."measurement"
~~~

Nếu destination không thuộc RP mặc định, phải chỉ rõ database và RP trong `INTO`. CQ được khai báo trên database nguồn; retention policy đích quyết định thời gian lưu kết quả.

### 10.3. Kết hợp RESAMPLE với raw retention

Nếu dữ liệu đến trễ, có thể dùng CQ có lookback để tính lại aggregate trong RP dài hạn:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_resample" ON "telemetry"
RESAMPLE EVERY 1m FOR 15m
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle",
        count("usage_idle") AS "sample_count"
    INTO "telemetry"."rollup_1y"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), *
END
~~~

CQ chạy mỗi phút, đọc lại 15 phút gần nhất, tổng hợp theo 5 phút và ghi sang RP một năm. `sample_count` giúp dashboard phát hiện bucket thiếu mẫu thay vì chỉ nhìn trung bình.

### 10.4. Raw retention phải đủ dài cho độ trễ và backfill

CQ chỉ có thể tính lại dữ liệu còn tồn tại trong source RP và nằm trong cửa sổ FOR. Nếu raw RP xóa dữ liệu trước khi CQ xử lý, aggregate không thể được tái tạo từ nguồn đó.

Hãy bảo đảm:
- Raw retention dài hơn lookback và độ trễ ingest dự kiến.
- CQ không bị dừng quá lâu so với thời hạn raw data.
- Backfill có quy trình riêng.
- Destination RP giữ kết quả đủ lâu cho báo cáo.

CQ không tự bảo đảm dữ liệu aggregate hoàn chỉnh chỉ vì đã được tạo thành công.

## 11. Backfill dữ liệu lịch sử

### 11.1. Vì sao phải backfill riêng?

CQ chỉ chạy trên các cửa sổ thời gian quanh `now()`. Khi tạo CQ hôm nay, InfluxDB không tự tính lại các tháng trước đó.

Để backfill, dùng truy vấn InfluxQL `SELECT ... INTO ...` thông thường với time range cụ thể:

~~~sql
SELECT
    mean("usage_idle") AS "mean_usage_idle",
    min("usage_idle") AS "min_usage_idle",
    max("usage_idle") AS "max_usage_idle"
INTO "telemetry"."rollup_1y"."cpu_5m"
FROM "telemetry"."raw_30d"."cpu"
WHERE
    time >= '2026-11-01T00:00:00Z'
    AND time < '2026-11-02T00:00:00Z'
GROUP BY time(5m), *
~~~

Truy vấn này tính một ngày lịch sử và ghi kết quả vào cùng measurement đích mà CQ sử dụng.

### 11.2. Chia backfill thành các khoảng nhỏ

Không backfill toàn bộ lịch sử trong một truy vấn khổng lồ nếu database có nhiều series hoặc lượng point lớn.

Nên:
1. Chọn time range nhỏ, ví dụ một giờ hoặc một ngày.
2. Chạy truy vấn backfill.
3. Kiểm tra số điểm và giá trị aggregate.
4. Tiếp tục khoảng kế tiếp.
5. Tránh chạy đồng thời backfill và CQ trên cùng các bucket nếu không cần thiết.
6. Sau khi backfill, kiểm tra CQ có tiếp tục cập nhật các bucket gần hiện tại.

### 11.3. Backfill và CQ có thể ghi trùng

Nếu backfill và CQ cùng ghi một field vào cùng measurement, tag set và timestamp, write sau có thể ghi đè field đã có. Hãy dùng cùng công thức, cùng alias và cùng quy tắc group để kết quả nhất quán.

Nếu công thức thay đổi, cân nhắc measurement đích phiên bản mới, ví dụ `cpu_5m_v2`, rồi chuyển consumer sau khi đối chiếu.

## 12. Chọn hàm tổng hợp và thiết kế field output

### 12.1. Chọn aggregate theo câu hỏi

| Hàm | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| `mean()` | Trung bình các giá trị | CPU, nhiệt độ, latency |
| `min()` | Giá trị nhỏ nhất | Nhiệt độ thấp, latency thấp |
| `max()` | Giá trị lớn nhất | CPU peak, áp suất cao |
| `sum()` | Tổng các giá trị | Số lượng tăng thêm, bytes theo bucket |
| `count()` | Đếm giá trị không NULL | Kiểm tra mật độ mẫu |
| `last()` | Giá trị cuối trong nhóm | Trạng thái/gauge cuối kỳ khi semantics phù hợp |
| `median()` | Trung vị | Phân phối có outlier, nếu chi phí chấp nhận được |

Không dùng `sum()` cho counter tích lũy tuyệt đối mà chưa tính delta. Tổng các snapshot counter không phải tổng lượng phát sinh.

### 12.2. Giữ count cùng mean

Chỉ lưu mean có thể làm mất thông tin về số lượng mẫu trong bucket. Hai bucket cùng mean 50 nhưng một bucket có 60 mẫu và một bucket có 2 mẫu không có độ tin cậy như nhau.

CQ có thể lưu nhiều aggregate:

~~~sql
SELECT
    mean("temperature_c") AS "mean_temperature_c",
    min("temperature_c") AS "min_temperature_c",
    max("temperature_c") AS "max_temperature_c",
    count("temperature_c") AS "sample_count"
INTO "temperature_5m"
FROM "sensor_readings"
GROUP BY time(5m), *
~~~

Dashboard có thể dùng `sample_count` để đánh dấu bucket có thiếu dữ liệu.

### 12.3. Không lấy trung bình của các trung bình một cách máy móc

Giả sử bucket A có 60 mẫu với mean 10, bucket B có 2 mẫu với mean 100. Mean của hai mean là 55, nhưng mean của toàn bộ 62 mẫu là:

\[
\frac{60 \times 10 + 2 \times 100}{62} \approx 12.90
\]

Nếu mỗi bucket có số mẫu khác nhau, trung bình của các giá trị mean không tương đương trung bình của toàn bộ raw points.

Nếu cần tổng hợp nhiều cấp:
- Lưu `sum` và `count` ở cấp thấp.
- Tính mean cấp cao bằng tổng sum chia tổng count.
- Giữ cùng tag dimensions và time boundaries.
- Không mất count trong pipeline downsample.

### 12.4. Tên field phải thể hiện aggregate

Dùng alias rõ ràng:
- `mean_usage_idle`
- `max_temperature_c`
- `sum_bytes_sent`
- `sample_count`
- `last_status`

Không ghi tất cả kết quả vào field tên `value` nếu measurement có nhiều loại aggregate. Tên rõ giúp query, dashboard và pipeline sau dễ hiểu.

## 13. Quản lý CQ

### 13.1. Liệt kê CQ

Dùng:

~~~sql
SHOW CONTINUOUS QUERIES
~~~

Lệnh trả về các CQ theo từng database. Kiểm tra:
- Tên CQ.
- Database sở hữu CQ.
- Nội dung query và measurement đích.
- CQ có bị tạo trùng hoặc ghi sai RP không.

### 13.2. Xóa CQ

Dùng:

~~~sql
DROP CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
~~~

`DROP CONTINUOUS QUERY` xóa định nghĩa CQ, không tự xóa measurement đích hoặc dữ liệu aggregate đã ghi. Nếu cần xóa dữ liệu đích, đó là thao tác riêng và phải xác định time range/predicate cẩn thận.

### 13.3. Không thể ALTER CQ

InfluxDB OSS 1.x không hỗ trợ sửa định nghĩa CQ tại chỗ. Để thay đổi interval, aggregate, filter hoặc destination:

1. Ghi lại định nghĩa hiện tại.
2. Tạo kế hoạch thay thế.
3. Dùng `DROP CONTINUOUS QUERY` để xóa CQ cũ.
4. Tạo lại CQ với định nghĩa mới.
5. Xác minh dữ liệu output và lịch chạy.

Khi cần tránh khoảng trống trong lúc thay đổi, hãy lên kế hoạch tạo measurement đích mới hoặc backfill phần thời gian bị ảnh hưởng. Không xóa CQ cũ trước khi biết cách khôi phục định nghĩa.

### 13.4. Quyền quản trị

Theo tài liệu InfluxDB OSS 1.x, chỉ admin user mới được quản lý CQs. Nếu lệnh `CREATE`, `SHOW` hoặc `DROP CONTINUOUS QUERIES` bị từ chối, kiểm tra authentication, quyền admin và database context trước khi sửa query.

## 14. Giám sát hoạt động CQ

### 14.1. Bật query statistics

Có thể bật `query-stats-enabled` trong cấu hình InfluxDB hoặc biến môi trường:

~~~text
INFLUXDB_CONTINUOUS_QUERIES_QUERY_STATS_ENABLED=true
~~~

Khi bật, InfluxDB ghi thông tin về thời điểm CQ chạy và thời lượng thực thi vào database `_internal`.

Dữ liệu `_internal` là dữ liệu nội bộ phục vụ quan sát hệ thống. Schema và nội dung của nó có thể thay đổi; không nên xây một hợp đồng ứng dụng lâu dài dựa trên mọi field nội bộ nếu chưa kiểm tra phiên bản.

### 14.2. Những tín hiệu nên theo dõi

| Tín hiệu | Ý nghĩa |
| --- | --- |
| Thời lượng CQ | CQ có hoàn tất trước lần chạy tiếp theo không |
| Số lần thực thi | CQ có chạy đều theo lịch không |
| Số điểm đầu ra | Có bucket hoặc series bất ngờ không |
| Ingest lag | Dữ liệu có đến sau cửa sổ CQ không |
| Write errors | CQ có lỗi khi ghi measurement đích không |
| Destination cardinality | `GROUP BY *` có tạo quá nhiều series không |
| Raw retention headroom | Dữ liệu nguồn còn đủ lâu cho CQ/backfill không |

Nếu CQ mất nhiều thời gian hơn khoảng cách EVERY, có thể tạo backlog hoặc gây tải cao. Giảm lookback, tăng interval, giảm tag dimensions hoặc tối ưu query sau khi đo nguyên nhân.

### 14.3. Kiểm tra output bằng query

Ví dụ kiểm tra 20 điểm mới nhất:

~~~sql
SELECT *
FROM "rollup_1y"."cpu_5m"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 20
~~~

Kiểm tra:
- Timestamp có nằm ở đầu bucket không.
- Field alias có đúng không.
- Tag có còn là tag không.
- Có bucket bị thiếu không.
- Bucket đang mở có được tính lại như dự kiến không.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| CQ không chạy | Sai database, lỗi cú pháp hoặc quyền | Kiểm tra `SHOW CONTINUOUS QUERIES`, log và quyền admin |
| CQ chạy nhưng không có điểm output | Không có point trong cửa sổ vừa chạy | Kiểm tra source time range và ingest |
| Thêm `WHERE time` nhưng kết quả không đổi | CQ bỏ qua time range do người dùng khai báo | Dùng `RESAMPLE FOR` hoặc backfill query |
| Tag biến thành field ở destination | Thiếu `GROUP BY *`/tag keys | Bổ sung tag keys trong GROUP BY |
| Bucket thiếu không có giá trị 0 | CQ cơ bản bỏ qua fill | Dùng advanced CQ với FOR và fill khi phù hợp |
| fill không tạo điểm | Không có bất kỳ point nào trong FOR range | Kiểm tra dữ liệu nguồn và semantics |
| Dữ liệu đến trễ không vào aggregate | FOR quá ngắn hoặc point đã ngoài raw retention | Tăng FOR có kiểm soát hoặc backfill |
| CQ tính bucket nhiều lần | EVERY ngắn hơn GROUP BY hoặc FOR tạo overlap | Xác minh đây là chủ đích và đo write amplification |
| FOR bị từ chối | FOR nhỏ hơn GROUP BY hoặc EVERY | Tăng FOR ít nhất bằng interval lớn hơn |
| CQ không xử lý dữ liệu tháng trước | CQ chỉ chạy trên dữ liệu thời gian thực | Chạy `SELECT INTO` backfill có time bounds |
| Dữ liệu rollup hết hạn sớm | Destination RP có duration quá ngắn | Kiểm tra RP đích và retention |
| Aggregate nhiều cấp bị lệch | Mean của mean với số mẫu khác nhau | Lưu sum/count và tính weighted mean |
| CQ mới ghi đè output cũ ngoài ý muốn | Hai CQ cùng ghi cùng field/tag/time | Tách destination hoặc quy định một CQ sở hữu field |
| CQ chậm dần | Lookback lớn, nhiều tag group, query tốn CPU/I/O | Đo duration, giảm dữ liệu đọc và group dimensions |

### 15.1. Quy trình chẩn đoán

1. Chạy `SHOW CONTINUOUS QUERIES` để xác nhận CQ tồn tại.
2. Xác minh database trong `ON` và source measurement/RP.
3. Kiểm tra CQ có `GROUP BY time()` và `INTO`.
4. Xác định thời điểm chạy gần nhất và cửa sổ thời gian thực tế.
5. Kiểm tra raw data có point trong cửa sổ đó không.
6. Kiểm tra destination measurement, RP và field keys.
7. Kiểm tra `GROUP BY *` nếu tag bị mất.
8. Đánh giá EVERY/FOR và độ trễ ingest.
9. Kiểm tra query statistics, log và write errors.
10. Chỉ thay đổi một tham số hoặc định nghĩa mỗi lần, sau đó xác minh lại.

## 16. Bài thực hành có đáp án

**Bài 1 — CQ cơ bản.** Viết CQ tính mean CPU mỗi 5 phút từ measurement `cpu` và ghi vào `cpu_5m`.

**Đáp án:**

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
BEGIN
    SELECT mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m)
END
~~~

**Bài 2 — Lịch mặc định.** CQ có `GROUP BY time(1h)` chạy bao lâu một lần?

**Đáp án:** Mỗi giờ, tại các ranh giới thời gian đã căn chỉnh của InfluxDB.

**Bài 3 — Time range trong WHERE.** Nếu thêm `WHERE time > now() - 7d` vào CQ, CQ có giới hạn chỉ đọc 7 ngày không?

**Đáp án:** Không. Time range do người dùng khai báo trong WHERE của CQ bị bỏ qua; InfluxDB tự tạo cửa sổ theo lịch CQ.

**Bài 4 — EVERY.** CQ có `GROUP BY time(1h)` và `RESAMPLE EVERY 15m`. Kết quả vẫn có độ phân giải nào?

**Đáp án:** Một giờ. CQ chạy 15 phút một lần và có thể cập nhật lại bucket giờ đang mở.

**Bài 5 — FOR.** CQ có `GROUP BY time(5m)` và `RESAMPLE FOR 30m`. Mỗi lần chạy đọc lại khoảng nào?

**Đáp án:** Ba mươi phút gần nhất tính từ `now()` của lần chạy; kết quả có thể bao gồm nhiều bucket 5 phút.

**Bài 6 — FOR không hợp lệ.** `GROUP BY time(5m)`, `EVERY 10m`, `FOR 5m` có hợp lệ không?

**Đáp án:** Không. FOR phải ít nhất bằng GROUP BY interval và EVERY interval; trong trường hợp này cần FOR tối thiểu 10m.

**Bài 7 — Giữ tag.** Vì sao cần `GROUP BY time(1h), *`?

**Đáp án:** Để giữ các tag của source trong destination measurement. Nếu không group theo tag, tag có thể bị chuyển thành field trong kết quả INTO.

**Bài 8 — Fill.** Vì sao `fill(0)` trong CQ cơ bản không tạo bucket rỗng?

**Đáp án:** Basic CQ không hỗ trợ fill cho interval không có dữ liệu. Cần advanced CQ với FOR; ngay cả khi đó, FOR range phải có ít nhất một point để fill hoạt động.

**Bài 9 — Backfill.** Tạo CQ hôm nay có tự tổng hợp dữ liệu của tháng trước không?

**Đáp án:** Không. Cần truy vấn `SELECT ... INTO ...` riêng với time range lịch sử cụ thể.

**Bài 10 — Weighted mean.** Vì sao không nên lấy mean của các mean theo giờ khi số mẫu mỗi giờ khác nhau?

**Đáp án:** Vì mỗi giờ sẽ có trọng số như nhau dù số mẫu khác nhau. Lưu sum và count để tính mean có trọng số chính xác.

## 17. Checklist trước khi triển khai CQ

| Hạng mục | Câu hỏi kiểm tra | Tiêu chí đạt |
| --- | --- | --- |
| Version | Đang dùng InfluxDB OSS 1.x? | Cú pháp InfluxQL CQ phù hợp |
| Source | Database, RP và measurement đúng? | CQ đọc đúng dữ liệu |
| Aggregate | Hàm và field đúng semantics? | Kết quả có ý nghĩa |
| Destination | `INTO` có đúng RP/measurement? | Rollup được ghi đúng nơi |
| Bucket interval | `GROUP BY time()` phù hợp? | Độ phân giải đáp ứng query |
| EVERY | Lịch chạy có cần khác bucket interval? | Không chạy quá dày |
| FOR | Lookback đủ độ trễ ingest? | Bắt được late arrivals dự kiến |
| FOR validity | FOR >= GROUP BY và EVERY? | CQ được chấp nhận |
| Tags | Có `GROUP BY *` hoặc tag keys cần thiết? | Không mất tag |
| Fill | Có dữ liệu trong FOR range? | Fill có cơ sở hoạt động |
| Backfill | Lịch sử đã được xử lý riêng? | Không bỏ sót dữ liệu cũ |
| Retention | Raw và rollup RP có thời hạn phù hợp? | Raw còn đủ lâu, rollup giữ đủ lâu |
| Load | Duration CQ có thấp hơn EVERY? | Không tạo backlog |
| Duplicate writes | Có CQ khác ghi cùng output field? | Không có writer cạnh tranh |
| Monitoring | Có kiểm tra query stats và output? | Phát hiện CQ lỗi hoặc chậm |
| Change plan | Đã lưu định nghĩa để drop/recreate? | Có thể khôi phục |

## 18. Phạm vi phiên bản và những điều không nên nhầm

Bài này mô tả **InfluxDB OSS 1.x với InfluxQL**:

- CQ là InfluxQL query tự động chạy định kỳ và ghi kết quả bằng `INTO`.
- CQ cơ bản chạy theo `GROUP BY time()` và xử lý cửa sổ gần hiện tại.
- `RESAMPLE EVERY` điều khiển lịch thực thi; `RESAMPLE FOR` điều khiển cửa sổ được đọc lại.
- `FOR` phải ít nhất bằng `GROUP BY time()` interval và `EVERY` interval nếu có.
- CQ chỉ xử lý dữ liệu thời gian thực; backfill phải dùng query riêng.
- CQ cơ bản bỏ qua `fill()` và không ghi kết quả cho khoảng không có dữ liệu.
- Advanced CQ có thể dùng `FOR` và `fill()`, với giới hạn dữ liệu trong FOR range.
- CQ không thể ALTER tại chỗ; phải DROP và CREATE lại.

Phân biệt với các thế hệ khác:

| Sản phẩm | Cơ chế tổng hợp định kỳ |
| --- | --- |
| InfluxDB OSS 1.x | InfluxQL Continuous Query và `RESAMPLE` |
| InfluxDB OSS 2.x | Flux Task; không dùng CQ InfluxQL như cơ chế native chính |
| InfluxDB Cloud (TSM) | Flux Task và các khả năng theo dịch vụ; không mặc định áp dụng lịch CQ OSS 1.x |
| InfluxDB 3 Core | SQL/InfluxQL query và các cơ chế xử lý theo sản phẩm; không áp dụng nguyên xi CQ/RESAMPLE OSS 1.x |

Không nhầm `RESAMPLE` của CQ với `GROUP BY time()`:
- `GROUP BY time()` xác định bucket kết quả.
- `EVERY` xác định CQ chạy khi nào.
- `FOR` xác định CQ đọc lại bao nhiêu dữ liệu.
- `fill()` quy định cách xử lý bucket thiếu dữ liệu trong truy vấn nâng cao.

## 19. Tài liệu chính thức để tra cứu

1. [InfluxDB OSS 1.x — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/) — cú pháp CQ cơ bản, RESAMPLE EVERY/FOR, fill, quản lý và các lỗi thường gặp.
2. [InfluxDB OSS 1.x — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/) — kết hợp CQ với retention policy để giữ raw và aggregate.
3. [InfluxDB OSS 1.x — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/) — cú pháp CREATE CONTINUOUS QUERY và RESAMPLE.
4. [InfluxDB OSS 1.x — InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — SELECT, GROUP BY, INTO và truy vấn kết quả.
5. [InfluxDB OSS 1.x — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — cấu hình continuous query và query statistics.

> **Nguyên tắc vận hành:** `GROUP BY time()` quyết định độ phân giải; `EVERY` quyết định tần suất CQ chạy; `FOR` quyết định phạm vi dữ liệu được tính lại. Chọn lookback theo độ trễ ingest, giữ tag bằng `GROUP BY *`, backfill lịch sử riêng và theo dõi tải CQ để aggregate luôn nhất quán với dữ liệu nguồn.
