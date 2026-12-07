# Chọn Processing Engine hoặc lịch chạy bên ngoài cho InfluxDB 3

> **Chương:** Tổng hợp định kỳ  
> **Phạm vi:** Chọn cơ chế lập lịch để chạy truy vấn tổng hợp, tạo dữ liệu dẫn xuất, báo cáo và kiểm tra định kỳ trong InfluxDB 3. Bài so sánh Processing Engine tích hợp với scheduler bên ngoài; hướng dẫn trigger theo interval/cron, plugin Python, API query/write, lựa chọn Core/Enterprise/Cloud, xử lý dữ liệu đến muộn, retry, idempotency và vận hành.
>
> **Kết quả cần đạt:** Biết khi nào nên để InfluxDB tự gọi plugin theo lịch, khi nào nên dùng cron, systemd timer, Kubernetes CronJob hoặc workflow orchestrator; triển khai được một scheduled plugin và một job ngoài; thiết kế cửa sổ thời gian ổn định; kiểm soát chạy chồng, retry và ghi lặp; theo dõi được kết quả của mỗi lần chạy.

## 1. Vì sao phải chọn cơ chế lập lịch?

Tổng hợp định kỳ thường có một chu trình:

1. Chờ đến thời điểm đã định.
2. Xác định cửa sổ dữ liệu cần xử lý.
3. Truy vấn dữ liệu thô.
4. Tính toán và chuẩn hóa kết quả.
5. Ghi dữ liệu dẫn xuất vào table đích.
6. Ghi nhận trạng thái, lỗi và thời điểm hoàn thành.

InfluxDB 3 cung cấp Processing Engine để thực hiện công việc Python ngay trong tiến trình database. Ngoài ra, có thể dùng scheduler bên ngoài để gọi API query và write của InfluxDB. Hai cách đều có thể tạo aggregate định kỳ, nhưng khác nhau về nơi chạy mã, khả năng điều phối, quản lý lỗi và phạm vi phụ thuộc.

| Tiêu chí | Processing Engine | Scheduler bên ngoài |
| --- | --- | --- |
| Nơi chạy logic | Python runtime bên trong InfluxDB 3 hoặc process node Enterprise | Container, VM, worker hoặc dịch vụ điều phối riêng |
| Lập lịch | Trigger **every:** hoặc **cron:** | Cron, systemd timer, Kubernetes CronJob, Airflow, Argo Workflows hoặc dịch vụ scheduler |
| Đọc dữ liệu | API nội bộ **influxdb3_local.query()** | HTTP API **/api/v3/query_sql** hoặc client library |
| Ghi dữ liệu | **LineBuilder** và **influxdb3_local.write()** | HTTP API **/api/v3/write_lp** hoặc client library |
| Điều phối nhiều hệ thống | Phù hợp tác vụ gắn chủ yếu với một database | Linh hoạt với nhiều database, API, kho dữ liệu và bước nghiệp vụ |
| Quản lý secret/phụ thuộc | Dùng môi trường plugin của InfluxDB | Dùng secret store, image và dependency của nền tảng chạy job |
| Theo dõi lần chạy | Log Processing Engine và dữ liệu do plugin ghi | Log, trạng thái job, retry và alert của scheduler |
| Mở rộng tài nguyên | Gắn với cấu hình InfluxDB; Enterprise có thể tách process node | Scale worker độc lập với database |
| Backfill và workflow phức tạp | Cần tự xây dựng trong plugin | Thường thuận tiện hơn với orchestrator có DAG, lịch sử và backfill |

Không có một lựa chọn đúng cho mọi workload. Hãy chọn dựa trên nơi cần thực thi logic, mức độ phụ thuộc và cách cần kiểm soát lần chạy.

---

## 2. Processing Engine trong InfluxDB 3

### 2.1. Processing Engine là gì?

Processing Engine là Python virtual machine được tích hợp vào InfluxDB 3. Plugin là một hàm Python có entry point phù hợp với loại trigger. InfluxDB gọi hàm đó khi trigger phát sinh.

Các loại trigger được tài liệu hóa:

| Loại trigger | Cấu hình | Thời điểm chạy |
| --- | --- | --- |
| Data write | **table:<TABLE_NAME>** hoặc **all_tables** | Khi dữ liệu được ghi/flush qua WAL theo trigger |
| Scheduled | **every:<DURATION>** hoặc **cron:<EXPRESSION>** | Theo interval hoặc lịch cron |
| HTTP request | **request:<REQUEST_PATH>** | Khi client gọi endpoint plugin |

Đề bài này tập trung vào scheduled trigger. Data-write trigger phù hợp xử lý dữ liệu khi nó đến; HTTP trigger phù hợp công việc cần gọi theo yêu cầu. Hai loại đó không thay thế một lịch tổng hợp cố định nếu mục tiêu là xử lý một cửa sổ thời gian đã hoàn tất.

### 2.2. Bật Processing Engine

Processing Engine được kích hoạt khi server có cấu hình plugin directory:

~~~bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

Giá trị đường dẫn chỉ là ví dụ; phải dùng thư mục tồn tại và có quyền đọc phù hợp trong môi trường triển khai.

Mặc định theo kiểu cài đặt Core được tài liệu hóa:

| Cách triển khai | Trạng thái mặc định |
| --- | --- |
| Docker image | Bật, thường dùng **/plugins** |
| DEB/RPM | Bật, thường dùng **/var/lib/influxdb3/plugins** |
| Binary/source | Tắt nếu chưa cấu hình **--plugin-dir** |

Nếu Processing Engine không được bật, các thao tác plugin/trigger có thể trả lỗi không có plugin directory. Không nhầm việc server có Python trên máy với việc Processing Engine đã được kích hoạt.

### 2.3. Plugin scheduled có entry point riêng

Scheduled plugin triển khai hàm:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    # Chạy logic tổng hợp theo lịch tại đây
    pass
~~~

Các tham số:

- **influxdb3_local**: đối tượng runtime để query, write, log và truy cập cache.
- **schedule_time**: thời điểm trigger được gọi.
- **args**: dictionary tùy chọn gồm các cặp key/value dạng chuỗi truyền từ cấu hình trigger.

Đối với scheduled plugin, không nhận batch row như **process_writes()**. Plugin tự xác định khoảng thời gian cần đọc, gọi query và ghi kết quả.

### 2.4. Query và write bên trong plugin

Đọc dữ liệu bằng SQL:

~~~python
rows = influxdb3_local.query(
    "SELECT host, AVG(cpu_usage) AS avg_cpu "
    "FROM cpu "
    "WHERE time >= TIMESTAMP '2026-12-06T08:00:00Z' "
    "AND time < TIMESTAMP '2026-12-06T08:05:00Z' "
    "GROUP BY host"
)
~~~

Hàm query trả về danh sách dictionary. Giá trị timestamp được biểu diễn bằng số nguyên nanosecond; tag được trả về dưới dạng chuỗi; SQL NULL được biểu diễn thành **None**.

Ghi kết quả bằng LineBuilder:

~~~python
line = LineBuilder("cpu_5m")
line.tag("host", "edge-01")
line.float64_field("avg_cpu", 34.2)
line.int64_field("sample_count", 300)
line.time_ns(1796544000000000000)
influxdb3_local.write(line)
~~~

LineBuilder được runtime đưa vào Python builtins; plugin không cần import lớp này. Các phương thức field phải khớp kiểu dữ liệu mong muốn. Không tạo line chỉ có tag mà thiếu field.

**influxdb3_local.write()** xếp line vào hàng đợi và flush khi plugin trả về. Các phương thức **write_sync()** ghi đồng bộ trong lúc plugin đang chạy; chỉ dùng khi có lý do cần xác nhận write trước khi tiếp tục và hiểu rõ chi phí chờ.

### 2.5. Log trong Processing Engine

Plugin có thể ghi log:

~~~python
influxdb3_local.info("Aggregation completed")
influxdb3_local.warn("No input rows for the window")
influxdb3_local.error("Aggregation failed")
~~~

Các mức INFO, WARN và ERROR được lưu trong table hệ thống **system.processing_engine_logs** và có thể truy vấn bằng SQL. Đây là nơi hữu ích để tìm lỗi plugin, nhưng log thành công không thay thế bảng trạng thái nghiệp vụ của job.

---

## 3. Chọn every hay cron?

Processing Engine hỗ trợ hai dạng lịch.

### 3.1. every: chạy theo khoảng thời gian

Cú pháp:

~~~text
every:<DURATION>
~~~

Các đơn vị được tài liệu hóa:

| Đơn vị | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **s** | **every:30s** | Mỗi 30 giây |
| **m** | **every:5m** | Mỗi 5 phút |
| **h** | **every:1h** | Mỗi giờ |
| **d** | **every:1d** | Mỗi ngày theo interval |
| **w** | **every:1w** | Mỗi tuần |
| **M** | **every:1M** | Mỗi tháng |
| **y** | **every:1y** | Mỗi năm |

Khoảng tối đa được tài liệu hóa là một năm.

Dùng **every:** khi công việc cần lặp theo nhịp đơn giản, ví dụ:
- Tổng hợp mỗi 5 phút.
- Kiểm tra độ trễ ingest mỗi phút.
- Tính lại chỉ số mỗi giờ.
- Kiểm tra deadman signal theo chu kỳ.

Nếu nghiệp vụ yêu cầu chạy vào một giờ lịch cụ thể, chẳng hạn 08:00 mỗi ngày làm việc hoặc 00:00 ngày đầu tháng, cron thường diễn đạt rõ hơn.

### 3.2. cron: chạy theo lịch lịch biểu

Processing Engine dùng extended cron format sáu trường:

~~~text
second minute hour day_of_month month day_of_week
~~~

Ví dụ:

~~~text
cron:0 0 8 * * 1-5
~~~

Chạy lúc 08:00 vào các ngày thứ Hai đến thứ Sáu.

Một số ví dụ khác:

~~~text
cron:0 0 * * * *       # Đầu mỗi giờ
cron:0 */15 * * * *    # Mỗi 15 phút, tại giây 0
cron:0 30 14 * * 5     # Thứ Sáu lúc 14:30
cron:0 0 0 1 * *       # Ngày đầu mỗi tháng lúc nửa đêm
cron:0 0 6 * * 1-5     # 06:00 các ngày trong tuần
~~~

Trường đầu tiên là giây. Không chép máy móc cron năm trường từ Linux crontab vào Processing Engine: thêm trường giây làm thay đổi vị trí các trường còn lại.

### 3.3. every và cron trả lời hai câu hỏi khác nhau

- **every:5m** mô tả nhịp chạy lặp.
- Biểu thức cron ở ví dụ trên mô tả thời điểm theo lịch.

Với báo cáo ngày, không nên chỉ lấy **now() - INTERVAL '24 hours'** nếu yêu cầu là ngày lịch. Cần xác định ranh giới lịch và timezone nghiệp vụ, sau đó truy vấn bằng khoảng **[start, stop)**.

### 3.4. Timezone phải được xử lý tường minh

Python API truyền **schedule_time** dưới dạng naive datetime. Runtime tạo giá trị này bằng **datetime.fromtimestamp()**, nên nó biểu diễn local timezone của server và bị cắt đến độ chính xác giây.

Hệ quả:
- Không mặc định **schedule_time** luôn là UTC.
- Nếu plugin tự diễn giải thời điểm này như UTC trong khi server dùng timezone khác, cửa sổ có thể lệch giờ.
- Cấu hình timezone của server phải nhất quán giữa các node có tham gia chạy plugin.
- Với báo cáo theo lịch địa phương, hãy xác định timezone nghiệp vụ và chuyển biên cửa sổ thành UTC trước khi query cột **time**.
- Với lịch cần hành vi DST, kiểm thử ngày chuyển giờ mùa hè; một ngày lịch địa phương có thể dài 23 hoặc 25 giờ.

Trong ví dụ bên dưới, giả định server chạy UTC để có thể gắn UTC cho **schedule_time**. Nếu server chạy timezone khác, cần chuyển đổi bằng timezone database phù hợp thay vì gắn nhãn UTC trực tiếp.

---

## 4. Tạo và kiểm thử scheduled trigger

### 4.1. Tạo trigger bằng CLI

Giả sử plugin đã có trong plugin directory của server và file là **cpu_rollup.py**:

~~~bash
influxdb3 create trigger \
  --database factory \
  --token "$INFLUX_TOKEN" \
  --path "cpu_rollup.py" \
  --trigger-spec "every:5m" \
  cpu_rollup_5m
~~~

Tạo lịch cron lúc 08:00 ngày làm việc:

~~~bash
influxdb3 create trigger \
  --database factory \
  --token "$INFLUX_TOKEN" \
  --path "daily_report.py" \
  --trigger-spec "cron:0 0 8 * * 1-5" \
  daily_report_weekdays
~~~

**--path** là cách khai báo hiện hành cho đường dẫn plugin. Các tài liệu CLI cũ có thể dùng **--plugin-filename**; hãy đối chiếu **influxdb3 create trigger --help** của đúng binary.

### 4.2. Tạo trigger bằng HTTP API

Endpoint tạo trigger:

~~~http
POST /api/v3/configure/processing_engine_trigger
Authorization: Bearer <AUTH_TOKEN>
Content-Type: application/json

{
  "db": "factory",
  "trigger_name": "cpu_rollup_5m",
  "plugin_filename": "cpu_rollup.py",
  "trigger_specification": "every:5m",
  "trigger_settings": {
    "run_async": false,
    "error_behavior": "retry"
  },
  "disabled": false
}
~~~

Các trường quan trọng:

- **db**: database gắn trigger.
- **trigger_name**: tên duy nhất trong phạm vi quản lý trigger.
- **plugin_filename**: đường dẫn plugin theo plugin directory.
- **trigger_specification**: biểu thức **every:** hoặc **cron:**.
- **trigger_settings**: chính sách thực thi và lỗi.
- **disabled**: tạo trigger ở trạng thái chưa chạy nếu cần kiểm thử trước.

API có thể nhận thêm **trigger_arguments**, là dictionary string-to-string được truyền vào **args** của plugin. Ví dụ:

~~~json
{
  "trigger_arguments": {
    "window_minutes": "5",
    "lateness_minutes": "2",
    "source_table": "cpu"
  }
}
~~~

Không truyền secret nhạy cảm vào trigger arguments nếu chúng có thể xuất hiện trong cấu hình/log hoặc được truy cập rộng hơn mức cần thiết. Dùng cơ chế secret và quyền của môi trường triển khai.

### 4.3. Kiểm thử plugin trước khi bật lịch

Dùng lệnh test schedule plugin:

~~~bash
influxdb3 test schedule_plugin \
  --host http://localhost:8181 \
  --database factory \
  --token "$INFLUX_TOKEN" \
  /var/lib/influxdb3/plugins/cpu_rollup.py
~~~

Test chạy plugin với môi trường kiểm thử. Xác minh:
- Query có trả đúng số dòng.
- Timestamp đầu ra đúng cửa sổ.
- LineBuilder tạo field đúng kiểu.
- Không có exception.
- Log có thông tin đủ để truy vết.

Test thành công không thay thế việc quan sát trigger thực tế sau khi bật.

### 4.4. Quản lý trigger

Có thể bật hoặc tắt trigger qua CLI/API tương ứng. API Core có endpoint:
- **POST /api/v3/configure/processing_engine_trigger/disable**
- **POST /api/v3/configure/processing_engine_trigger/enable**
- **DELETE /api/v3/configure/processing_engine_trigger**

Khi cập nhật plugin, cần kiểm tra cách cập nhật file và reload trigger theo cơ chế sản phẩm. Không sửa file plugin đang chạy mà không kiểm thử phiên bản mới và có kế hoạch quay lui.

---

## 5. Chính sách chạy đồng thời và lỗi

### 5.1. Mặc định chạy tuần tự

Theo tài liệu API, trigger mặc định có **run_async: false**. Các invocation của cùng trigger chạy tuần tự: invocation kế tiếp đợi invocation trước hoàn thành.

Đây là lựa chọn hợp lý cho tổng hợp định kỳ khi:
- Một cửa sổ cần hoàn thành trước cửa sổ kế tiếp.
- Không muốn hai lần chạy cập nhật cùng trạng thái cùng lúc.
- Thời gian thực thi ngắn hơn chu kỳ chạy.

Nếu job chạy lâu hơn interval, các lần tiếp theo có thể phải chờ. Theo dõi thời gian chạy và backlog; đừng giảm chu kỳ chỉ vì muốn dashboard cập nhật thường xuyên hơn.

### 5.2. Chạy bất đồng bộ

Nếu **run_async: true**, nhiều invocation có thể chạy đồng thời, tối đa theo cấu hình server **--async-trigger-concurrency-limit** (mặc định tài liệu hóa là 8).

Chỉ bật async khi:
- Các cửa sổ độc lập.
- Output không ghi đè cùng point identity.
- Trạng thái/checkpoint được bảo vệ.
- Database đủ tài nguyên cho các query đồng thời.

Nếu hai invocation cùng ghi một measurement, tag set và timestamp nhưng tính ra giá trị khác nhau, không thể dựa vào thứ tự hoàn thành để quyết định giá trị cuối. Xung đột point cần được thiết kế rõ ràng.

### 5.3. error_behavior

Processing Engine hỗ trợ ba hành vi:

| Giá trị | Hành vi |
| --- | --- |
| **log** | Ghi lỗi và giữ trigger hoạt động; là mặc định |
| **retry** | Thử lại với exponential backoff tối đa 5 lần; lỗi được xác định là permanent không được retry |
| **disable** | Tắt trigger khi invocation thất bại; cần bật lại thủ công |

Retry giúp vượt qua lỗi tạm thời như một số sự cố mạng hoặc dịch vụ phụ thuộc. Retry không bảo đảm exactly-once. Một job có thể đã ghi một phần dữ liệu rồi thất bại ở bước sau; lần chạy lại phải được thiết kế để không tạo kết quả sai.

### 5.4. Retry và idempotency

Một job idempotent có thể chạy lại cùng cửa sổ mà kết quả logic không bị nhân đôi.

Các nguyên tắc:
1. Tính cửa sổ từ scheduled time hoặc watermark đã lưu, không lấy **now()** mới ở mỗi lần retry.
2. Dùng cùng start/stop cho cùng một lần xử lý.
3. Ghi kết quả với timestamp ổn định, thường là đầu cửa sổ.
4. Không cộng dồn output của cùng một cửa sổ nếu lần trước có thể đã ghi.
5. Lưu trạng thái hoàn tất sau khi xác minh write.
6. Nếu cần sửa kết quả lịch sử, có quy tắc version/correction riêng.

Trong InfluxDB 3 Core, duplicate point có cùng table, tag set và timestamp được hợp nhất; xung đột cùng field không bảo đảm lần ghi sau thắng. Vì vậy, không xem việc ghi lại một point cùng identity với giá trị aggregate mới là một cơ chế upsert đáng tin cậy. Với dữ liệu cần hiệu chỉnh, cân nhắc ghi vào table correction/version riêng hoặc dùng quy trình tái tạo dữ liệu có kiểm soát.

---

## 6. Ví dụ hoàn chỉnh: tổng hợp CPU mỗi 5 phút bằng Processing Engine

Giả sử database **factory** có table **cpu** với:
- Tag **host**.
- Field số **cpu_usage**.
- Timestamp **time**.

Mục tiêu là tạo table **cpu_5m** gồm:
- Tag **host**.
- Field **avg_cpu**.
- Field **sample_count**.
- Timestamp bằng đầu cửa sổ 5 phút.

### 6.1. Chọn cửa sổ và độ trễ cho phép

Giả sử trigger chạy mỗi 5 phút và telemetry có thể đến muộn tối đa 2 phút.

Ở mỗi scheduled invocation:
- Lấy scheduled time.
- Trừ 2 phút làm grace period.
- Làm tròn xuống ranh giới 5 phút.
- Đặt **window_stop** tại ranh giới đó.
- Đặt **window_start** lùi 5 phút.
- Query khoảng **[window_start, window_stop)**.

Ví dụ invocation lúc 10:05 UTC:
- Grace period kết thúc tại 10:03.
- Ranh giới 5 phút gần nhất không vượt quá 10:03 là 10:00.
- Cửa sổ được xử lý là [09:55, 10:00).

Invocation tiếp theo lúc 10:10 UTC sẽ xử lý [10:00, 10:05). Nhờ đó, mỗi lần chạy xử lý một cửa sổ đã kết thúc và có thêm thời gian chờ dữ liệu đến muộn.

### 6.2. Plugin Python

Ví dụ sau giả định tiến trình InfluxDB dùng timezone UTC. Nếu server không chạy UTC, phải chuyển đổi **schedule_time** bằng timezone thực của server trước khi tính cửa sổ.

~~~python
from datetime import timedelta, timezone


def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    args = args or {}

    window_minutes = int(args.get("window_minutes", "5"))
    lateness_minutes = int(args.get("lateness_minutes", "2"))
    source_table = args.get("source_table", "cpu")

    if window_minutes <= 0:
        raise ValueError("window_minutes must be positive")

    if 60 % window_minutes != 0:
        raise ValueError("window_minutes must divide 60")

    if lateness_minutes < 0:
        raise ValueError("lateness_minutes cannot be negative")

    # This example assumes the server's local timezone is UTC.
    scheduled_utc = schedule_time.replace(tzinfo=timezone.utc)

    eligible_time = scheduled_utc - timedelta(
        minutes=lateness_minutes
    )

    # Align stop to a completed window boundary.
    stop_minute = (
        eligible_time.minute // window_minutes
    ) * window_minutes

    window_stop = eligible_time.replace(
        minute=stop_minute,
        second=0,
        microsecond=0,
    )

    window_start = window_stop - timedelta(
        minutes=window_minutes
    )

    start_text = window_start.strftime("%Y-%m-%dT%H:%M:%SZ")
    stop_text = window_stop.strftime("%Y-%m-%dT%H:%M:%SZ")

    query = (
        "SELECT host, "
        "AVG(cpu_usage) AS avg_cpu, "
        "COUNT(*) AS sample_count "
        f"FROM {source_table} "
        f"WHERE time >= TIMESTAMP '{start_text}' "
        f"AND time < TIMESTAMP '{stop_text}' "
        "GROUP BY host"
    )

    rows = influxdb3_local.query(query)

    if not rows:
        influxdb3_local.warn(
            "No CPU rows for window",
            start_text,
            stop_text,
        )
        return

    output_time_ns = int(
        window_start.timestamp() * 1_000_000_000
    )

    written = 0

    for row in rows:
        if row["avg_cpu"] is None:
            continue

        line = LineBuilder("cpu_5m")
        line.tag("host", str(row["host"]))
        line.float64_field("avg_cpu", float(row["avg_cpu"]))
        line.int64_field("sample_count", int(row["sample_count"]))
        line.time_ns(output_time_ns)

        influxdb3_local.write(line)
        written += 1

    influxdb3_local.info(
        "CPU rollup completed",
        start_text,
        stop_text,
        "rows:",
        written,
    )
~~~

Ví dụ này tập trung vào cách tạo cửa sổ và ghi aggregate. Trong production:
- Dùng allowlist table thay vì cho phép tên table tùy ý từ arguments.
- Đồng bộ interval của trigger với độ dài cửa sổ nếu mục tiêu là các cửa sổ tumbling không chồng lấn; thay đổi một tham số mà không đổi tham số còn lại có thể tạo cửa sổ trượt hoặc bỏ sót khoảng thời gian.
- Kiểm tra schema và kiểu field.
- Giới hạn số host/row mà plugin xử lý mỗi invocation.
- Ghi log window start/stop, số row đọc và số row ghi.
- Có quy trình sửa lại cửa sổ khi phát hiện dữ liệu đến muộn vượt grace period.
- Nếu dùng output point identity cố định, không giả định retry với aggregate khác sẽ ghi đè an toàn trong Core.

### 6.3. Tạo trigger

~~~bash
influxdb3 create trigger \
  --database factory \
  --token "$INFLUX_TOKEN" \
  --path "cpu_rollup.py" \
  --trigger-arguments "window_minutes=5,lateness_minutes=2,source_table=cpu" \
  --trigger-spec "every:5m" \
  --error-behavior retry \
  cpu_rollup_5m
~~~

Cấu hình này chọn retry khi lỗi. Trước khi dùng, phải xác nhận plugin có thể chạy lại an toàn cho cùng cửa sổ. Nếu chưa có cơ chế idempotency, hãy bắt đầu với **log** và xử lý lỗi bằng quy trình có kiểm soát.

### 6.4. Kiểm tra output

Sau khi trigger chạy, query table đích:

~~~sql
SELECT
    time,
    host,
    avg_cpu,
    sample_count
FROM cpu_5m
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time, host;
~~~

Kiểm tra:
- Có đúng một kết quả cho mỗi host/cửa sổ.
- Timestamp là đầu cửa sổ.
- **sample_count** hợp lý với cadence đầu vào.
- Cửa sổ mới nhất không thiếu do grace period.
- Không có dữ liệu đầu ra bị ghi lặp khi retry.

---

## 7. Khi nào nên dùng scheduler bên ngoài?

Scheduler ngoài gọi InfluxDB qua API hoặc client library. Nó quản lý lịch, chạy script và ghi kết quả vào database.

### 7.1. Các trường hợp nên chọn scheduler ngoài

Chọn scheduler ngoài khi công việc:
- Phụ thuộc nhiều nguồn dữ liệu ngoài InfluxDB.
- Cần chạy nhiều bước có thứ tự và điều kiện.
- Cần DAG, backfill, retry theo task, SLA và lịch sử từng lần chạy.
- Cần gọi API, gửi thông báo, ghi object storage hoặc cập nhật hệ thống nghiệp vụ.
- Có runtime/dependency Python/Java/Go riêng.
- Cần scale worker độc lập với InfluxDB.
- Cần quản lý secret tập trung theo nền tảng orchestration.

Ví dụ:
- Airflow chạy truy vấn InfluxDB, đối chiếu ERP, tính báo cáo và gửi file.
- Kubernetes CronJob chạy container tổng hợp mỗi 15 phút.
- systemd timer chạy script đơn giản trên một VM.
- Workflow orchestrator chạy nhiều database và API theo dependency.

### 7.2. Các trường hợp không cần scheduler ngoài

Processing Engine thường gọn hơn khi:
- Công việc chỉ đọc/ghi một database InfluxDB.
- Logic là Python nhỏ và phụ thuộc ít.
- Trigger chạy theo interval/cron đơn giản.
- Không cần DAG nhiều hệ thống.
- Muốn giảm số thành phần triển khai và vận hành.

Không tạo thêm scheduler chỉ để gọi một plugin đã có lịch nội bộ. Tránh hai lịch cùng chạy một aggregate vì có thể tạo double processing.

### 7.3. Bảng chọn nhanh

| Nhu cầu | Lựa chọn gợi ý |
| --- | --- |
| Aggregate mỗi 5 phút từ một table | Processing Engine |
| Tạo báo cáo mỗi sáng từ dữ liệu InfluxDB | Processing Engine nếu logic nhỏ; scheduler ngoài nếu cần gửi/đối soát thêm |
| Chạy ETL qua InfluxDB, PostgreSQL và REST API | Scheduler ngoài |
| Backfill 90 ngày theo từng partition | Scheduler ngoài hoặc batch workflow có checkpoint |
| Plugin Python nhỏ để deadman monitoring | Processing Engine |
| DAG có dependency, SLA, retry và approval | Airflow/Argo hoặc orchestrator tương đương |
| Cloud chỉ có plugin lịch đã cài sẵn | Scheduled trigger Cloud |
| Cloud cần plugin riêng không được cài lên dịch vụ | Scheduler ngoài gọi query/write API |

---

## 8. Dùng API InfluxDB 3 với scheduler bên ngoài

### 8.1. Query bằng SQL API

InfluxDB 3 Core và Enterprise cung cấp endpoint SQL:

~~~http
POST /api/v3/query_sql
Authorization: Bearer <DATABASE_TOKEN>
Content-Type: application/json

{
  "db": "factory",
  "format": "json",
  "q": "SELECT host, AVG(cpu_usage) AS avg_cpu FROM cpu WHERE time >= TIMESTAMP '2026-12-06T08:00:00Z' AND time < TIMESTAMP '2026-12-06T08:05:00Z' GROUP BY host"
}
~~~

Scheduler có thể gọi API bằng HTTP client hoặc curl:

~~~bash
curl --request POST \
  "https://INFLUX_HOST/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "factory",
    "format": "json",
    "q": "SELECT host, AVG(cpu_usage) AS avg_cpu FROM cpu WHERE time >= TIMESTAMP '\''2026-12-06T08:00:00Z'\'' AND time < TIMESTAMP '\''2026-12-06T08:05:00Z'\'' GROUP BY host"
  }'
~~~

Trong ứng dụng thật, nên dùng parameterized query hoặc tạo timestamp từ đối tượng datetime đã kiểm soát. Không ghép dữ liệu người dùng trực tiếp vào SQL.

### 8.2. Ghi kết quả bằng line protocol API

Endpoint ghi native v3 là **/api/v3/write_lp**. Ví dụ ghi một aggregate point:

~~~bash
curl --request POST \
  "https://INFLUX_HOST/api/v3/write_lp?db=factory&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'cpu_5m,host=edge-01 avg_cpu=34.2,sample_count=300i 1796040960000000000'
~~~

Các điểm cần chú ý:
- Timestamp trong ví dụ là nanosecond epoch.
- **precision=nanosecond** làm rõ đơn vị.
- **accept_partial=false** yêu cầu từ chối toàn bộ batch nếu có dòng không hợp lệ.
- HTTP 204 là phản hồi thành công.
- Nếu dùng mặc định **accept_partial=true**, server có thể ghi các dòng hợp lệ rồi trả lỗi 400 cho phần bị từ chối; scheduler phải xử lý trường hợp ghi một phần.

Không coi một batch trả lỗi là chắc chắn không có dòng nào được ghi nếu đang dùng chế độ partial write mặc định.

### 8.3. Chu trình của một job ngoài

Một job ngoài nên thực hiện:

1. Nhận scheduled execution time từ scheduler.
2. Tính start/stop cố định cho lần chạy.
3. Query InfluxDB bằng **/api/v3/query_sql**.
4. Kiểm tra response và số dòng.
5. Chuyển kết quả sang line protocol.
6. Ghi bằng **/api/v3/write_lp**.
7. Xác nhận response và ghi run status/checkpoint ở nơi bền vững.
8. Phát metric/log cho scheduler hoặc hệ thống giám sát.

Không dùng thời điểm hiện tại mới cho mỗi bước. Nếu retry, giữ nguyên window bounds của lần chạy ban đầu.

### 8.4. Ví dụ scheduler ngoài dạng Kubernetes CronJob

Ví dụ cấu hình lịch mỗi 5 phút:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: influxdb-cpu-rollup
spec:
  schedule: "*/5 * * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 120
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 3
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: rollup
              image: registry.example.com/telemetry/rollup:1.0.0
              env:
                - name: INFLUX_HOST
                  value: "https://INFLUX_HOST"
                - name: INFLUX_TOKEN
                  valueFrom:
                    secretKeyRef:
                      name: influxdb-job-token
                      key: token
                - name: INFLUX_DATABASE
                  value: "factory"
~~~

Các trường quan trọng:
- **timeZone**: xác định timezone cho lịch Kubernetes CronJob; cần phiên bản Kubernetes hỗ trợ trường này.
- **concurrencyPolicy: Forbid**: không tạo job mới nếu job trước cùng CronJob vẫn chạy.
- **startingDeadlineSeconds**: giới hạn thời gian chấp nhận chạy bù một lịch bị lỡ.
- **backoffLimit**: giới hạn retry của Job.

Đây là ví dụ điều phối bên ngoài, không phải cấu hình InfluxDB. Script trong container vẫn phải tự quản lý window bounds, late data và idempotency.

---

## 9. Xử lý dữ liệu đến muộn và backfill

### 9.1. Không tổng hợp ngay tại ranh giới nếu nguồn có độ trễ

Giả sử cảm biến thường gửi dữ liệu mỗi phút nhưng gateway có thể mất mạng và gửi bù sau 10 phút. Nếu job chạy đúng lúc cửa sổ kết thúc, một phần dữ liệu chưa đến.

Có thể đặt grace period:
- Cửa sổ dữ liệu: [10:00, 10:05).
- Thời điểm bắt đầu xử lý: 10:10.
- Job query lại cửa sổ đã đóng để có thời gian nhận telemetry muộn.

Grace period phải dựa trên phân bố ingest lag thực tế, không chọn một con số tùy ý.

### 9.2. Dùng watermark hoặc checkpoint

Watermark là mốc cho biết dữ liệu đến trước thời điểm nào được xem là đủ hoàn chỉnh theo chính sách hệ thống.

Một checkpoint nên ghi tối thiểu:
- Tên job và phiên bản logic.
- Window start và stop.
- Scheduled time.
- Thời điểm bắt đầu/kết thúc.
- Trạng thái success/failed.
- Số row đọc và số point ghi.
- Run ID và thông tin lỗi.

Trong Processing Engine, **influxdb3_local.cache** giữ state giữa các lần chạy nhưng cache bị xóa khi server restart. Không dùng cache làm checkpoint bền vững nếu cần phục hồi sau restart. Hãy ghi checkpoint vào table riêng hoặc dùng metadata store của scheduler ngoài.

### 9.3. Backfill không nên chạy chung với lịch thường

Backfill thường:
- Chạy nhiều cửa sổ lịch sử.
- Có thời gian thực thi dài.
- Có thể cạnh tranh CPU/RAM và query slots với workload realtime.
- Cần checkpoint để tiếp tục từ cửa sổ cuối cùng thành công.

Nên tách backfill thành job riêng, giới hạn concurrency và ghi rõ output version. Không bật thêm trigger thứ hai ghi cùng output identity nếu chưa có chiến lược phối hợp.

### 9.4. Xử lý aggregate đã được hiệu chỉnh

Nếu dữ liệu đến muộn sau khi cửa sổ đã được đánh dấu hoàn tất, cần chính sách:
- Bỏ qua dữ liệu đến quá hạn.
- Mở lại cửa sổ và tính lại.
- Ghi correction/version mới.
- Chuyển kết quả vào table điều chỉnh để downstream hợp nhất.

Với InfluxDB 3 Core, duplicate point có cùng table, tag set và timestamp không bảo đảm giá trị field mới ghi sẽ thắng. Do đó, nếu tính lại aggregate có kết quả khác, không dựa vào ghi trùng point để cập nhật giá trị. Thiết kế version/correction rõ ràng hoặc tạo quy trình tái tạo dữ liệu có kiểm soát.

---

## 10. Lưu ý riêng theo sản phẩm InfluxDB 3

### 10.1. Core

Core có Processing Engine tích hợp. Plugin directory phải được cấu hình; với Docker và DEB/RPM, Processing Engine thường đã bật theo cấu hình mặc định của gói.

Core phù hợp scheduled plugin nhỏ, chạy trong cùng server và đọc/ghi dữ liệu qua API nội bộ. Khi plugin cần dependency, phải cài trong plugin environment được quản lý; không giả định môi trường Python của host tự động là môi trường plugin.

### 10.2. Enterprise

Enterprise có Processing Engine tương tự Core. Với cluster, InfluxData khuyến nghị process node riêng để plugin không tranh CPU/RAM với ingest và query nodes.

Standalone process node được tài liệu yêu cầu Enterprise 3.12.0 trở lên. Process node chạy trigger và gọi query/write qua internode protocol:
- Query được thực hiện trên query node.
- Write và log được chuyển tới ingest node.
- Các node chia sẻ object store, cluster ID và license.

Nếu triển khai Enterprise cluster, kiểm tra đúng phiên bản trước khi chuyển plugin sang process node riêng.

### 10.3. Cloud

InfluxDB 3 Cloud là dịch vụ quản lý, không tự chạy server bằng lệnh **serve**. Tài liệu CLI Cloud giới hạn trigger:
- Cho phép **every:** và **cron:**.
- Không cho phép **table:**, **all_tables** hoặc **request:** trigger.
- Không cho phép upload plugin hoặc fetch plugin bằng prefix **gh:**.
- Chỉ dùng plugin đã được cài sẵn trên dịch vụ.
- Package installation bị vô hiệu hóa.

Vì vậy, Cloud phù hợp scheduled plugin có sẵn. Nếu cần plugin riêng không thể đưa lên môi trường Cloud, dùng scheduler ngoài gọi query/write API.

### 10.4. Không nhầm với Tasks của InfluxDB 2

InfluxDB 2 Tasks dùng Flux script và task options như **every**, **cron**, **offset**. Đây là cơ chế của InfluxDB 2/InfluxDB Cloud TSM.

Với InfluxDB 3, hãy dùng:
- Processing Engine scheduled Python trigger; hoặc
- Scheduler ngoài gọi SQL/InfluxQL API và write API.

Không lấy ví dụ Flux **option task** của InfluxDB 2 rồi giả định có thể chạy nguyên trạng trong InfluxDB 3 Core.

---

## 11. Giám sát và xử lý lỗi

### 11.1. Những chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Scheduled invocation count | Số lần job được gọi |
| Success/failure count | Tỷ lệ hoàn tất |
| Duration | Thời gian chạy so với interval |
| Window lag | Khoảng cách giữa dữ liệu mới nhất được xử lý và thời điểm hiện tại |
| Input rows | Số row đầu vào cho mỗi cửa sổ |
| Output points | Số point aggregate được ghi |
| Retry count | Số lần invocation/job được chạy lại |
| Last successful window | Cửa sổ cuối cùng hoàn tất |
| Duplicate/correction count | Số lần phát hiện output cần hiệu chỉnh |

### 11.2. Log Processing Engine

Truy vấn log:

~~~sql
SELECT
    event_time,
    trigger_name,
    log_level,
    log_text
FROM system.processing_engine_logs
WHERE event_time >= now() - INTERVAL '1 day'
ORDER BY event_time DESC;
~~~

Log được lưu trong database gắn trigger và trong database _internal để xem log của nhiều trigger. Các cột chuẩn được tài liệu hóa gồm event_time, trigger_name, log_level và log_text. Có thể lọc theo trigger, khoảng thời gian và mức log để tìm lỗi plugin.

### 11.3. Lỗi phổ biến

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Trigger không chạy | Processing Engine chưa bật hoặc trigger đang disabled | Kiểm tra plugin directory, trạng thái trigger và log |
| Plugin không load | Sai path, file không có entry point hoặc dependency thiếu | Test plugin, kiểm tra plugin-dir và package environment |
| Query trả rỗng | Sai time window, timezone hoặc source table | Log start/stop và kiểm tra dữ liệu thô |
| Aggregate bị lệch kỳ | Dùng thời điểm chạy thay vì scheduled time | Tính cửa sổ từ schedule time/watermark |
| Hai lần chạy ghi cùng dữ liệu | Job chạy chồng hoặc retry | Dùng serial execution, stable window và idempotency |
| Dữ liệu đến muộn bị thiếu | Grace period quá ngắn | Đo ingest lag, tăng grace hoặc có backfill |
| Trigger bị disable sau lỗi | Chọn error_behavior=disable | Sửa nguyên nhân, test rồi enable |
| Job xếp hàng hoặc chậm dần | Thời gian chạy lớn hơn chu kỳ, concurrency/resource không đủ | Tối ưu query, tăng chu kỳ hoặc chuyển scheduler ngoài |
| Cloud không nhận plugin riêng | Cloud chỉ cho phép plugin cài sẵn và schedule trigger | Dùng plugin có sẵn hoặc scheduler ngoài |
| Query API thành công nhưng write lỗi | Token thiếu quyền write, payload sai hoặc schema không khớp | Kiểm tra token, line protocol và response body |

### 11.4. Quy trình xử lý một lần chạy thất bại

1. Ghi nhận trigger/job name và scheduled time.
2. Xác định chính xác start/stop đã dùng.
3. Kiểm tra query input có trả dữ liệu hay không.
4. Kiểm tra log/response của bước ghi.
5. Xác định có ghi một phần hay chưa.
6. Giữ nguyên window bounds khi retry.
7. Chỉ chạy lại sau khi hiểu output đã được ghi tới đâu.
8. Đánh dấu checkpoint hoàn tất sau khi xác minh output.

Không đánh dấu một cửa sổ thành công chỉ vì scheduler đã khởi chạy process. Thành công phải dựa trên query, write và kiểm tra kết quả.

---

## 12. Bài thực hành: Chọn lịch và tổng hợp dữ liệu theo giờ

Giả sử database **factory** có:
- Table **cpu**, tag **host**, field **cpu_usage**.
- Table đích **cpu_hourly**, tag **host**, field **avg_cpu**, **sample_count**.
- Dữ liệu cảm biến đến muộn tối đa 10 phút.

### Bước 1 — Chọn cơ chế

Nếu chỉ query và ghi aggregate trong cùng database, chọn Processing Engine. Nếu cần đồng thời tạo báo cáo PDF và gửi sang hệ thống ERP, chọn scheduler ngoài để điều phối nhiều bước.

Giải thích vì sao không cần hai scheduler cùng chạy một job.

### Bước 2 — Chọn cửa sổ

Chọn cửa sổ một giờ, chờ 10 phút sau khi giờ kết thúc. Dùng khoảng nửa mở:

- Start: đầu giờ.
- Stop: đầu giờ kế tiếp.
- Query chỉ lấy time >= start và time < stop.

Không dùng **BETWEEN** nếu các cửa sổ liền nhau cần ghép mà không trùng endpoint.

### Bước 3 — Viết SQL

~~~sql
SELECT
    host,
    AVG(cpu_usage) AS avg_cpu,
    COUNT(*) AS sample_count
FROM cpu
WHERE
    time >= TIMESTAMP '2026-12-06T08:00:00Z'
    AND time < TIMESTAMP '2026-12-06T09:00:00Z'
GROUP BY host;
~~~

Đối chiếu số mẫu và giá trị trung bình với dữ liệu thô.

### Bước 4 — Tạo lịch

Nếu dùng Processing Engine, có thể dùng **every:1h** hoặc cron theo đầu giờ. Nếu dùng scheduler ngoài, cấu hình timezone UTC và ngăn job chạy chồng.

Thiết kế grace period để job chạy sau khi cửa sổ đã đóng 10 phút.

### Bước 5 — Ghi output và kiểm tra

Ghi output vào **cpu_hourly** với timestamp đầu cửa sổ. Query lại để xác nhận mỗi host có kết quả đúng một lần cho giờ đó.

Nếu job chạy lại:
- Cùng window bounds phải được giữ nguyên.
- Kiểm tra output point đã tồn tại chưa.
- Không dựa vào duplicate write để cập nhật aggregate đã thay đổi.
- Ghi correction/version theo chính sách đã chọn.

### Bước 6 — Mô phỏng lỗi và late data

- Chạy job với một cửa sổ chưa có dữ liệu.
- Chạy job với dữ liệu đến muộn.
- Mô phỏng write thất bại sau query.
- Retry cùng cửa sổ và kiểm tra không nhân đôi output.
- Kiểm tra checkpoint sau khi restart worker/server.

### Tiêu chí hoàn thành

- [ ] Phân biệt Processing Engine với scheduler ngoài.
- [ ] Chọn được every hoặc cron phù hợp.
- [ ] Viết được trigger specification cron sáu trường.
- [ ] Tạo được scheduled plugin có process_scheduled_call.
- [ ] Biết query/write qua API nội bộ hoặc HTTP API.
- [ ] Xử lý timezone và schedule_time đúng.
- [ ] Thiết kế cửa sổ nửa mở và grace period.
- [ ] Có retry nhưng không giả định exactly-once.
- [ ] Có checkpoint bền vững và chiến lược backfill.
- [ ] Nêu đúng giới hạn scheduled trigger của Cloud và kiến trúc Enterprise cluster.

---

## 13. Checklist production

### Chọn kiến trúc

- [ ] Công việc chỉ phụ thuộc InfluxDB hay cần điều phối nhiều hệ thống?
- [ ] Processing Engine đã được bật và có plugin directory?
- [ ] Nếu dùng Enterprise cluster, đã xem xét process node và yêu cầu phiên bản?
- [ ] Nếu dùng Cloud, plugin có sẵn và trigger có thuộc loại được hỗ trợ?
- [ ] Không có hai scheduler cùng kích hoạt một công việc ngoài chủ ý.

### Lịch và timezone

- [ ] Chọn every cho cadence và cron cho thời điểm lịch.
- [ ] Dùng cron sáu trường cho Processing Engine.
- [ ] Kiểm tra đơn vị duration và giới hạn một năm.
- [ ] Biết schedule_time là naive datetime theo local timezone của server.
- [ ] Chuyển start/stop sang UTC rõ ràng.
- [ ] Kiểm thử DST nếu lịch theo vùng có thay đổi giờ.

### Độ tin cậy và tính đúng đắn

- [ ] Window bounds ổn định khi retry.
- [ ] Dùng start inclusive, stop exclusive.
- [ ] Có grace period theo ingest lag đo được.
- [ ] Có checkpoint bền vững; không chỉ dùng plugin in-memory cache.
- [ ] Đã xác định error_behavior và run_async.
- [ ] Không coi retry là exactly-once.
- [ ] Output có identity ổn định và có chiến lược correction/version.
- [ ] Backfill được tách và giới hạn tài nguyên.

### Quan sát và bảo mật

- [ ] Có log, success/failure count, duration và last successful window.
- [ ] Có alert khi window lag hoặc job failure vượt ngưỡng.
- [ ] Token chỉ có quyền query/write cần thiết.
- [ ] Secret không hard-code trong plugin hoặc scheduler manifest.
- [ ] Query và write API có kiểm tra response.
- [ ] Batch write xử lý rõ partial write và lỗi schema.

**Ghi nhớ:** Processing Engine phù hợp scheduled plugin Python gọn, gắn với dữ liệu InfluxDB; scheduler ngoài phù hợp workflow có nhiều hệ thống, dependency, backfill và quản trị job tập trung. Dù chọn cách nào, hãy tính cửa sổ từ lịch chạy ổn định, chờ dữ liệu đến muộn theo grace period, ghi checkpoint bền vững và thiết kế retry có idempotency. Một trigger được gọi thành công chưa có nghĩa aggregate đã được ghi và kiểm chứng thành công.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — plugin, trigger, lịch every/cron, CLI và HTTP API.
2. [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/) — tạo trigger, trigger settings, cron sáu trường, interval, retry và concurrency.
3. [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — process_scheduled_call, schedule_time, query, write, cache, LineBuilder và log.
4. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/) — bật Processing Engine và tạo plugin.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — plugin-dir và cấu hình Processing Engine.
6. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/) — bảng system.processing_engine_logs và các cột log.
7. [InfluxDB 3 Enterprise — Processing engine](https://docs.influxdata.com/influxdb3/enterprise/plugins/) — scheduled plugin, report generation và health checks.
8. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/) — kiến trúc process node và yêu cầu Enterprise 3.12+.
9. [InfluxDB 3 Cloud — influxdb3 CLI](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/) — giới hạn Cloud về plugin preinstalled và scheduled trigger.
10. [InfluxDB 3 Core — Query data API](https://docs.influxdata.com/influxdb3/core/api/query-data/) — endpoint SQL và InfluxQL.
11. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — endpoint line protocol, precision, partial writes và response.
12. [InfluxDB 3 Core — All API endpoints](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/) — danh sách endpoint query, write và Processing Engine.
