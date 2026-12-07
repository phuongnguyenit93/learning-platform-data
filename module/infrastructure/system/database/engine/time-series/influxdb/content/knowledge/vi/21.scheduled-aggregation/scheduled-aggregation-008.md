# Theo dõi trạng thái chạy, thời gian thực thi và lỗi của task

> **Chương:** Tổng hợp định kỳ  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Theo dõi sức khỏe của tác vụ tổng hợp định kỳ từ lúc được lên lịch đến khi hoàn tất: trạng thái cấu hình, trạng thái từng lần chạy, độ trễ xếp hàng, thời gian thực thi, nhật ký lỗi và chất lượng dữ liệu đầu ra. Bài phân biệt Continuous Query của InfluxDB 1.x, Flux Task của InfluxDB 2.x và Scheduled Trigger của Processing Engine trong InfluxDB 3 Core/Enterprise.

## 1. Vì sao phải theo dõi task sau khi đã tạo?

Một task downsample dữ liệu cảm biến mỗi 5 phút có thể được khai báo đúng cú pháp, xuất hiện trong danh sách quản trị và vẫn không tạo ra dữ liệu tổng hợp đúng hạn. Nguyên nhân có thể là task bị đặt inactive, scheduler đang xếp hàng, query chạy quá lâu, token không có quyền đọc/ghi, nguồn dữ liệu đến trễ hoặc plugin phát sinh exception.

Chỉ nhìn thấy task trong danh sách không chứng minh task đã chạy. Chỉ thấy một lần chạy thành công cũng không chứng minh dữ liệu đầu ra đầy đủ. Cần quan sát ít nhất ba lớp:

1. **Trạng thái cấu hình:** task/trigger có được bật và lịch chạy có đúng không?
2. **Trạng thái lần chạy:** lần chạy đã được xếp lịch, bắt đầu, thành công, thất bại hay bị hủy? Nó chờ bao lâu và chạy mất bao lâu?
3. **Kết quả nghiệp vụ:** khoảng thời gian nào đã được tổng hợp, bao nhiêu điểm được ghi, dữ liệu đích có mới và đầy đủ không?

| Lớp theo dõi | Câu hỏi | Dấu hiệu |
|---|---|---|
| Cấu hình | Task có active không? Lịch có đúng không? | active/inactive, cron/every, offset, trigger disabled |
| Thực thi | Lần chạy gần nhất ra sao? | scheduled, started, success, failed, canceled |
| Hiệu năng | Có bị trễ hoặc chạy lâu không? | queue lag, runtime, completion delay |
| Lỗi | Vì sao thất bại? | error message, exception, query/write error |
| Đầu ra | Tổng hợp có đúng không? | thời điểm mới nhất, số point, khoảng thời gian đã phủ |

Một quy trình giám sát tốt kết hợp lịch sử thực thi với kiểm tra freshness và completeness của measurement/table đích.

## 2. Phân biệt trạng thái task và trạng thái lần chạy

### 2.1. Trạng thái cấu hình không phải kết quả thực thi

Trong InfluxDB 2.x, một task có trạng thái cấu hình:

- **active:** scheduler có thể tạo các lần chạy theo lịch.
- **inactive:** các lần chạy theo lịch bị hủy và không cho phép chạy thủ công.

Trạng thái này không cho biết lần chạy gần nhất thành công hay thất bại. Một task có thể active nhưng tất cả lần chạy đều failed. Ngược lại, task inactive vẫn có thể có lịch sử các lần chạy success trước đó.

InfluxDB 2.x còn cung cấp các trường tóm tắt của task:

- lastRunStatus: trạng thái lần chạy đã hoàn tất gần nhất, thường là failed, success hoặc canceled.
- lastRunError: thông tin lỗi của lần chạy gần nhất nếu có.
- latestCompleted: thời điểm lần chạy theo lịch gần nhất hoàn tất.

### 2.2. Trạng thái của từng lần chạy trong InfluxDB 2.x

Task run API biểu diễn vòng đời một lần chạy bằng các trạng thái:

| Status | Ý nghĩa | Cách xử lý |
|---|---|---|
| scheduled | Đã tạo run record và đang chờ đến lượt thực thi | Theo dõi thời gian chờ và hàng đợi |
| started | Đã bắt đầu thực thi | Theo dõi runtime; nếu kéo dài bất thường thì xem log |
| success | Đã hoàn tất thành công | Kiểm tra dữ liệu đầu ra và freshness |
| failed | Thực thi thất bại | Đọc log, xác định nguyên nhân, sau đó mới retry |
| canceled | Lần chạy bị hủy | Xác minh ai/hành động nào đã hủy và có cần chạy bù không |

Không gộp trạng thái task và trạng thái run vào một cột dashboard. Ví dụ, task active + run failed là task vẫn được bật nhưng lần chạy đó đã lỗi; task inactive + run success có thể chỉ là lịch sử trước khi task bị tắt.

### 2.3. Những mốc thời gian cần phân biệt

Một run của InfluxDB 2.x có thể cung cấp:

- requestedAt: lúc người dùng yêu cầu chạy thủ công.
- scheduledFor: mốc lịch được dùng cho tùy chọn now của task run.
- startedAt: lúc thực tế bắt đầu chạy.
- finishedAt: lúc hoàn tất.

Từ các mốc này, tính ba chỉ số:

\[
queue\_lag = startedAt - scheduledFor
\]

\[
runtime = finishedAt - startedAt
\]

\[
completion\_delay = finishedAt - scheduledFor
\]

Ví dụ:

| Mốc | Thời điểm |
|---|---|
| scheduledFor | 12:00:00.000 |
| startedAt | 12:00:08.000 |
| finishedAt | 12:00:11.500 |

Kết quả:

- queue_lag = 8 giây.
- runtime = 3,5 giây.
- completion_delay = 11,5 giây.

Nếu run chưa bắt đầu thì chưa tính được runtime. Nếu run đang started nhưng chưa có finishedAt, runtime tạm thời là thời điểm hiện tại trừ startedAt; cần đặt ngưỡng timeout để phát hiện run bị treo hoặc chạy quá lâu.

Không lấy thời gian hoàn tất trừ requestedAt cho mọi trường hợp: requestedAt chỉ có ý nghĩa với lần chạy được yêu cầu thủ công. Với lịch tự động, scheduledFor là mốc phù hợp để đo độ trễ lịch.

## 3. InfluxDB 1.x: theo dõi Continuous Query

InfluxDB OSS 1.x dùng InfluxQL Continuous Query (CQ) để chạy aggregate định kỳ. CQ không có mô hình task-run API với từng run record như InfluxDB 2.x. Vì vậy cần kết hợp danh sách CQ, log của CQ service và thống kê trong database nội bộ.

### 3.1. Kiểm tra CQ đã được khai báo

Chạy:

~~~sql
SHOW CONTINUOUS QUERIES
~~~

Lệnh liệt kê các CQ theo database và hiển thị câu query. Nó giúp xác minh tên CQ, database, measurement nguồn, measurement đích và chu kỳ GROUP BY time(). Lệnh này không phải lịch sử từng lần chạy và không cho biết runtime của lần chạy vừa qua.

Chỉ admin user mới được phép thao tác quản lý CQ. Nếu CQ không xuất hiện, kiểm tra database hiện hành, quyền quản trị và cấu hình Continuous Queries.

### 3.2. Bật log và execution statistics

Trong influxdb.conf:

~~~toml
[continuous_queries]
  enabled = true
  log-enabled = true
  query-stats-enabled = true
  run-interval = "1s"
~~~

Ý nghĩa:

- enabled: bật/tắt dịch vụ CQ.
- log-enabled: ghi log sự kiện CQ; mặc định true.
- query-stats-enabled: ghi thống kê thực thi CQ vào monitor store; mặc định false.
- run-interval: chu kỳ kiểm tra xem CQ nào cần chạy; mặc định 1 giây.

Có thể bật thống kê bằng biến môi trường INFLUXDB_CONTINUOUS_QUERIES_QUERY_STATS_ENABLED nếu triển khai quản lý cấu hình qua environment. Thay đổi cấu hình cần áp dụng theo quy trình restart/reload phù hợp với cách cài đặt.

### 3.3. Đọc thống kê trong _internal.cq_query

Khi query-stats-enabled được bật, mỗi lần CQ hoàn tất, InfluxDB ghi chi tiết thực thi vào measurement cq_query trong monitor database, mặc định là _internal.

Các tag/field quan trọng:

| Tên | Loại | Ý nghĩa |
|---|---|---|
| db | Tag | Database chứa CQ |
| cq | Tag | Tên Continuous Query |
| durationNS | Field | Thời gian thực thi query, nanosecond |
| startTime | Field | Biên dưới của time range CQ đã xử lý, Unix nanosecond |
| endTime | Field | Biên trên của time range CQ đã xử lý, Unix nanosecond |
| pointsWrittenOK | Field | Số point ghi thành công vào measurement đích |

Ví dụ lấy 20 lần thực thi gần nhất của CQ tổng hợp theo giờ:

~~~sql
SELECT
    "durationNS",
    "startTime",
    "endTime",
    "pointsWrittenOK"
FROM "_internal"."cq_query"
WHERE "db" = 'telemetry'
  AND "cq" = 'cq_hourly'
ORDER BY time DESC
LIMIT 20;
~~~

durationNS là nanosecond, vì vậy đổi sang millisecond bằng cách chia cho 1.000.000 hoặc sang second bằng cách chia cho 1.000.000.000. Không nhầm startTime/endTime của cửa sổ dữ liệu CQ xử lý với thời điểm bắt đầu/kết thúc thực thi trên máy chủ; thời lượng thực thi được biểu diễn bởi durationNS.

### 3.4. Theo dõi bộ đếm thành công/thất bại

Measurement cq trong _internal chứa các bộ đếm queryOk và queryFail cho Continuous Query. Đây là bộ đếm tổng hợp của subsystem, không phải lịch sử chi tiết của từng run. Dùng chúng để nhận biết xu hướng lỗi tổng thể; dùng cq_query và log để xác định CQ nào, thời điểm nào và chạy trong bao lâu.

Ví dụ:

~~~sql
SELECT
    last("queryOk"),
    last("queryFail")
FROM "_internal"."cq";
~~~

Nếu queryFail tăng, đối chiếu log CQ và cq_query theo db/cq. Lưu ý các số liệu _internal là dữ liệu nội bộ phục vụ quan sát; tài liệu InfluxDB cảnh báo cấu trúc và dữ liệu trong _internal có thể thay đổi giữa các phiên bản.

### 3.5. Kiểm tra log CQ

Khi log-enabled bật, log CQ có thể cho biết thời điểm chạy, số point ghi và lỗi phát sinh. Đối chiếu tên CQ, database, time range và điểm đích. Nếu CQ không chạy, kiểm tra thêm:

- continuous_queries.enabled có đang true không.
- GROUP BY time() có đúng lịch mong muốn không.
- run-interval có phù hợp với CQ chạy thường xuyên nhất không.
- Database và retention policy đích còn tồn tại không.
- Server time/NTP có chính xác không.
- CQ có đang xử lý quá nhiều dữ liệu hoặc ghi vào measurement có schema không tương thích không.

## 4. InfluxDB 2.x: lịch sử Task Run và log

InfluxDB OSS 2.x dùng Flux Tasks. Đây là thế hệ có API lịch sử từng lần chạy rõ ràng nhất trong ba mô hình được trình bày ở bài này.

### 4.1. Xem task trong UI

Trong giao diện InfluxDB:

1. Mở mục Tasks.
2. Tìm task cần kiểm tra.
3. Mở menu thao tác của task.
4. Chọn View Task Runs.
5. Chọn View Logs cạnh run cần điều tra.

Run history hiển thị thời điểm, trạng thái và các mốc thực thi. Logs cung cấp thông điệp của từng sự kiện, bao gồm lý do thất bại nếu task run lỗi.

### 4.2. Xem run history bằng CLI

Liệt kê task để tìm ID:

~~~bash
influx task list
~~~

Lấy lịch sử run của task:

~~~bash
influx task run list --task-id=0000000000000000
~~~

CLI hiển thị danh sách run, nhưng tài liệu OSS 2.x ghi nhận log chi tiết từng run chưa được cung cấp qua CLI. Khi cần điều tra nguyên nhân, dùng UI hoặc API.

### 4.3. Lấy danh sách run bằng HTTP API

Endpoint:

~~~http
GET /api/v2/tasks/{taskID}/runs
~~~

Ví dụ:

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs?limit=100&afterTime=2026-12-01T00:00:00Z" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

API hỗ trợ giới hạn số run và lọc thời gian:

- limit: số run tối đa trả về; mặc định 100.
- afterTime: chỉ lấy run được lên lịch sau thời điểm này.
- beforeTime: chỉ lấy run được lên lịch trước thời điểm này.
- after: phân trang tiếp sau một run ID.

Response có links.next/prev để phân trang. Không chỉ đọc 100 run đầu tiên rồi kết luận task không còn chạy; nếu task chạy thường xuyên, cần lấy tiếp các trang hoặc lọc theo time range.

Một run record có các trường chính:

| Trường | Ý nghĩa |
|---|---|
| id | ID của run |
| taskID | ID task sở hữu run |
| status | scheduled, started, failed, success hoặc canceled |
| scheduledFor | Mốc lịch dùng cho thời gian now của task |
| requestedAt | Thời điểm yêu cầu chạy thủ công |
| startedAt | Thời điểm thực tế bắt đầu |
| finishedAt | Thời điểm kết thúc |
| flux | Script Flux được chạy |
| log | Các log event gắn với run |

Dùng RFC3339/RFC3339Nano và giữ timezone khi tính thời lượng. Không bỏ phần offset UTC hoặc làm tròn mili giây trước khi tính runtime.

### 4.4. Xem trạng thái tóm tắt của task

Endpoint:

~~~http
GET /api/v2/tasks/{taskID}
~~~

Các trường lastRunStatus, lastRunError và latestCompleted giúp xây dựng bảng trạng thái nhanh cho nhiều task. Tuy nhiên, chúng chỉ tóm tắt lần chạy gần nhất đã hoàn tất. Khi cần phân tích chuỗi lỗi, thời gian chờ hoặc runtime theo từng lần, phải đọc runs endpoint.

### 4.5. Lấy log của một run

Endpoint khuyến nghị khi điều tra một lần chạy cụ thể:

~~~http
GET /api/v2/tasks/{taskID}/runs/{runID}/logs
~~~

Ví dụ:

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs/RUN_ID/logs" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

Mỗi log event có thời điểm, runID và message. Khi run thất bại, log có thể chứa lý do lỗi. Có thể lấy toàn bộ log theo task qua:

~~~http
GET /api/v2/tasks/{taskID}/logs
~~~

Endpoint task-level trả các event log kèm runID, giúp lọc lỗi của nhiều lần chạy mà không cần gọi từng run riêng.

### 4.6. Phân biệt chạy thủ công và retry

Có hai thao tác khác nhau:

- Tạo một run mới: POST /api/v2/tasks/{taskID}/runs. Run mới được yêu cầu bắt đầu ngay và có thể chạy đồng thời với lịch tự động.
- Retry một run cũ: POST /api/v2/tasks/{taskID}/runs/{runID}/retry. Thao tác này đưa chính run cũ vào hàng đợi để thử lại, thay vì tạo một run mới. Task phải ở trạng thái active.

Không bấm chạy thủ công nhiều lần chỉ vì run đang chờ. Việc đó có thể tạo các lần chạy đồng thời và ghi đè/ghi trùng dữ liệu aggregate. Trước khi retry, sửa nguyên nhân lỗi và xác nhận query ghi ra dữ liệu có thể chạy lặp an toàn.

## 5. Hiểu độ trễ lịch và thời gian thực thi của Task 2.x

### 5.1. InfluxDB không cam kết bắt đầu đúng chính xác giờ hẹn

Task được scheduler đưa vào hàng đợi. Trong thời điểm hệ thống bận, các task được xếp hàng và xử lý theo thứ tự gửi. Vì vậy:

- scheduledFor là mốc lịch mà run hướng tới.
- startedAt là thời điểm thực tế task bắt đầu.
- Chênh lệch giữa hai mốc thể hiện queue lag/scheduler delay.
- Một run có thể bắt đầu muộn dù task vẫn active và query không lỗi.

Tài liệu Task Run History cũng nêu thời gian thực thi trễ không làm thay đổi time range mà task truy vấn: task vẫn xử lý time range như thể được chạy đúng lịch. Điều này giúp kết quả aggregate bám vào cửa sổ lịch, nhưng vẫn phải theo dõi run trễ vì kết quả có thể được công bố muộn cho dashboard.

### 5.2. Tách queue lag khỏi runtime

Giả sử task mỗi 5 phút tạo aggregate. Một run được lên lịch 10:00:00, bắt đầu 10:00:12 và hoàn tất 10:00:18:

- Queue lag: 12 giây.
- Runtime: 6 giây.
- Completion delay: 18 giây.

Nếu runtime tăng từ 6 giây lên 40 giây nhưng queue lag vẫn thấp, nguyên nhân có thể nằm trong query hoặc dữ liệu đầu vào tăng. Nếu runtime ổn định nhưng queue lag tăng, cần kiểm tra scheduler queue, số lượng task, tải CPU/RAM, giới hạn concurrency và các task chạy lâu trước đó.

### 5.3. Đặt ngưỡng cảnh báo

Không đặt một ngưỡng chung cho mọi task. Task 1 phút và task tổng hợp theo ngày có ngân sách thời gian rất khác nhau. Nên theo dõi:

- Queue lag p50/p95/p99.
- Runtime p50/p95/p99.
- Completion delay.
- Tỷ lệ failed trên tổng run đã hoàn tất.
- Số lần failed liên tiếp.
- Tuổi của lần success gần nhất.
- Số run còn scheduled/started quá lâu.

Ví dụ task chạy mỗi 5 phút có thể cảnh báo nếu không có success trong 12 phút (hai chu kỳ cộng grace period), hoặc runtime p95 vượt 60 giây trong 15 phút. Đây chỉ là giá trị minh họa; chọn theo SLO và khối lượng query thực tế.

## 6. InfluxDB 3 Core/Enterprise: theo dõi Scheduled Trigger của Processing Engine

InfluxDB 3 sử dụng Processing Engine với Python plugin và trigger. Trigger lịch có thể dùng every:DURATION hoặc cron:CRON_EXPRESSION. Đây là mô hình khác Flux Task 2.x; không gọi endpoint task run của v2 để đọc trigger v3.

### 6.1. Xác minh trigger và lịch cấu hình

Trigger có các thông tin như database, trigger_name, plugin_filename, trigger_specification, disabled và trigger_settings. Có thể xem trigger bằng system table:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table processing_engine_triggers
~~~

Hoặc dùng SQL trên database:

~~~sql
SELECT *
FROM system.processing_engine_triggers;
~~~

System table này phục vụ kiểm tra cấu hình/trạng thái trigger. Nó không tương đương bảng lịch sử từng lần chạy của Flux Task 2.x.

Một số ví dụ lịch:

~~~text
every:5m
cron:0 0 8 * * *
~~~

Cron của Processing Engine dùng định dạng sáu trường có giây: second, minute, hour, day_of_month, month, day_of_week. Kiểm tra timezone và đồng hồ server khi đối chiếu thời điểm dự kiến.

### 6.2. Xem log trong system.processing_engine_logs

Processing Engine cung cấp các hàm logging trong plugin:

- influxdb3_local.info(...)
- influxdb3_local.warn(...)
- influxdb3_local.error(...)

Các log được lưu trong system.processing_engine_logs. Những cột chính:

| Cột | Ý nghĩa |
|---|---|
| event_time | Thời điểm ghi log |
| trigger_name | Tên trigger |
| log_level | INFO, WARN hoặc ERROR |
| log_text | Nội dung thông điệp |

Truy vấn log của một trigger trong database chứa trigger:

~~~sql
SELECT event_time, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'hourly_rollup'
ORDER BY event_time DESC
LIMIT 100;
~~~

Có thể xem log của mọi trigger từ database _internal:

~~~sql
SELECT event_time, trigger_name, log_level, log_text
FROM system.processing_engine_logs
ORDER BY event_time DESC
LIMIT 100;
~~~

Log table là nhật ký sự kiện, không phải run ledger có các cột startedAt, finishedAt, duration và status riêng cho từng invocation. Vì vậy, chỉ nhìn log ERROR sẽ biết có lỗi nhưng chưa đủ để tính chính xác runtime hoặc tỷ lệ hoàn tất.

### 6.3. Ghi nhận start, success, failure và duration trong plugin

Để đo runtime cho mỗi invocation, plugin nên ghi một log khi bắt đầu, một log khi thành công và một log khi có exception. Dùng monotonic clock để đo elapsed time; không lấy hai wall-clock timestamp trừ nhau nếu đồng hồ hệ thống có thể được đồng bộ lại trong lúc chạy.

Ví dụ:

~~~python
import time
import uuid

def process_scheduled_call(influxdb3_local, call_time, args=None):
    run_id = uuid.uuid4().hex
    started_ns = time.perf_counter_ns()

    influxdb3_local.info(
        "run_start",
        f"trigger=hourly_rollup run_id={run_id}",
        f"scheduled_for={call_time}"
    )

    try:
        # Thực hiện query aggregate và ghi dữ liệu đích tại đây.
        # Chỉ log success sau khi tất cả thao tác cần thiết hoàn tất.
        elapsed_ns = time.perf_counter_ns() - started_ns
        influxdb3_local.info(
            "run_success",
            f"trigger=hourly_rollup run_id={run_id}",
            f"duration_ns={elapsed_ns}"
        )
    except Exception as exc:
        elapsed_ns = time.perf_counter_ns() - started_ns
        influxdb3_local.error(
            "run_failed",
            f"trigger=hourly_rollup run_id={run_id}",
            f"duration_ns={elapsed_ns}",
            f"error_type={type(exc).__name__}",
            f"error={exc}"
        )
        raise
~~~

Mã ví dụ minh họa cách ghi mốc bắt đầu/kết thúc và runtime. Trong plugin thực tế, đặt query, kiểm tra kết quả và write vào vị trí comment. Giữ exception được raise để Processing Engine áp dụng error_behavior đã cấu hình; nếu nuốt exception, trigger có thể bị coi là hoàn tất dù công việc chưa thành công.

Khi cần phân tích dài hạn, nên ghi thêm một run ledger có cấu trúc vào table riêng với các trường như run_id, trigger_name, scheduled_for, started_at, finished_at, duration_ns, outcome, error_type, rows_read và rows_written. Dùng run_id để nối các log start/success/failure của cùng invocation. Không chỉ parse log_text tự do nếu hệ thống cần báo cáo hoặc cảnh báo lâu dài.

### 6.4. Phân biệt duration của trigger với duration của query

InfluxDB 3 có system.queries để quan sát các query vừa chạy. Bảng này có thể chứa phase, issue_time, plan_duration, permit_duration, execute_duration, end2end_duration, success, running và các thông tin liên quan.

Ví dụ:

~~~sql
SELECT
    id,
    issue_time,
    phase,
    plan_duration,
    execute_duration,
    end2end_duration,
    success,
    running
FROM system.queries
ORDER BY issue_time DESC
LIMIT 50;
~~~

Các duration trong system.queries đo query, không đo toàn bộ thời gian chạy của scheduled trigger. Một plugin có thể chạy nhiều query, xử lý Python và ghi nhiều batch; tổng runtime trigger có thể lớn hơn nhiều so với execute_duration của một query riêng lẻ.

Dùng system.queries để tìm query chậm bên trong plugin; dùng start/end log hoặc run ledger để đo tổng thời gian invocation.

### 6.5. Hiểu error_behavior và run_async

Trigger có hai cấu hình ảnh hưởng trực tiếp đến quan sát:

| Cấu hình | Giá trị | Hành vi |
|---|---|---|
| error_behavior | log | Ghi lỗi và giữ trigger active; mặc định |
| error_behavior | retry | Thử lại với exponential backoff tối đa 5 lần; lỗi được nhận diện là permanent không được retry |
| error_behavior | disable | Tự động disable trigger khi lỗi; cần bật lại thủ công |
| run_async | false | Các invocation chạy tuần tự; invocation sau chờ invocation trước hoàn tất; mặc định |
| run_async | true | Cho phép nhiều invocation chạy đồng thời, theo giới hạn async-trigger-concurrency-limit của server; mặc định giới hạn là 8 |

Khi run_async=false, lịch tiếp theo có thể phải chờ lần trước. Khi run_async=true, cần theo dõi số invocation đồng thời, tranh chấp tài nguyên và khả năng ghi trùng. Nếu retry tự động, log phải phân biệt lần thử và run_id logic để không đếm mỗi lần retry thành một business run độc lập.

### 6.6. Điều tra lỗi trong Enterprise process node

Trong InfluxDB 3 Enterprise cluster, Processing Engine có thể chạy trên standalone process node. Log table và process-node server log phục vụ hai mục đích khác nhau:

- system.processing_engine_logs chứa log do plugin ghi và log level.
- Python traceback có thể chỉ xuất hiện trong process-node log, không xuất đầy đủ trong bảng log.
- Log row có thể xuất hiện trễ tối đa khoảng 50 giây sau invocation theo tài liệu Enterprise.
- Cần query log qua query node theo kiến trúc cluster, không mặc định node nhận request nào cũng có thể đọc mọi dữ liệu/log.

Nếu bảng log chưa có ERROR ngay sau khi run fail, kiểm tra process-node log và đợi độ trễ ghi log trước khi kết luận log bị mất.

## 7. Xây dựng dashboard giám sát task

Một dashboard vận hành nên có ít nhất bốn vùng.

### 7.1. Bảng trạng thái hiện tại

| Trường | Ý nghĩa |
|---|---|
| Task/trigger | Tên và ID |
| Enabled | active/disabled |
| Schedule | every/cron hoặc lịch CQ |
| Last scheduled | Mốc lịch gần nhất |
| Last started | Thời điểm bắt đầu thực tế |
| Last completed | Thời điểm hoàn tất gần nhất |
| Last status | success/failed/canceled/started |
| Last error | Tóm tắt lỗi gần nhất |

Đối với InfluxDB 2.x, nhiều trường có sẵn trong task/run API. Với InfluxDB 3, có thể kết hợp processing_engine_triggers, processing_engine_logs và run ledger do plugin ghi. Với InfluxDB 1.x, dùng SHOW CONTINUOUS QUERIES, cq_query và CQ logs.

### 7.2. Biểu đồ runtime và queue lag

Vẽ runtime và queue lag theo thời gian. Hai đường này giúp phân biệt:

- Query/transform chậm: runtime tăng.
- Scheduler hoặc queue bị nghẽn: queue lag tăng.
- Cả hai cùng tăng: tải hệ thống hoặc khối lượng dữ liệu tăng.
- Runtime ổn định nhưng completion delay tăng: hàng đợi/độ trễ trước khi bắt đầu có thể là vấn đề chính.

Dùng p95/p99 để bắt các run bất thường. Average có thể che giấu một số run kéo dài nhiều phút giữa hàng trăm run nhanh.

### 7.3. Biểu đồ lỗi và tỷ lệ thành công

Tính:

\[
success\_rate = \frac{successful\_runs}{completed\_runs} \times 100\%
\]

Trong đó completed_runs gồm success và failed; quyết định có đưa canceled vào mẫu số hay không tùy chính sách. Nên hiển thị canceled riêng vì run bị hủy không nhất thiết là lỗi của query.

Theo dõi thêm failure streak, số lần retry, số trigger bị tự disable và số task inactive ngoài kế hoạch.

### 7.4. Freshness và completeness của dữ liệu đầu ra

Task success chỉ xác nhận luồng thực thi đã kết thúc theo cách engine ghi nhận. Nó không bảo đảm query có dữ liệu hoặc tất cả điểm đã được ghi.

Ví dụ bảng đích hourly_environment có thể có run success nhưng không có point vì nguồn chưa nhận dữ liệu trong giờ đó. Cần kiểm tra:

- MAX(time) của measurement/table đích.
- Số bucket thời gian có aggregate.
- Số series/thiết bị được xử lý.
- Số point đọc và ghi nếu plugin có thể đếm.
- Khoảng thời gian đầu/cuối được xử lý.
- Dữ liệu có bị lặp hoặc bỏ sót do retry/manual run không.

Nếu task tạo một bucket 5 phút, cảnh báo khi dữ liệu đầu ra chậm hơn lịch cộng grace period hoặc khi số bucket liên tiếp bị thiếu.

## 8. Cảnh báo và SLO cho scheduled aggregation

Một số điều kiện cảnh báo thường dùng:

| Điều kiện | Ý nghĩa | Gợi ý hành động |
|---|---|---|
| Không có success trong N chu kỳ | Task có thể inactive, scheduler lỗi hoặc run liên tục fail | Kiểm tra enabled state và run history |
| Run ở scheduled quá lâu | Hàng đợi đang nghẽn | Kiểm tra run đang chạy, task trước đó và tải server |
| Run ở started vượt timeout | Query/plugin có thể bị treo hoặc chạy quá lâu | Đọc log, query profile và process log |
| Runtime p95 vượt ngân sách | Aggregate ngày càng tốn tài nguyên | Kiểm tra source range, cardinality, query và compaction |
| Failure streak tăng | Lỗi lặp lại chưa được xử lý | Nhóm theo error type và trigger/task |
| Trigger tự disable | error_behavior=disable đã kích hoạt | Sửa lỗi rồi enable trigger |
| Không có output mới dù run success | Logic lọc/time window hoặc nguồn không có dữ liệu | Kiểm tra source data và output coverage |
| pointsWrittenOK giảm bất thường | CQ có thể không tạo đủ aggregate | Kiểm tra nguồn, group key và measurement đích |

Không cảnh báo chỉ vì một run bắt đầu muộn vài giây. Đặt grace period theo chu kỳ, tải thực tế và SLO của dashboard. Một task chạy 1 lần/ngày có thể cần cửa sổ trễ dài hơn task chạy mỗi phút.

## 9. Quy trình điều tra khi task lỗi hoặc chạy trễ

### 9.1. Xác nhận cấu hình

- Xác định đúng server, database/bucket và task/trigger ID.
- Kiểm tra task active hay inactive; trigger enabled hay disabled.
- Kiểm tra cron/every, timezone, offset và phiên bản InfluxDB.
- Với CQ 1.x, kiểm tra CQ có xuất hiện trong SHOW CONTINUOUS QUERIES không.
- Với 3 Enterprise, kiểm tra trigger được gán đúng process node nếu có node-spec.

### 9.2. Xác định run bất thường

- Lấy run history theo time range.
- Ghi lại scheduledFor, startedAt, finishedAt và status.
- Tính queue lag và runtime.
- Xác định lỗi xảy ra trước khi bắt đầu, trong query hay khi ghi kết quả.
- So sánh với run success gần nhất và run bình thường trước đó.

### 9.3. Đọc log theo đúng phạm vi

- InfluxDB 1.x: xem CQ logs và cq_query trong _internal.
- InfluxDB 2.x: mở log của run ID cụ thể.
- InfluxDB 3 Core/Enterprise: query system.processing_engine_logs theo trigger_name; nếu dùng Enterprise, kiểm tra process-node log để lấy traceback.

Đừng chỉ đọc log task-level mới nhất nếu task có nhiều run đồng thời. Luôn nối message với runID hoặc run_id do plugin tự ghi.

### 9.4. Kiểm tra query và dữ liệu nguồn

- Chạy lại phần query bằng time range đúng với scheduledFor.
- Xác minh source measurement/table còn dữ liệu trong khoảng đó.
- Kiểm tra token/authorization có quyền đọc nguồn và ghi đích.
- Kiểm tra schema/type conflict, field type, retention và destination table.
- Nếu query nằm trong system.queries của InfluxDB 3, xem execute_duration và end2end_duration để xác định phần query chậm.

### 9.5. Retry hoặc chạy bù có kiểm soát

Chỉ retry sau khi đã sửa nguyên nhân. Với InfluxDB 2.x, ưu tiên retry run ID cũ nếu mục tiêu là thử lại cùng lần chạy. Tạo run mới chỉ khi muốn một lần chạy độc lập. Kiểm tra task active trước khi retry.

Với Processing Engine 3, xác định error_behavior có tự retry hay tự disable. Nếu trigger bị disable, sửa plugin/config rồi mới enable. Trước khi retry hoặc chạy bù, xác minh logic ghi dữ liệu idempotent để không nhân đôi aggregate.

## 10. Những nguyên nhân lỗi thường gặp

| Nhóm | Ví dụ | Cách nhận biết |
|---|---|---|
| Cấu hình | Task inactive, trigger disabled, sai cron | Không có run mới hoặc trigger bị disable |
| Scheduler/queue | Nhiều task cùng thời điểm, run trước quá lâu | scheduled kéo dài, queue lag tăng |
| Query | Flux/InfluxQL/SQL sai, field không tồn tại | Log parse/compile/query error |
| Quyền | Token hết hạn hoặc thiếu read/write permission | Unauthorized/forbidden hoặc write rejected |
| Nguồn dữ liệu | Không có point trong cửa sổ, retention đã xóa dữ liệu | Run success nhưng output rỗng |
| Schema đích | Field type conflict, table không đúng | Lỗi write hoặc pointsWrittenOK thấp |
| Tài nguyên | CPU/RAM/I/O quá tải, query quét quá rộng | Runtime tăng, queue lag tăng |
| Plugin | Import lỗi, dependency thiếu, exception Python | Processing Engine ERROR log hoặc process-node traceback |
| Đồng hồ | NTP lệch, timezone/cron không khớp | scheduledFor/startedAt lệch bất thường |
| Retry/concurrency | Nhiều invocation ghi cùng khoảng | Duplicate aggregate hoặc output bị ghi lặp |

Một lỗi quan trọng là task success nhưng output sai. Có thể script chạy xong nhưng query không khớp source window, filter loại hết dữ liệu hoặc write không tạo row như mong muốn. Do đó phải kiểm tra kết quả dữ liệu sau khi kiểm tra trạng thái run.

## 11. Bài thực hành: theo dõi task tổng hợp mỗi 5 phút

### 11.1. Kịch bản

Một task tên rollup_5m tổng hợp nhiệt độ theo site mỗi 5 phút. Task chạy trên InfluxDB 2.x. Có một run dự kiến lúc 12:00:00, thực tế bắt đầu 12:00:08 và hoàn tất 12:00:11.500. Run trước đó thất bại do lỗi ghi dữ liệu đích.

Mục tiêu:

1. Tìm task ID.
2. Lấy lịch sử run.
3. Tính queue lag và runtime.
4. Đọc log của run failed.
5. Xác minh output sau khi retry.

### 11.2. Tìm task và run history

~~~bash
influx task list
influx task run list --task-id=TASK_ID
~~~

Hoặc:

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs?limit=100" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

### 11.3. Tính thời gian

Dựa trên run record:

| Mốc | Giá trị |
|---|---|
| scheduledFor | 12:00:00.000 |
| startedAt | 12:00:08.000 |
| finishedAt | 12:00:11.500 |

Queue lag là 8 giây; runtime là 3,5 giây; completion delay là 11,5 giây. Ghi các giá trị này vào dashboard cùng status.

### 11.4. Đọc log run failed

~~~bash
curl --request GET \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs/RUN_ID/logs" \
  --header "Authorization: Token $INFLUX_TOKEN"
~~~

Giả sử log chỉ ra field type conflict ở measurement đích. Sửa schema/write logic, kiểm tra lại query và quyền ghi trước khi retry.

### 11.5. Retry và xác minh

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/tasks/TASK_ID/runs/RUN_ID/retry" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json"
~~~

Task phải active để retry. Sau khi API xếp lịch retry, đọc lại run history và logs; xác nhận status success. Cuối cùng query measurement đích theo time range của run để xác minh bucket 12:00–12:05 đã có aggregate đúng site và không tạo duplicate ngoài mong muốn.

### 11.6. Bài thực hành bổ sung trên InfluxDB 3 Core

Tạo scheduled plugin dùng every:5m. Ghi log start, success, failure với run_id và duration_ns. Sau vài lần chạy:

~~~sql
SELECT event_time, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'rollup_5m'
ORDER BY event_time DESC
LIMIT 100;
~~~

Đối chiếu system.processing_engine_triggers để xác nhận cấu hình trigger. Nếu cần biểu đồ runtime, parse duration_ns từ log hoặc ghi run ledger có schema rõ ràng; không suy ra duration chỉ từ thời gian event_time của một log đơn lẻ.

## 12. Checklist vận hành định kỳ

### Mỗi lần trực ca

- [ ] Task/trigger quan trọng đang active/enabled.
- [ ] Có success mới trong khoảng thời gian kỳ vọng.
- [ ] Không có run scheduled/started quá lâu.
- [ ] Không có failure streak hoặc ERROR log mới chưa xử lý.
- [ ] Dữ liệu aggregate đầu ra vẫn mới và phủ đủ time window.

### Mỗi tuần

- [ ] Kiểm tra runtime p95/p99 và queue lag theo task.
- [ ] So sánh duration với chu kỳ lịch để phát hiện nguy cơ overlap/backlog.
- [ ] Kiểm tra số điểm đọc/ghi và độ đầy đủ output.
- [ ] Rà soát task inactive/trigger disabled ngoài kế hoạch.
- [ ] Kiểm tra token, quyền, plugin dependencies và log retention.
- [ ] Kiểm tra retry có tạo duplicate hay không.

### Khi thay đổi lịch hoặc query

- [ ] Ghi nhận version/config mới và thời điểm triển khai.
- [ ] Chạy thử có kiểm soát và lưu run ID.
- [ ] So sánh runtime, queue lag và output với baseline.
- [ ] Xác nhận time window không bị bỏ sót hoặc chồng lấn.
- [ ] Cập nhật ngưỡng cảnh báo theo ngân sách mới.

## 13. Lỗi hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| Task active nghĩa là lần chạy cuối thành công | active chỉ là trạng thái cấu hình |
| Task xuất hiện trong danh sách nghĩa là scheduler đang chạy tốt | Cần run history và output freshness |
| scheduled nghĩa là task đang chạy | scheduled là đang chờ; started mới là đã bắt đầu |
| Runtime là finishedAt trừ scheduledFor | Runtime là finishedAt trừ startedAt; phần còn lại có queue lag |
| Task luôn bắt đầu đúng giờ | Scheduler có thể xếp hàng khi hệ thống bận |
| Chạy muộn làm task tự truy vấn cửa sổ mới | InfluxDB 2 task vẫn truy vấn time range như khi chạy đúng lịch |
| Retry và manual run giống nhau | Retry thử lại run cũ; manual run tạo run mới |
| CLI 2.x có đủ log chi tiết | CLI liệt kê run; log chi tiết cần UI hoặc API |
| SHOW CONTINUOUS QUERIES cho biết run history | Nó liệt kê CQ definition; thống kê runtime nằm trong _internal khi bật query-stats |
| InfluxDB 3 system.processing_engine_logs có duration từng run | Đây là log event; cần plugin tự ghi start/end và run_id |
| system.queries đo runtime của trigger | Nó đo query, không đo toàn bộ thời gian invocation |
| Trigger error_behavior=retry luôn retry mọi lỗi | Lỗi permanent không được retry; retry có giới hạn |
| Trigger bị disable là query đang chậm | Có thể error_behavior=disable đã kích hoạt sau lỗi |
| Run success nghĩa aggregate đầy đủ | Vẫn phải kiểm tra time coverage, points written và freshness |

## 14. Bài tập và lời giải

### Bài 1 — Phân biệt task inactive và run failed

Task có status inactive nhưng lastRunStatus là success. Có mâu thuẫn không?

**Đáp án:** Không. inactive là trạng thái cấu hình hiện tại; success là kết quả của lần chạy đã hoàn tất trước đó.

### Bài 2 — Tính queue lag và runtime

scheduledFor=08:00:00, startedAt=08:00:15, finishedAt=08:00:20.

**Đáp án:** queue lag = 15 giây; runtime = 5 giây; completion delay = 20 giây.

### Bài 3 — Run ở trạng thái scheduled quá lâu

Task 5 phút có run scheduled đã chờ 4 phút. Nên kiểm tra gì?

**Đáp án:** kiểm tra run trước có đang chạy lâu, scheduler queue, tải server, concurrency và số lượng task cùng lịch. Chưa có startedAt nên chưa thể kết luận query runtime cao.

### Bài 4 — InfluxDB 1.x không có run API

Làm sao theo dõi duration của CQ?

**Đáp án:** bật query-stats-enabled, đọc measurement _internal.cq_query; durationNS là thời gian query thực thi, còn db/cq là tag để lọc đúng CQ. Đồng thời bật log-enabled nếu cần log sự kiện.

### Bài 5 — InfluxDB 2.x run failed

Task run failed. Làm thế nào tìm lỗi?

**Đáp án:** lấy run ID từ GET /api/v2/tasks/{taskID}/runs rồi gọi GET /api/v2/tasks/{taskID}/runs/{runID}/logs. Đọc message, đối chiếu scheduledFor và time window, kiểm tra quyền đọc/ghi và schema đích.

### Bài 6 — Retry hay manual run?

Run cũ failed và cần thử lại đúng lần tổng hợp đó. Dùng endpoint nào?

**Đáp án:** POST /api/v2/tasks/{taskID}/runs/{runID}/retry. Manual run POST /api/v2/tasks/{taskID}/runs tạo một run mới và có thể chạy đồng thời với lịch.

### Bài 7 — InfluxDB 3 log có INFO nhưng không có duration

Vì sao?

**Đáp án:** system.processing_engine_logs lưu event_time, trigger_name, log_level và log_text; nó không tự tạo cặp start/end hoặc runtime. Plugin phải ghi duration bằng monotonic clock và run_id.

### Bài 8 — Trigger tự disable

Trigger có error_behavior=disable và hiện disabled sau lần chạy lỗi.

**Đáp án:** đọc ERROR log và process-node log nếu dùng Enterprise, sửa nguyên nhân, test plugin rồi enable trigger. Không chỉ bật lại khi lỗi gốc vẫn còn.

### Bài 9 — Query duration thấp nhưng trigger runtime cao

Nguyên nhân có thể là gì?

**Đáp án:** plugin có nhiều query, xử lý Python, chờ I/O hoặc write nhiều batch. system.queries đo từng query; cần start/end telemetry để đo tổng invocation.

### Bài 10 — Run success nhưng dashboard thiếu dữ liệu

Nên kiểm tra gì?

**Đáp án:** kiểm tra time range, source data, retention, filter, số row đọc/ghi, timestamp output và coverage. Success chỉ là kết quả thực thi, không bảo đảm aggregate đầy đủ.

### Câu hỏi tự kiểm tra

1. **Task status active/inactive biểu thị gì?** Task có được scheduler cho chạy hay không.
2. **Run status scheduled khác started thế nào?** scheduled đang chờ; started đã thực thi.
3. **Run status nào biểu thị lỗi?** failed.
4. **Run status nào biểu thị hoàn tất thành công?** success.
5. **Queue lag tính thế nào?** startedAt trừ scheduledFor.
6. **Runtime tính thế nào?** finishedAt trừ startedAt.
7. **Task API summary có các trường nào hữu ích?** lastRunStatus, lastRunError, latestCompleted.
8. **API nào lấy run history v2?** GET /api/v2/tasks/{taskID}/runs.
9. **API nào lấy log run cụ thể?** GET /api/v2/tasks/{taskID}/runs/{runID}/logs.
10. **CLI v2 có log chi tiết từng run không?** Tài liệu OSS 2.x nêu log chi tiết cần UI hoặc API.
11. **Vì sao task có thể chạy muộn?** Scheduler đưa run vào queue khi hệ thống bận.
12. **Chạy muộn có đổi time range task v2 không?** Không; task xử lý time range như khi chạy đúng lịch.
13. **InfluxDB 1.x lưu CQ runtime ở đâu khi bật query-stats?** Measurement _internal.cq_query.
14. **durationNS có đơn vị gì?** Nanosecond.
15. **SHOW CONTINUOUS QUERIES có phải run history không?** Không, nó liệt kê cấu hình CQ.
16. **InfluxDB 3 trigger logs có những cột nào?** event_time, trigger_name, log_level, log_text.
17. **Làm sao đo runtime trigger v3?** Plugin ghi start/end bằng monotonic clock và gắn run_id.
18. **error_behavior retry có giới hạn không?** Có, exponential backoff tối đa 5 lần; lỗi permanent không retry.
19. **run_async=false có nghĩa gì?** Các invocation của trigger chạy tuần tự.
20. **system.queries có đo toàn bộ trigger không?** Không, nó đo query riêng lẻ.
21. **Task success có bảo đảm output đầy đủ không?** Không; phải kiểm tra freshness, time coverage và số point ghi.
22. **Khi nào nên retry?** Sau khi xác định và sửa nguyên nhân, đồng thời xác nhận thao tác ghi có thể chạy lặp an toàn.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/).
- [InfluxDB OSS 1.x — Configure continuous queries](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB OSS 1.x — Release notes and CQ statistics](https://docs.influxdata.com/influxdb/v1/about_the_project/releasenotes-changelog/).
- [InfluxDB OSS 1.x — _internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/).
- [InfluxDB OSS 2.x — View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/).
- [InfluxDB OSS 2.x — Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/).
- [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Query system data and trigger logs](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Processing Engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/).
- [InfluxDB 3 Enterprise — Processing engine on a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).

**Ghi nhớ:** theo dõi task phải tách trạng thái cấu hình, trạng thái run và chất lượng dữ liệu đầu ra. InfluxDB 1.x dùng CQ stats trong _internal khi bật query-stats; InfluxDB 2.x có run history với scheduledFor/startedAt/finishedAt và log API; InfluxDB 3 Core/Enterprise dùng trigger logs và system tables, còn runtime theo từng invocation cần được plugin ghi rõ bằng run_id và monotonic clock. Cảnh báo dựa trên success age, queue lag, runtime, failure streak và output freshness sẽ phản ánh đúng sức khỏe của scheduled aggregation hơn một trạng thái đơn lẻ.
