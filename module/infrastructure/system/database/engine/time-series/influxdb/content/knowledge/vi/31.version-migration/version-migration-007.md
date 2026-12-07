# Thay thế Continuous Query, Flux task và cơ chế cảnh báo theo đích đến

> **Chương:** Di chuyển phiên bản. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng dẫn chuyển các tác vụ tổng hợp dữ liệu và cảnh báo từ InfluxDB 1.x sang 2.x hoặc 3.x. Mỗi thế hệ dùng cơ chế khác nhau: InfluxDB 1.x dùng Continuous Query (CQ) và thường kết hợp Kapacitor; InfluxDB 2.x dùng Flux tasks, checks, notification rules và endpoints; InfluxDB 3.x không hỗ trợ Flux, thay vào đó có SQL, Processing Engine Python và các hệ thống cảnh báo tích hợp bên ngoài.

## 1. Mục tiêu và phạm vi phiên bản

Một bản nâng cấp InfluxDB không tự động chuyển mọi hành vi tự động hóa của hệ thống cũ sang hệ thống mới. CQ có lịch chạy và cách chọn time range riêng; Flux task có scheduler và mô hình dữ liệu dạng bảng; Kapacitor là dịch vụ riêng chạy TICKscript; InfluxDB 2 có pipeline checks/notifications; InfluxDB 3 dùng SQL và Processing Engine.

Sau bài này, người học có thể:

1. Phân biệt CQ, Flux task, Kapacitor task, check và notification rule.
2. Kiểm kê các CQ và Kapacitor task trước khi nâng cấp.
3. Chuyển InfluxQL CQ thành Flux task trong InfluxDB OSS 2.10.
4. Ánh xạ `GROUP BY time()`, `INTO`, `GROUP BY tag` và `RESAMPLE EVERY/FOR` sang Flux.
5. Hiểu lịch `every`, `cron`, `offset`, time range và lịch sử chạy của Flux task.
6. Chuyển cảnh báo từ Kapacitor sang checks, notification rules và endpoints trong InfluxDB 2.x.
7. Chuyển Flux task sang SQL + Processing Engine hoặc scheduler bên ngoài khi đích là InfluxDB 3.
8. Thiết kế lại cảnh báo trong InfluxDB 3 bằng scheduled/write triggers, Python plugin và notifier.
9. Kiểm thử kết quả downsampling, độ trễ dữ liệu, duplicate, cảnh báo và khả năng rollback.

**Phạm vi phiên bản:** ví dụ CQ dùng InfluxDB 1.x; migration chính thức CQ → task dùng InfluxDB OSS 2.10 và Flux; cảnh báo v2 dùng checks/notification rules/endpoints của InfluxDB OSS 2.x; đích v3 dùng InfluxDB 3 Core/Enterprise và Processing Engine. Flux đang ở chế độ bảo trì và không được hỗ trợ chính thức trên InfluxDB 3. InfluxDB Cloud và các sản phẩm managed có thể khác về tính năng, quyền và giới hạn; kiểm tra đúng sản phẩm trước khi áp dụng.

## 2. Phân biệt các cơ chế

| Cơ chế | Nơi chạy | Ngôn ngữ/định nghĩa | Mục đích chính |
| --- | --- | --- | --- |
| Continuous Query (CQ) | InfluxDB 1.x server | InfluxQL | Tổng hợp/downsample dữ liệu theo thời gian và ghi vào measurement khác |
| Kapacitor task | Dịch vụ Kapacitor riêng | TICKscript | Stream/batch processing, state detection và alert handlers |
| Flux task | InfluxDB 2.x task engine | Flux | Chạy query theo interval/cron, tổng hợp và ghi dữ liệu |
| Check | InfluxDB 2.x monitoring | Threshold, deadman hoặc Flux custom check | Đánh giá trạng thái và tạo status |
| Notification rule/endpoint | InfluxDB 2.x monitoring | Rule + destination | Chọn trạng thái cần gửi và chuyển cảnh báo đến Slack, HTTP, PagerDuty... |
| Processing Engine trigger | InfluxDB 3 Core/Enterprise | Python plugin + SQL/InfluxQL | Chạy khi có write, theo lịch hoặc qua HTTP request |
| External scheduler/alert manager | Hệ thống ngoài InfluxDB | SQL/InfluxQL/API và rule riêng | Điều phối lịch, cảnh báo, routing, escalation và on-call |

Không nên gộp các cơ chế trên thành một khái niệm “task”. CQ chủ yếu tạo dữ liệu tổng hợp; Kapacitor xử lý luồng và phát alert; Flux task vừa chạy query vừa có thể tạo custom check; notification rule chịu trách nhiệm gửi thông báo; Processing Engine là môi trường chạy Python plugin theo trigger.

## 3. Continuous Query trong InfluxDB 1.x

### 3.1. CQ làm gì?

Continuous Query là một câu lệnh InfluxQL được InfluxDB tự động chạy định kỳ trên dữ liệu thời gian thực rồi ghi kết quả vào measurement đích. Use case phổ biến là downsampling: giữ dữ liệu raw có độ phân giải cao trong thời gian ngắn, đồng thời lưu trung bình/tổng/min/max theo phút hoặc giờ để truy vấn dài hạn.

CQ cơ bản cần:

- Một hàm tổng hợp hoặc selector, ví dụ `mean()`, `sum()`, `min()`, `max()`.
- Mệnh đề `INTO` để ghi kết quả.
- `GROUP BY time()` để xác định cửa sổ thời gian.
- Measurement nguồn và tùy chọn tag filters.

Ví dụ CQ tính trung bình CPU theo giờ:

~~~sql
CREATE CONTINUOUS QUERY "cpu-hourly"
ON "metrics"
BEGIN
  SELECT mean("usage_user")
  INTO "metrics"."rollup"."cpu_hourly"
  FROM "cpu"
  GROUP BY time(1h), "host"
END
~~~

CQ chạy theo chu kỳ `GROUP BY time(1h)` và ghi kết quả vào measurement `cpu_hourly` trong retention policy `rollup`. `GROUP BY "host"` giữ riêng chuỗi kết quả theo từng host.

### 3.2. Lịch và time range của CQ cơ bản

CQ cơ bản chạy theo interval trong `GROUP BY time()`, căn theo các mốc thời gian đã định của InfluxDB. Khi CQ chạy, InfluxDB tự tạo time range từ `now()` lùi lại một cửa sổ. Không cần thêm `WHERE time >= now() - ...` để chỉ định time range thông thường; time range do CQ engine sinh ra.

Ví dụ `GROUP BY time(1h)` thì CQ chạy mỗi giờ và xử lý cửa sổ giờ vừa kết thúc. Nếu thêm điều kiện time range trong `WHERE`, hệ thống có thể bỏ qua điều kiện đó vì CQ tự sinh time range.

### 3.3. RESAMPLE EVERY và FOR

CQ nâng cao dùng `RESAMPLE` để tách lịch thực thi khỏi độ dài dữ liệu được đọc:

- `EVERY`: CQ chạy bao lâu một lần.
- `FOR`: mỗi lần chạy đọc lại tổng cộng bao nhiêu thời gian.

Ví dụ:

~~~sql
CREATE CONTINUOUS QUERY "cpu-minute-resample"
ON "metrics"
RESAMPLE EVERY 1m FOR 30m
BEGIN
  SELECT mean("usage_user")
  INTO "metrics"."rollup"."cpu_minute"
  FROM "cpu"
  WHERE "environment" = 'prod'
  GROUP BY time(1m), "host"
END
~~~

CQ chạy mỗi phút nhưng đọc lại 30 phút gần nhất. Việc đọc chồng lấn giúp tính lại cửa sổ có thể nhận dữ liệu đến muộn. `FOR` phải lớn hơn hoặc bằng khoảng thực thi (`EVERY`, hoặc `GROUP BY time()` nếu không có `EVERY`) để không bỏ sót vùng dữ liệu giữa các lần chạy.

### 3.4. Những hành vi dễ bị mất khi chuyển CQ

| Hành vi CQ | Lưu ý khi migration |
| --- | --- |
| `GROUP BY time(1h)` | Quyết định cả cửa sổ aggregate và lịch chạy cơ bản |
| `RESAMPLE EVERY 1m FOR 30m` | Cần ánh xạ riêng lịch `every: 1m` và `range(start: -30m)` |
| `INTO db.rp.measurement` | Chuyển database/RP đích thành bucket và đổi `_measurement` nếu cần |
| `GROUP BY *` | CQ cần `GROUP BY *` để giữ toàn bộ tag ở kết quả `INTO`; phải kiểm tra group key/columns trong Flux |
| `fill()` trong CQ cơ bản | CQ cơ bản không áp dụng `fill()` cho interval rỗng; không giả định task mới sẽ tạo điểm tương đương |
| Không có dữ liệu trong interval | CQ không ghi kết quả cho interval trống |
| Backfill dữ liệu cũ | CQ chỉ chạy theo dữ liệu realtime; cần query `INTO` riêng để backfill |

### 3.5. Kiểm kê và quản lý CQ

Trước khi nâng cấp, lưu lại danh sách:

~~~sql
SHOW CONTINUOUS QUERIES;
SHOW RETENTION POLICIES ON "metrics";
~~~

Lưu đầy đủ tên CQ, database, source measurement, filter, aggregate function, time interval, `RESAMPLE`, destination measurement và tag grouping. Không chỉ sao chép câu `CREATE CONTINUOUS QUERY`: cần hiểu dữ liệu đầu vào/đầu ra mà dashboard và downstream đang sử dụng.

Xóa CQ sau khi đã chuyển đổi và kiểm chứng:

~~~sql
DROP CONTINUOUS QUERY "cpu-hourly" ON "metrics";
~~~

Không xóa CQ ngay khi vừa tạo Flux task. Chạy song song ở giai đoạn canary nhưng ghi sang measurement/bucket đích thử nghiệm riêng để tránh hai pipeline ghi đè hoặc trộn dữ liệu.

## 4. Kapacitor và cảnh báo trong hệ InfluxDB 1.x

### 4.1. Vai trò của Kapacitor

Kapacitor là dịch vụ xử lý và cảnh báo riêng trong TICK stack. Nó kết nối tới InfluxDB, nhận dữ liệu theo stream hoặc truy vấn theo batch, xử lý qua các node TICKscript rồi thực hiện hành động như gửi email, Slack, HTTP, PagerDuty hoặc ghi lại dữ liệu.

Các node thường gặp:

- `from()`: chọn measurement và nguồn dữ liệu.
- `where()`: lọc theo tag/field.
- `window()`: tạo cửa sổ stream.
- `mean()`, `derivative()`, `stateDuration()`: tính toán hoặc theo dõi trạng thái.
- `alert()`: đánh giá mức `info`, `warn`, `crit` và gửi event.
- Event handler: `.email()`, `.slack()`, `.httpPost()`...

Kapacitor task không phải CQ. CQ lưu dữ liệu tổng hợp; Kapacitor có thể dùng kết quả/stream để phát hiện điều kiện và gửi cảnh báo.

### 4.2. Ví dụ TICKscript

Ví dụ phát cảnh báo khi CPU user usage trung bình theo cửa sổ 1 phút vượt 85:

~~~javascript
stream
  |from()
    .measurement('cpu')
  |where(lambda: "environment" == 'prod')
  |window()
    .period(1m)
    .every(1m)
  |mean('usage_user')
  |alert()
    .crit(lambda: "mean" > 85.0)
    .message('CPU user usage is high on {{ index .Tags "host" }}')
    .stateChangesOnly()
    .slack()
~~~

`stateChangesOnly()` chỉ gửi khi trạng thái thay đổi (ví dụ từ OK sang CRITICAL và khi phục hồi), giảm alert storm khi điều kiện kéo dài. Cấu hình Slack/SMTP/HTTP credentials nằm trong `kapacitor.conf` hoặc handler configuration, không nên hard-code secret trong TICKscript.

### 4.3. Kiểm kê Kapacitor trước khi chuyển

Với mỗi task, lưu:

- Tên, loại stream/batch, trạng thái enabled/disabled.
- TICKscript và các UDF (nếu có).
- Database/retention policy/measurement nguồn.
- Window period/every, group by, threshold và state transitions.
- Alert ID, topic, inhibition, state-changes-only và flapping.
- Handler destinations, template, routing và secret references.
- Kapacitor version, config và trạng thái task.

Ví dụ dùng CLI để xem danh sách và nội dung task:

~~~bash
kapacitor list tasks
kapacitor show TASK_ID
~~~

Không chỉ chuyển biểu thức `.crit()` sang một điều kiện threshold. Phải chuyển cả trạng thái cảnh báo, khử lặp, phục hồi, routing và escalation.

## 5. Chuyển CQ sang Flux task trong InfluxDB 2.x

### 5.1. Mapping database và retention policy sang bucket

InfluxDB 2.x dùng organization và bucket thay cho database/retention policy pair. Trong quy trình nâng cấp 1.x → 2.10, database/RP có thể được ánh xạ thành bucket tương ứng. Vì vậy, trước khi đổi `INTO`, xác minh chính xác bucket nguồn và bucket đích.

| InfluxDB 1.x | InfluxDB 2.x |
| --- | --- |
| Database + retention policy | Bucket |
| Measurement | `_measurement` |
| Field key | `_field` |
| Field value | `_value` |
| Tag | Cột tag và thành phần group key |
| `GROUP BY time()` | `aggregateWindow()` |
| `INTO` | `to()` |
| CQ `RESAMPLE EVERY` | `option task.every` |
| CQ `RESAMPLE FOR` | `range(start: -<FOR>)` |

### 5.2. Export CQ trước khi upgrade

Nếu dùng `influxd upgrade`, công cụ có thể xuất CQ ra file `continuous_queries.txt`. Có thể chỉ định đường dẫn riêng:

~~~bash
influxd upgrade --continuous-query-export-path /backup/continuous_queries.txt
~~~

Hoặc mở InfluxDB 1.x shell:

~~~sql
SHOW CONTINUOUS QUERIES;
~~~

Lưu kết quả và so sánh với danh sách CQ sau khi nâng cấp. File export là đầu vào để chuyển đổi, không phải script Flux tự chạy.

### 5.3. Chuyển CQ downsampling đơn giản

CQ InfluxQL:

~~~sql
CREATE CONTINUOUS QUERY "downsample-hourly" ON "my-db"
BEGIN
  SELECT mean("usage_user")
  INTO "my-db"."rollup"."cpu_hourly"
  FROM "cpu"
  GROUP BY time(1h), "host"
END
~~~

Flux task tương đương:

~~~flux
option task = {
    name: "downsample-hourly",
    every: 1h,
}

from(bucket: "my-db/autogen")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 1h,
        fn: mean,
        createEmpty: false,
    )
    |> set(key: "_measurement", value: "cpu_hourly")
    |> to(bucket: "my-db/rollup")
~~~

`range()` chọn time range đầu vào; `filter()` chọn measurement/field; `aggregateWindow()` thực hiện aggregate theo cửa sổ; `set()` đổi measurement; `to()` ghi vào bucket đích. Cột tag như `host` thường nằm trong group key và được giữ trong kết quả; vẫn phải kiểm tra schema đầu ra thực tế.

### 5.4. Chuyển CQ có RESAMPLE

CQ:

~~~sql
CREATE CONTINUOUS QUERY "cpu-minute-resample" ON "my-db"
RESAMPLE EVERY 1m FOR 30m
BEGIN
  SELECT mean("usage_user")
  INTO "my-db"."rollup"."cpu_minute"
  FROM "cpu"
  GROUP BY time(1m), "host"
END
~~~

Flux task:

~~~flux
option task = {
    name: "cpu-minute-resample",
    every: 1m,
}

from(bucket: "my-db/autogen")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
    )
    |> set(key: "_measurement", value: "cpu_minute")
    |> to(bucket: "my-db/rollup")
~~~

`every: 1m` là lịch chạy task; `range(start: -30m)` là lượng dữ liệu task đọc lại. Không thay `range(start: -30m)` bằng `-task.every` nếu cần giữ hành vi resample 30 phút.

### 5.5. Chuyển GROUP BY tag và filter

CQ:

~~~sql
SELECT mean("temperature")
INTO "hourly_temperature"
FROM "sensor"
WHERE "region" = 'north'
GROUP BY time(1h), "device"
~~~

Flux:

~~~flux
from(bucket: "sensors/raw")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        r._field == "temperature" and
        r.region == "north"
    )
    |> group(columns: ["device"])
    |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
    |> set(key: "_measurement", value: "hourly_temperature")
    |> to(bucket: "sensors/rollup")
~~~

Flux group key quyết định dữ liệu nào được aggregate cùng nhau. Khi chuyển từ `GROUP BY` của InfluxQL, phải kiểm tra group key có giữ đúng các tag cần thiết hay vô tình gộp các series khác nhau.

### 5.6. Nhiều field và pivot

Flux lưu dữ liệu theo dạng dọc: `_field` và `_value`. Nếu CQ tổng hợp nhiều field vào cùng một output measurement, có thể cần lọc các field, `aggregateWindow()` rồi `pivot()` để dựng lại dạng cột.

Lưu ý quan trọng khi ghi dữ liệu đã pivot: `to()` dùng schema dạng dọc và ghi các cột ngoài bộ field chuẩn thành tag. Tài liệu migration InfluxDB 2.10 có thể dùng `experimental.to()` cho dữ liệu pivoted để các cột ngoài group key trở thành field. Tuy nhiên, Flux 0.174+ đã promote hàm này thành `influxdb.wideTo()` và đánh dấu `experimental.to()` deprecated. Chọn hàm theo Flux version được đóng gói cùng InfluxDB; kiểm tra schema đích trước khi đưa task vào production.

### 5.7. CQ offset và task offset không hoàn toàn giống nhau

Trong CQ, offset của `GROUP BY time(interval, offset)` dịch ranh giới cửa sổ thời gian. Trong Flux:

- `aggregateWindow(..., offset: ...)` điều chỉnh ranh giới cửa sổ aggregate.
- `option task.offset` trì hoãn thời điểm task chạy nhưng giữ nguyên time range tương đối theo lịch đã định.

Ví dụ:

~~~flux
option task = {
    name: "hourly-with-late-data",
    every: 1h,
    offset: 10m,
}

from(bucket: "metrics/autogen")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")
    |> aggregateWindow(every: 1h, offset: 15m, fn: mean, createEmpty: false)
    |> to(bucket: "metrics/rollup")
~~~

Trong ví dụ, `offset: 10m` của task đợi thêm 10 phút để dữ liệu đến muộn; `offset: 15m` của `aggregateWindow()` dịch time bucket. Hai offset phục vụ hai mục đích khác nhau.

### 5.8. Backfill không tự động xảy ra

CQ chạy trên dữ liệu realtime. Flux task cũng thường dùng relative time range cho lần chạy theo lịch. Khi cần tính lại dữ liệu lịch sử:

1. Chọn time range tuyệt đối cần backfill.
2. Chạy query Flux tương đương nhưng dùng `range(start: ..., stop: ...)` rõ ràng.
3. Ghi sang bucket/measurement thử nghiệm trước.
4. Kiểm tra số điểm, timestamp, tag và field type.
5. Chuyển kết quả vào bucket đích theo kế hoạch tránh ghi trùng.

Không bật task realtime rồi kỳ vọng nó tự tạo lại mọi rollup cũ đã được CQ tạo trong nhiều tháng trước đó.

## 6. Lịch, offset và vận hành Flux task

### 6.1. every, cron và offset

Task trong InfluxDB 2.x khai báo lịch trong `option task`:

- `every`: chu kỳ chạy theo duration, ví dụ `1m`, `15m`, `1h`.
- `cron`: biểu thức cron theo system time.
- `offset`: trì hoãn thời điểm chạy nhưng không thay đổi time range tương đối mà task query.
- `name`: tên task; cần duy nhất trong organization.

`every` và `cron` loại trừ lẫn nhau; phải có ít nhất một trong hai. Ví dụ:

~~~flux
option task = {
    name: "hourly-rollup",
    every: 1h,
    offset: 5m,
}
~~~

Task được lưu lúc 10:20 và chạy `every: 1h` sẽ được xếp vào mốc lịch kế tiếp theo quy tắc scheduler, không phải luôn chạy ngay khi save. Offset 5 phút làm lần chạy trễ hơn 5 phút nhưng query range vẫn được tính theo thời điểm scheduled.

### 6.2. Lịch chạy không phải cam kết thời điểm bắt đầu chính xác

InfluxDB task engine có thể đưa task vào hàng đợi khi hệ thống bận. Vì vậy:

- `scheduledFor` là thời điểm task đáng lẽ được lên lịch.
- `startedAt` là thời điểm task thực sự bắt đầu.
- Task có thể chạy trễ so với lịch.
- Time range của task được tính như thể task chạy đúng lịch, không tự dời theo thời điểm thực tế bắt đầu.

Điều này giúp kết quả cửa sổ thời gian ổn định, nhưng nếu task trễ lâu hơn `offset` hoặc thời gian resample thì cần kiểm tra dữ liệu đến muộn và lịch chạy chồng lấn.

### 6.3. Theo dõi run history và retry

Mỗi lần chạy task tạo run record và log. Có thể xem trong UI, CLI hoặc API:

~~~bash
influx task list
influx task run list --task-id TASK_ID
influx task run retry --task-id TASK_ID --run-id RUN_ID
~~~

Retry các lần chạy thất bại:

~~~bash
influx task retry-failed --id TASK_ID
~~~

API tương ứng gồm `/api/v2/tasks/TASK_ID/runs` và các endpoint logs/retry. Theo dõi trạng thái run, thời gian bắt đầu thực tế, lỗi query, lỗi quyền ghi và số lần retry. Không coi task đã tạo là task đang chạy tốt; cần có cảnh báo cho task fail hoặc backlog.

### 6.4. Thiết kế task có thể chạy lại an toàn

Một task có thể chạy lại do retry hoặc do người vận hành chủ động. Để tránh dữ liệu sai:

- Chọn time range xác định và không dùng thời gian không giới hạn.
- Dùng output measurement/bucket riêng cho rollup.
- Hiểu point identity (measurement, tag set, timestamp) và cách ghi đè field.
- Khi chạy lại cùng cửa sổ, kết quả phải xác định và có thể thay thế kết quả cũ.
- Không tạo tag ngẫu nhiên theo mỗi lần chạy.
- Nếu logic cần append-only event, tạo event ID và dedup ở hệ thống downstream thay vì giả định task exactly-once.

## 7. Cơ chế checks và notification trong InfluxDB 2.x

### 7.1. Pipeline cảnh báo ba bước

InfluxDB 2.x có monitoring/alerting tích hợp:

1. **Check:** query dữ liệu và gán trạng thái `ok`, `info`, `warn` hoặc `crit`.
2. **Notification rule:** kiểm tra measurement trạng thái và chọn trạng thái/tag nào cần gửi.
3. **Notification endpoint:** đích gửi như Slack, HTTP hoặc PagerDuty (tùy edition/plan).

Kết quả check được ghi vào measurement `statuses` trong system bucket `_monitoring`. Kết quả gửi thông báo được ghi vào `notifications` trong cùng system bucket. Điều này tách việc đánh giá điều kiện khỏi việc gửi và định tuyến cảnh báo.

### 7.2. Threshold check và deadman check

- Threshold check phát cảnh báo khi giá trị vượt ngưỡng, ví dụ disk usage > 90%.
- Deadman check phát cảnh báo khi dữ liệu không còn được gửi trong một khoảng thời gian.

Deadman hữu ích cho Telegraf agent, sensor hoặc service có chu kỳ ingest đều. Một dashboard trống có thể do nguồn dữ liệu ngừng gửi chứ không phải giá trị bằng 0; deadman giúp phát hiện trường hợp đó.

### 7.3. Custom check bằng Flux task

Khi điều kiện không phù hợp với threshold/deadman check có sẵn, dùng `monitor.check()` trong Flux task:

~~~flux
import "influxdata/influxdb/monitor"

option task = {
    name: "cpu-disk-check",
    every: 1m,
    offset: 15s,
}

from(bucket: "telegraf")
    |> range(start: -5m)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_percent"
    )
    |> last()
    |> monitor.check(
        crit: (r) => r._value > 90.0,
        warn: (r) => r._value > 80.0,
        info: (r) => r._value > 70.0,
        ok: (r) => r._value <= 70.0,
        messageFn: (r) =>
            if r._level == "crit" then
                "Critical: disk usage is " + string(v: r._value) + "%"
            else if r._level == "warn" then
                "Warning: disk usage is " + string(v: r._value) + "%"
            else
                "Disk usage is healthy",
        data: {
            _check_id: "disk-used-pct001",
            _check_name: "Disk utilization",
            _type: "threshold",
            tags: {},
        },
    )
~~~

`monitor.check()` tạo status record; nó không tự gửi email/Slack. Cần notification rule và endpoint để định tuyến status sang nơi nhận.

### 7.4. Notification rule và endpoint

Notification rule định nghĩa:

- Tên và chu kỳ kiểm tra.
- Offset để chờ dữ liệu đến muộn.
- Trạng thái cần gửi, ví dụ `crit` hoặc `warn`.
- Tag conditions như `service=checkout`, `environment=prod`.
- Endpoint và message template.

Endpoint giữ cấu hình kết nối tới dịch vụ bên ngoài. Tách endpoint khỏi check cho phép nhiều check dùng cùng một kênh và thay đổi đích gửi mà không phải sửa Flux query.

### 7.5. Giám sát chính pipeline cảnh báo

Không chỉ cảnh báo workload; hãy giám sát cả hệ thống cảnh báo:

- Check có run mới và tạo status không?
- Notification rule có chạy và match status không?
- Endpoint có lỗi HTTP/authentication không?
- Notification history có tăng theo trạng thái bất thường không?
- Task custom check có run thất bại hoặc chạy trễ không?

Nếu check hoạt động nhưng endpoint lỗi, hệ thống có thể ghi status mà người trực không nhận được thông báo. Cần alert độc lập cho notification delivery failure.

## 8. Chuyển cảnh báo từ Kapacitor sang InfluxDB 2.x

### 8.1. Mapping theo loại hành vi

| Kapacitor | Đích InfluxDB 2.x | Ghi chú |
| --- | --- | --- |
| Threshold `.crit()` / `.warn()` đơn giản | Threshold check | Chọn field, group/tag và ngưỡng |
| Không có điểm trong một khoảng | Deadman check | Xác định expected reporting interval |
| Biểu thức phức tạp, join hoặc state logic | Flux custom check task | Viết query và `monitor.check()` |
| `.email()`, `.slack()`, `.httpPost()` | Notification endpoint + rule | Cấu hình secret và routing riêng |
| `.stateChangesOnly()` | Status/rule behavior + kiểm tra notification history | Không giả định semantics hoàn toàn giống; test transition và recovery |
| Kapacitor batch task | Flux task | Chuyển query, time range và output |
| Kapacitor stream task | Check/Flux task hoặc hệ thống stream processor ngoài | Đánh giá latency và yêu cầu xử lý theo từng point |
| UDF/custom node | Flux function hoặc service riêng | Có thể phải viết lại logic |

### 8.2. Giữ trạng thái và khử lặp

Kapacitor AlertNode có thể gửi khi state thay đổi, theo dõi flapping và inhibit theo category/topic. Khi chuyển sang v2, cần kiểm tra:

- Cảnh báo chỉ gửi khi chuyển từ OK sang WARN/CRIT hay gửi ở mỗi lần check?
- Có gửi notification khi phục hồi về OK không?
- Có cooldown hoặc giới hạn tần suất không?
- Hai cảnh báo cùng service có được gộp không?
- Có inhibition giữa cảnh báo gốc và cảnh báo phụ thuộc không?

Nếu notification rule không thể biểu diễn đầy đủ chính sách state/inhibition cũ, dùng hệ thống incident management/alert manager bên ngoài để quản lý dedup, grouping, escalation và on-call.

### 8.3. Chuyển handler và secret

Không copy webhook URL, SMTP password hoặc token vào Flux script. Tạo notification endpoint bằng secret/credential phù hợp, kiểm soát quyền sửa endpoint và kiểm thử gửi tới kênh thử nghiệm trước khi bật rule production.

## 9. Chuyển từ InfluxDB 2.x sang InfluxDB 3

### 9.1. Không có Flux task trong InfluxDB 3

InfluxDB 3 không hỗ trợ Flux chính thức. Dù có thể dùng một số API tương thích v1/v2 để ghi hoặc query, điều đó không mang theo Flux runtime, task scheduler, `monitor.check()` hoặc notification rules của InfluxDB 2.x.

Khi chuyển sang v3:

- Viết lại truy vấn Flux bằng SQL hoặc InfluxQL.
- Thay `aggregateWindow()` bằng `DATE_BIN()` hoặc `GROUP BY time()` phù hợp.
- Thay Flux task bằng Processing Engine scheduled trigger hoặc scheduler bên ngoài.
- Thay checks/notification rules v2 bằng Processing Engine plugin, notifier plugin hoặc alert manager ngoài.
- Kiểm tra các hệ thống Cloud/managed theo đúng plan; không giả định Processing Engine hoặc plugin giống Core/Enterprise đều được bật.

### 9.2. Chọn SQL hay InfluxQL?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Giữ query InfluxQL hiện có, cần chuyển đổi ít | InfluxQL trên v3 trong phạm vi cú pháp được hỗ trợ |
| Join, window, CTE, truy vấn quan hệ hoặc tích hợp BI | SQL |
| Tổng hợp theo cửa sổ thời gian | SQL `DATE_BIN()` hoặc InfluxQL `GROUP BY time()` |
| Tự động chạy query theo lịch | Processing Engine `every:`/`cron:` hoặc scheduler ngoài |
| Cảnh báo theo từng write | Processing Engine `table:` trigger |
| Cảnh báo theo lịch hoặc deadman | Scheduled plugin hoặc alert manager ngoài |

### 9.3. SQL thay aggregateWindow()

Ví dụ Flux trước đây tính trung bình CPU theo cửa sổ 5 phút:

~~~flux
from(bucket: "metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

SQL tương đương về ý tưởng:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_time,
  host,
  AVG(usage_user) AS avg_usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, host
ORDER BY window_time, host;
~~~

`DATE_BIN()` tính mốc đầu của từng cửa sổ. Cần kiểm tra time boundaries, timezone, `NULL`, cách group theo tag và số lượng dòng trả về so với Flux cũ. Nếu cần tạo hàng cho interval trống, tìm hiểu `date_bin_gapfill()` và hàm `interpolate()`/`locf()` thay vì giả định `DATE_BIN()` tự lấp khoảng trống.

### 9.4. InfluxQL thay CQ query không đồng nghĩa có CQ scheduler

InfluxDB 3 hỗ trợ InfluxQL cho truy vấn, nhưng không nên giả định câu `CREATE CONTINUOUS QUERY` của v1 có thể chạy như một tác vụ nền trong v3. Phần query aggregate có thể được giữ hoặc chuyển sang SQL/InfluxQL; phần lịch thực thi và ghi rollup phải được thiết kế bằng Processing Engine hoặc scheduler khác.

## 10. Dùng Processing Engine thay Flux task trong InfluxDB 3

### 10.1. Ba loại trigger

Processing Engine chạy Python plugin theo trigger:

| Trigger | Cú pháp | Khi chạy | Use case |
| --- | --- | --- | --- |
| Write | `table:cpu` hoặc `all_tables` | Khi dữ liệu được flush qua WAL cho table | Enrichment, derived metric, kiểm tra sự kiện mới |
| Scheduled | `every:5m` hoặc `cron:0 0 8 * * *` | Theo interval hoặc cron 6 trường | Rollup, báo cáo, health/deadman check |
| HTTP request | `request:notify` | Khi nhận HTTP request ở endpoint plugin | Webhook, dispatcher, trigger thủ công |

Processing Engine có trong InfluxDB 3 Core và Enterprise. Core bật engine theo cấu hình plugin directory; Enterprise cluster thường chạy plugin trên process node riêng với `--mode=process` và `--plugin-dir`. Không bật plugin trên mọi node nếu không có chủ đích.

### 10.2. Ví dụ scheduled plugin cho downsampling

Plugin dưới đây minh họa cách query bằng SQL, duyệt kết quả và ghi rollup bằng `LineBuilder`. Runtime inject `LineBuilder` vào Python builtins nên không cần import. Timestamp từ SQL query được API trả về dưới dạng số nanosecond. Ví dụ giả định trigger bắt đầu gần mốc lịch; trong production, nếu invocation có thể bị queue trễ, hãy neo start/stop của query vào schedule_time thay vì wall-clock now() để mỗi lần chạy luôn xử lý đúng cửa sổ dự kiến. API hiện hành truyền schedule_time dưới dạng datetime naive theo timezone local của server và độ chính xác đến giây; chuẩn hóa timezone rõ ràng trước khi đổi thành timestamp:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    rows = influxdb3_local.query("""
        SELECT
            DATE_BIN(INTERVAL '5 minutes', time) AS window_time,
            host,
            AVG(usage_user) AS avg_usage_user
        FROM cpu
        WHERE time >= now() - INTERVAL '5 minutes'
        GROUP BY 1, host
    """)

    for row in rows:
        line = LineBuilder("cpu_5m")
        line.tag("host", row["host"])
        line.float64_field("avg_usage_user", row["avg_usage_user"])
        line.time_ns(row["window_time"])
        influxdb3_local.write_sync(line, no_sync=False)
~~~

Đăng ký trigger chạy mỗi 5 phút:

~~~bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "cpu_rollup.py" \
  --database metrics \
  cpu_rollup
~~~

Ví dụ chạy mỗi 5 phút và đọc đúng cửa sổ 5 phút đã kết thúc. Offset lịch có thể chờ một khoảng ngắn để nguồn gửi dữ liệu hoàn tất trước khi query. Nếu dữ liệu đến muộn sau cửa sổ đó, không ghi đè cùng table/tag set/timestamp để “sửa” rollup: InfluxDB 3 gộp duplicate field sets và không bảo đảm giá trị nào thắng khi cùng field bị ghi lại. Hãy ghi correction theo kiểu append-only vào bảng riêng, lưu window_time như một field và thời điểm revision làm timestamp; query phiên bản correction mới nhất theo window_time. Một phương án khác là dựng bảng mới rồi chuyển consumer sau khi xác minh.

### 10.3. Trigger theo write

Nếu điều kiện cần đánh giá gần thời gian ingest, dùng write trigger `table:<TABLE_NAME>` hoặc `all_tables`. Plugin nhận batch row sau khi dữ liệu được ghi qua WAL; có thể tính toán trực tiếp trên rows thay vì query lại toàn bộ time range.

Không dùng write trigger cho mọi bảng nếu chỉ cần một table. Giới hạn trigger theo bảng, lọc sớm, tránh query/write lặp lại dữ liệu đầu vào và tránh plugin tự kích hoạt vô hạn bằng cách ghi trở lại chính table đang theo dõi.

### 10.4. Quản lý lỗi và concurrency

Trigger có cấu hình error_behavior:

- log: ghi log lỗi và tiếp tục hoạt động.
- retry: thử chạy lại ngay sau khi invocation lỗi; giới hạn số lần retry theo cấu hình/version của engine.
- disable: vô hiệu hóa trigger để chờ xử lý thủ công.

run_async quyết định các invocation có thể chạy đồng thời hay phải tuần tự. Với rollup/alert có state, dedup hoặc thứ tự dữ liệu, ưu tiên tuần tự cho đến khi chứng minh logic an toàn khi concurrent. Theo dõi system.processing_engine_logs, trigger status và thời gian thực thi.

## 11. Cảnh báo trong InfluxDB 3

### 11.1. Processing Engine là nơi chạy logic kiểm tra

Khi đích là InfluxDB 3, có thể triển khai:

- Scheduled plugin để query SQL theo chu kỳ, ví dụ kiểm tra CPU/disk mỗi phút.
- Write plugin để đánh giá dữ liệu ngay khi batch được ghi vào table.
- HTTP plugin để nhận yêu cầu thủ công hoặc webhook từ hệ thống khác.

Plugin có thể query dữ liệu, ghi alert event/derived metric, log trạng thái và gọi tích hợp bên ngoài. Hãy xác định rõ logic đánh giá ngưỡng, thời gian duy trì điều kiện, trạng thái phục hồi, dedup key và retry behavior.

### 11.2. Notifier plugin không phải rule engine

InfluxDB 3 có official Notifier plugin. Plugin này nhận HTTP request rồi chuyển nội dung tới các kênh như Slack, Discord, HTTP webhook, SMS hoặc WhatsApp (SMS/WhatsApp cần cấu hình Twilio). Nó là bộ phân phối thông báo; plugin này không tự query dữ liệu, tính threshold hoặc quản lý trạng thái cảnh báo.

Luồng đề xuất:

~~~mermaid
flowchart TD
    A[Metrics / events in InfluxDB 3] --> B[Scheduled or write trigger]
    B --> C[Python check plugin]
    C --> D{Condition met?}
    D -->|No| E[Record healthy state / return]
    D -->|Yes| F[Dedup and state transition]
    F --> G[Write alert event]
    F --> H[POST to notifier endpoint]
    H --> I[Slack / Discord / webhook / SMS]
    G --> J[Audit and alert history]
~~~

Có thể đăng ký HTTP trigger cho notifier plugin:

~~~bash
influxdb3 create trigger \
  --database metrics \
  --path "gh:influxdata/notifier/notifier_plugin.py" \
  --trigger-spec "request:notify" \
  notification_trigger
~~~

Trigger tạo endpoint /api/v3/engine/notify. Ví dụ gửi thông báo Slack:

~~~bash
curl -X POST http://localhost:8181/api/v3/engine/notify \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "notification_text": "Critical: disk usage above threshold",
    "senders_config": {
      "slack": {
        "slack_webhook_url": "'"$SLACK_WEBHOOK_URL"'"
      }
    }
  }'
~~~

Nếu check plugin gọi notifier endpoint, cần cài dependency HTTP client phù hợp trong plugin environment và bảo vệ token/webhook bằng secret/configuration riêng. Không ghi webhook URL hoặc token vào source code hoặc query text.

### 11.3. Xây state, dedup và recovery

Khi tự viết alert plugin, cần quyết định:

- Alert identity: tổ hợp rule ID, host/device, metric và environment.
- Transition: OK → WARN → CRIT; CRIT → WARN/OK; xử lý missing data.
- Deduplication: một incident đang mở không gửi lại mỗi lần scheduler chạy.
- Cooldown/reminder: khi nào gửi nhắc lại nếu trạng thái kéo dài.
- Recovery notification: có gửi khi giá trị trở lại bình thường không?
- Delivery retry: nếu webhook lỗi, lưu pending event và retry ra sao?
- Audit: ghi lại thời gian phát hiện, threshold, giá trị, trạng thái và kết quả gửi.

Có thể lưu alert_events trong database để audit, nhưng không dùng bảng này như nguồn state duy nhất nếu nhiều trigger có thể chạy đồng thời. Với cảnh báo production phức tạp, cân nhắc để Grafana Alerting, Prometheus Alertmanager hoặc hệ thống incident management quản lý grouping, silencing, escalation và on-call; InfluxDB tập trung lưu và truy vấn dữ liệu.

### 11.4. Core, Enterprise và Cloud

- InfluxDB 3 Core: Processing Engine chạy trong server process khi plugin directory được bật.
- InfluxDB 3 Enterprise cluster: nên chạy plugin trên process node riêng với --mode=process và --plugin-dir; plugin đọc WAL của ingest nodes và query qua query nodes theo internode protocol. Khi tạo trigger, gửi lệnh tới process node và đặt --node-spec nodes:<process-node-id>; mặc định all có thể làm nhiều process node chạy cùng một trigger. Standalone process node cần InfluxDB 3 Enterprise 3.12.0+ để đọc WAL từ các ingest node khác; ở bản cũ hơn, WAL triggers trên standalone process node không chạy.
- Ví dụ pin trigger tới process node có ID process0:

~~~bash
influxdb3 create trigger \
  --trigger-spec "every:5m" \
  --path "cpu_check.py" \
  --database metrics \
  --node-spec "nodes:process0" \
  cpu_check
~~~

- InfluxDB 3 Cloud: xác minh khả năng Processing Engine, plugin và outbound network của đúng Cloud product/plan. Nếu không có plugin runtime hoặc không cho phép gọi đích ngoài, dùng scheduler/alert service bên ngoài.

Không chuyển nguyên các rule của InfluxDB 2 sang v3 bằng cách đổi tên hàm. InfluxDB 3 không có cùng mô hình _monitoring.statuses + notification rules Flux của v2.

## 12. Quy trình migration có kiểm soát

### 12.1. Giai đoạn A — kiểm kê

Tạo danh mục cho mỗi CQ, Kapacitor task, Flux task và alert:

| Trường cần ghi | Nội dung |
| --- | --- |
| ID/tên | Tên CQ/task/check/rule |
| Loại | Downsampling, rollup, threshold, deadman, custom alert, stream processing |
| Nguồn | Database/RP hoặc bucket/table, measurement, field, tags |
| Lịch | Interval, cron, time boundary, offset |
| Time range | Cửa sổ aggregate, RESAMPLE FOR, lookback |
| Biến đổi | Filter, aggregate, join, derivative, state duration, UDF |
| Đầu ra | Measurement/bucket/table, field names, tag keys |
| Cảnh báo | Threshold, severity, state transitions, dedup, recovery |
| Đích gửi | Slack, email, HTTP, PagerDuty, incident manager |
| Phụ thuộc | Dashboard, retention, task khác, API consumer |
| Chủ sở hữu | Team chịu trách nhiệm và runbook |

### 12.2. Giai đoạn B — phân loại đích đến

Chọn cơ chế theo destination:

| Đích | Rollup/aggregation | Alerting |
| --- | --- | --- |
| InfluxDB 1.x giữ nguyên | Giữ CQ; Kapacitor cho stream/batch alert | Kapacitor TICKscript và handlers |
| InfluxDB 2.x | Flux task | Threshold/deadman/custom checks + notification rules/endpoints |
| InfluxDB 3 Core | SQL + Processing Engine scheduled trigger hoặc scheduler ngoài | Processing Engine plugin + notifier/external alert manager |
| InfluxDB 3 Enterprise | SQL + Processing Engine trên process node hoặc scheduler ngoài | Processing Engine + notifier/external alert manager |
| InfluxDB 3 Cloud | SQL/InfluxQL và scheduler được hỗ trợ bởi dịch vụ | Cơ chế alert được hỗ trợ bởi Cloud product hoặc hệ thống ngoài |

Không bắt buộc mọi CQ phải tiếp tục tồn tại sau khi chuyển sang v3. Nếu dashboard có thể truy vấn trực tiếp trên raw data với hiệu năng đáp ứng, có thể bỏ rollup thay vì tái tạo một task không còn cần thiết.

### 12.3. Giai đoạn C — chuyển từng loại logic

1. Chuyển database/RP sang bucket hoặc database/table đúng destination.
2. Chuyển source measurement/field/tag và xác minh kiểu dữ liệu.
3. Chuyển time window, offset, late-data lookback và empty-window behavior.
4. Chuyển output measurement/bucket/table và tên field.
5. Chuyển alert condition, severity, state transition và recovery.
6. Chuyển notification destination, secret và routing.
7. Chuyển quyền token/service account sang quyền tối thiểu.
8. Ghi lại logic không có mapping trực tiếp và quyết định viết lại hoặc dùng hệ thống ngoài.

### 12.4. Giai đoạn D — chạy canary

Chạy pipeline mới song song với pipeline cũ nhưng dùng output riêng:

- cpu_hourly_legacy cho CQ cũ.
- cpu_hourly_candidate cho task mới.

So sánh cùng time range:

- Timestamp của cửa sổ và độ lệch ranh giới.
- Số group/series theo tag.
- Giá trị mean/sum/min/max.
- Cách xử lý interval trống và late data.
- Số lượng record, null và field type.
- Thời gian query và thời gian task hoàn tất.

Đối với alert, gửi sang channel thử nghiệm hoặc endpoint test. Tạo tình huống OK → WARN → CRIT → OK và kiểm tra số thông báo, message, dedup và recovery.

### 12.5. Giai đoạn E — cutover

Chỉ sau khi canary đạt tiêu chí:

1. Dừng hoặc disable pipeline cũ theo từng task.
2. Bật pipeline mới với lịch production.
3. Chuyển dashboard/query consumer sang output mới.
4. Theo dõi task run, processing logs, output write errors và notification delivery.
5. Giữ cấu hình/script cũ và dữ liệu cũ trong thời gian rollback đã định.
6. Xóa task/CQ/handler cũ sau khi owner xác nhận không còn consumer.

Không để cả CQ cũ và Flux task mới ghi cùng measurement trong thời gian dài nếu chưa có chính sách chống ghi trùng và kiểm soát point identity.

### 12.6. Rollback

Runbook rollback cần xác định:

- Cách disable task/trigger mới.
- Cách bật lại CQ/Kapacitor task hoặc alert cũ.
- Output nào là nguồn chính trong từng thời điểm.
- Có cần backfill khoảng dữ liệu trong lúc cutover không?
- Cách xử lý rollup bị ghi trùng hoặc khác timestamp.
- Cách tránh hai hệ thống cùng gửi cảnh báo cho một incident.

Rollback không chỉ là bật lại query cũ. Cần khôi phục cả scheduler, alert routes, credentials và dashboard consumers.

## 13. Kiểm thử tương đương và chất lượng dữ liệu

### 13.1. Kiểm thử downsampling

Với mỗi task/CQ:

1. Chọn khoảng thời gian có dữ liệu bình thường, dữ liệu đến muộn và interval trống.
2. Chạy query nguồn độc lập để tính expected aggregate.
3. So sánh output legacy và candidate theo từng tag group.
4. Kiểm tra timestamp window boundary và timezone.
5. Kiểm tra giá trị null, fill, empty window và precision.
6. Chạy lại cùng time range để xác minh idempotency.
7. Đo execution duration và tài nguyên query.

### 13.2. Kiểm thử alert

Tạo các trường hợp:

- Giá trị dưới ngưỡng.
- Vượt WARN nhưng chưa tới CRIT.
- Vượt CRIT liên tục nhiều chu kỳ.
- Trở lại OK.
- Không có dữ liệu (deadman/missing data).
- Query hoặc notification endpoint lỗi.
- Hai alert cùng group xảy ra đồng thời.

Kiểm tra người nhận, nội dung, severity, link dashboard/runbook, dedup, reminder và recovery message. Một cảnh báo đúng ngưỡng nhưng gửi sai team vẫn là migration thất bại.

### 13.3. Kiểm thử vận hành task/trigger

- Task v2: xem run history, scheduledFor, startedAt, retry và logs.
- InfluxDB 3 Processing Engine: xem trigger state, system.processing_engine_logs, thời gian chạy, retry/disable behavior và số lần invocation.
- Kapacitor: xác minh task state, alert history và handler delivery.
- Scheduler ngoài: theo dõi job run, queue, retry và timeout.

Đặt cảnh báo cho chính pipeline nếu task/trigger không chạy, bị disable, chạy chậm kéo dài hoặc endpoint không gửi được notification.

## 14. Những khác biệt về thời gian và dữ liệu cần kiểm tra

### 14.1. Cửa sổ aggregate và lịch chạy là hai trục riêng

Một task có thể chạy mỗi 5 phút nhưng tính dữ liệu 30 phút gần nhất. Không suy ra time range từ schedule:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Schedule | Bao lâu chạy một lần? |
| Query range | Mỗi lần đọc lại bao nhiêu dữ liệu? |
| Window | Mỗi output đại diện cho khoảng thời gian nào? |
| Offset | Trì hoãn lịch hay dịch ranh giới bucket? |
| Late-data policy | Dữ liệu đến muộn được tính lại trong bao lâu? |

Ghi lại cả năm thuộc tính trong migration spec. Đây là nguyên nhân phổ biến khiến rollup mới có số liệu gần đúng nhưng lệch thời gian hoặc thiếu điểm.

### 14.2. Time boundary và timezone

CQ dùng các mốc thời gian được InfluxDB căn sẵn. Flux aggregateWindow và SQL DATE_BIN cũng có quy tắc căn cửa sổ riêng. Khi so sánh:

- Dùng UTC trong query và dữ liệu nếu có thể.
- Chọn cùng origin timestamp khi dùng DATE_BIN nếu cần khớp ranh giới.
- So sánh timestamp đầu cửa sổ, không chỉ so sánh giá trị aggregate.
- Kiểm tra daylight saving time nếu nghiệp vụ báo cáo theo giờ địa phương.
- Không dùng task offset như cách thay thế cho aggregate-window offset.

### 14.3. Empty window, fill và missing data

CQ cơ bản không ghi kết quả cho interval không có dữ liệu và bỏ qua fill nếu dùng basic syntax. Flux aggregateWindow có createEmpty và các hàm fill riêng; SQL v3 có date_bin_gapfill cùng interpolate/locf trong phạm vi hỗ trợ.

Đừng tự động chuyển missing interval thành 0. Với CPU usage, 0 có thể là số đo hợp lệ; với deadman, không có điểm thường có nghĩa nguồn ngừng gửi. Chọn semantics rõ ràng:

- Không có điểm (null/không tạo row).
- Giữ giá trị gần nhất (LOCF).
- Nội suy giữa hai điểm.
- Ghi 0 chỉ khi nghiệp vụ xác nhận 0 là giá trị đúng.

### 14.4. Tag và field trong rollup

Kiểm tra tag grouping trước/sau migration:

- CQ INTO có thể biến tag thành field nếu không giữ tag bằng GROUP BY *.
- Flux group key quyết định cách chia bảng và aggregate.
- Flux pivot và to có quy tắc ghi dữ liệu riêng; kiểm tra field có bị biến thành tag.
- InfluxDB 3 lưu tag/field theo data model mới; SQL query có thể trả cột khác cách Flux biểu diễn.

Nếu dashboard filter theo host, region hoặc device, các thuộc tính đó phải còn ở dạng cột/tag phù hợp trong rollup mới. Một rollup mất tag có thể vẫn có cùng mean nhưng dashboard không thể lọc đúng.

### 14.5. Tránh duplicate và hai writer

Trong thời gian canary:

- Dùng measurement/bucket/table candidate riêng.
- Không để CQ và task cùng ghi một output nếu chưa xác định semantics ghi trùng.
- Đảm bảo task retry tạo kết quả xác định.
- Kiểm tra duplicate point theo time + tag set.
- Khi backfill, xác định khoảng thời gian được phép ghi lại và cách đối soát với dữ liệu realtime.

Với InfluxDB 3, một point có cùng table, tag set và timestamp là duplicate. Field sets được hợp nhất, nhưng nếu hai write đặt cùng field thì giá trị cuối cùng không được bảo đảm; không dùng ghi lặp cùng identity để cập nhật rollup. Với v1/v2 TSM, duplicate field values theo quy tắc ghi sau thắng; vì vậy cần kiểm thử khác biệt semantics theo destination. Khi cần sửa rollup ở v3, dùng append-only correction table có window_time và revision timestamp riêng, rồi query bản correction mới nhất.

## 15. Troubleshooting migration

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| CQ không có trong file export | Chưa chạy đúng upgrade/export path hoặc quyền admin thiếu | Chạy SHOW CONTINUOUS QUERIES, lưu kết quả thủ công |
| Flux task chạy nhưng không có output | Sai bucket, organization, filter measurement/field hoặc quyền ghi | Kiểm tra bucket mapping và task run logs |
| Rollup thiếu tag | Group key không giữ tag hoặc GROUP BY * chưa được ánh xạ | Kiểm tra Flux group và output schema |
| Output nhiều tag bất thường | Pivot + to ghi field column thành tag | Kiểm tra experimental.to và schema đích |
| Rollup lệch một cửa sổ | Nhầm schedule offset với window offset hoặc sai origin | So sánh aggregateWindow/DATE_BIN boundaries |
| Thiếu dữ liệu đến muộn | Lookback FOR/range quá ngắn hoặc task offset không đủ | Tăng lookback có đo lường và tính lại cửa sổ |
| Task v2 chạy trễ | Task queue bận hoặc execution duration dài | Xem scheduledFor, startedAt, tối ưu query và concurrency |
| Task chạy lại tạo dữ liệu sai | Query không idempotent hoặc window range thay đổi | Dùng time range xác định và output riêng; kiểm tra duplicate |
| Không nhận alert v2 | Check tạo status nhưng rule/endpoint không match hoặc endpoint lỗi | Kiểm tra _monitoring.statuses, notification history và endpoint |
| Alert bị gửi lặp | Rule schedule quá dày hoặc thiếu dedup/state management | Điều chỉnh rule, dùng incident manager để dedup/escalate |
| Kapacitor alert không có mapping trực tiếp | TICKscript dùng UDF, state duration, inhibition hoặc flapping | Viết custom check/plugin hoặc chuyển logic sang alert manager ngoài |
| Flux task không chạy ở v3 | InfluxDB 3 không hỗ trợ Flux | Viết lại bằng SQL + Processing Engine/scheduler |
| Processing Engine trigger bị disable | Plugin lỗi và error_behavior=disable | Xem processing logs, sửa plugin và enable trigger lại |
| v3 notifier không gửi | Sai webhook, auth, plugin dependency hoặc outbound network | Kiểm tra notifier logs, HTTP status, package và secret |
| Core có trigger nhưng Enterprise cluster không chạy | Chưa có process node/plugin directory hoặc internode config | Kiểm tra process mode, plugin-dir và internode connectivity |

## 16. Lab: chuyển một CQ và một cảnh báo

### Bước 1. Tạo baseline CQ

Trong InfluxDB 1.x lab, tạo CQ tổng hợp CPU theo phút/host và một CQ resample 30 phút. Lưu câu lệnh, time range, tag grouping và kết quả mẫu.

### Bước 2. Kiểm kê Kapacitor

Tạo TICKscript cảnh báo khi CPU vượt ngưỡng và chỉ gửi khi state thay đổi. Lưu handler test channel, state transitions và nội dung message.

### Bước 3. Chuyển CQ sang InfluxDB 2.x

Tạo bucket raw và rollup. Viết Flux task theo mục 5.3 và 5.4. Chạy thủ công query với absolute time range để backfill một khoảng nhỏ, sau đó bật lịch task trong môi trường lab.

### Bước 4. Chuyển alert sang InfluxDB 2.x

Tạo threshold hoặc custom check dùng monitor.check, sau đó tạo notification endpoint và rule tới channel test. Thử lần lượt OK, WARN, CRIT và recovery.

### Bước 5. Chuyển rollup sang InfluxDB 3

Viết SQL dùng DATE_BIN và so sánh với output Flux. Nếu cần lưu rollup, tạo scheduled Python plugin theo mục 10.2 và ghi sang table riêng.

### Bước 6. Chuyển alert sang InfluxDB 3

Tạo scheduled plugin kiểm tra threshold bằng SQL hoặc write trigger theo table. Ghi alert event và gửi thử tới notifier plugin/HTTP endpoint hoặc alert manager ngoài. Kiểm tra dedup và recovery.

### Bước 7. So sánh và cutover thử

So sánh dữ liệu cùng time range, cùng tag group và cùng window. Chỉ sau khi output và alert tương đương mới tắt pipeline cũ trong lab.

### Tiêu chí hoàn thành

- Có danh mục CQ và Kapacitor task với schedule, source, output và alert handlers.
- Có một Flux task thay CQ trong InfluxDB 2.x.
- Có một check + notification rule gửi được cảnh báo v2.
- Có một SQL query DATE_BIN thay aggregate Flux trong InfluxDB 3.
- Có một Processing Engine trigger hoặc scheduler ngoài chạy logic v3.
- Đã thử late data, empty window, duplicate run và alert recovery.
- Có phương án rollback và xác định nguồn dữ liệu authoritative.

## 17. Checklist trước khi đưa migration vào production

- [ ] Đã đọc và lưu toàn bộ SHOW CONTINUOUS QUERIES.
- [ ] Đã export Kapacitor tasks, TICKscript, UDF, handlers và alert routing.
- [ ] Đã phân loại mỗi CQ thành rollup cần giữ, query có thể chạy trực tiếp hoặc logic có thể bỏ.
- [ ] Đã xác định đích là InfluxDB 2.x hay InfluxDB 3 Core/Enterprise/Cloud.
- [ ] Đã xác minh database/RP → bucket mapping và retention.
- [ ] Đã chuyển GROUP BY time, RESAMPLE EVERY/FOR, offset và backfill.
- [ ] Đã xác minh tag grouping, field type, measurement name và output bucket/table.
- [ ] Đã kiểm tra pivot/to nếu có nhiều field.
- [ ] Đã cấu hình task run history, retry và cảnh báo task failure.
- [ ] Đã tạo checks, notification rules và endpoints trong InfluxDB 2.x nếu đích là v2.
- [ ] Đã viết lại Flux query thành SQL/InfluxQL nếu đích là v3.
- [ ] Đã xác định Processing Engine hoặc scheduler ngoài cho lịch v3.
- [ ] Đã xác định alert state, dedup, flapping, cooldown, recovery và escalation.
- [ ] Đã bảo vệ token, webhook URL, SMTP password và secret.
- [ ] Đã chạy canary với output riêng và so sánh cùng time range.
- [ ] Đã kiểm tra late data, empty windows, timezone và timestamp boundaries.
- [ ] Đã kiểm tra duplicate writes và task retry.
- [ ] Đã test alert OK → WARN → CRIT → OK và notification delivery failure.
- [ ] Đã xác định cutover owner, rollback trigger và nguồn dữ liệu authoritative.
- [ ] Chỉ tắt pipeline cũ sau khi consumer và dashboard đã chuyển.

## 18. Câu hỏi tự kiểm tra

1. **CQ dùng để làm gì?** Chạy InfluxQL định kỳ trên dữ liệu realtime và ghi aggregate vào measurement đích.
2. **Kapacitor khác CQ ở điểm nào?** Kapacitor là dịch vụ riêng xử lý stream/batch và phát alert bằng TICKscript.
3. **CQ GROUP BY time(1h) ánh xạ sang gì trong Flux?** aggregateWindow(every: 1h, ...) và task schedule tương ứng.
4. **RESAMPLE EVERY 1m FOR 30m ánh xạ ra sao?** Task every: 1m và query range(start: -30m).
5. **Vì sao CQ cần GROUP BY *?** Để giữ tag trong output INTO; nếu không tag có thể thành field.
6. **Flux task offset có giống aggregate-window offset không?** Không; task offset trì hoãn lịch, aggregateWindow offset dịch ranh giới bucket.
7. **Flux task có đảm bảo chạy đúng giây được lên lịch không?** Không; task có thể bị queue và chạy trễ.
8. **monitor.check() có gửi email không?** Không; nó tạo status. Notification rule và endpoint mới gửi thông báo.
9. **Deadman check phát hiện gì?** Nguồn không còn gửi dữ liệu trong khoảng thời gian kỳ vọng.
10. **InfluxDB 3 có hỗ trợ Flux task không?** Không; cần viết lại query bằng SQL/InfluxQL và lịch bằng Processing Engine hoặc scheduler ngoài.
11. **DATE_BIN() thay chức năng nào?** Tính mốc đầu của time window để group và aggregate trong SQL.
12. **Processing Engine có những trigger nào?** Write, scheduled và HTTP request.
13. **Notifier plugin có tự đánh giá threshold không?** Không; nó phân phối thông báo từ request đầu vào.
14. **Vì sao cần canary output riêng?** Để so sánh logic mới/cũ mà không trộn hoặc ghi đè dữ liệu production.
15. **Điều gì cần giữ khi chuyển alert?** Threshold, state transition, dedup, recovery, routing, secret và escalation.

## 19. Tài liệu tham khảo chính thức

- [InfluxDB 1.x — Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/): cú pháp CQ, lịch, RESAMPLE, tag preservation và backfill.
- [InfluxDB OSS 2.x — Migrate continuous queries to tasks](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/migrate-cqs/): mapping InfluxQL CQ sang Flux tasks, aggregateWindow, RESAMPLE, to và pivot.
- [InfluxDB OSS 2.x — Task configuration options](https://docs.influxdata.com/influxdb/v2/process-data/task-options/): every, cron và offset.
- [InfluxDB OSS 2.x — Task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/): scheduled/started time, logs và queue behavior.
- [InfluxDB OSS 2.x — Run and retry tasks](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/run-task/): CLI/API để chạy lại và retry failed task runs.
- [InfluxDB OSS 2.x — Monitor data and send alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/): checks, notification rules và endpoints.
- [InfluxDB OSS 2.x — Custom checks](https://docs.influxdata.com/influxdb/v2/monitor-alert/custom-checks/): custom check bằng Flux task và monitor.check.
- [Flux — influxdb.wideTo()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/wideto/): ghi dữ liệu wide/pivoted; thay thế experimental.to() từ Flux 0.174.
- [InfluxDB 3 Core — Line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity và cảnh báo duplicate overwrite không xác định.
- [Flux — monitor.check()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/monitor/check/): status levels và ví dụ threshold check.
- [Kapacitor — TICKscript nodes](https://docs.influxdata.com/kapacitor/v1/reference/nodes/): stream/batch nodes và alert processing.
- [Kapacitor — AlertNode](https://docs.influxdata.com/kapacitor/v1/reference/nodes/alert_node/): severity, state changes, flapping và event handlers.
- [InfluxDB 3 — Which product should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): khác biệt v1/v2/v3 và giới hạn Flux.
- [Flux — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): Flux maintenance mode và không hỗ trợ trên InfluxDB 3.
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): DATE_BIN, date_bin_gapfill, interpolate và locf.
- [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): write/scheduled/HTTP triggers và plugin lifecycle.
- [InfluxDB 3 Core — Processing Engine Python API](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): query, write, LineBuilder, timestamp và plugin entry points.
- [InfluxDB 3 Core — Notifier plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/notifier/): Slack, Discord, HTTP webhook, SMS và WhatsApp dispatcher.
- [InfluxDB 3 Enterprise — Notifier plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/notifier/): notifier dispatcher trong Enterprise.
- [InfluxDB 3 Enterprise — Processing Engine in a cluster](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/): process node, WAL trigger và internode query/write.

**Kết quả cần nhớ:** CQ, Kapacitor, Flux task và InfluxDB 3 Processing Engine không phải các tên khác nhau của cùng một scheduler. Khi đích là v2, chuyển CQ thành Flux task và chuyển alert thành checks + notification rules/endpoints. Khi đích là v3, viết lại query bằng SQL/InfluxQL, dùng DATE_BIN cho time windows và chọn Processing Engine hoặc scheduler ngoài; cảnh báo cần có logic state/dedup riêng và notifier chỉ đảm nhận gửi thông báo. Hãy kiểm thử time boundaries, late data, empty windows, tag/field schema, retry và alert recovery trước cutover.
