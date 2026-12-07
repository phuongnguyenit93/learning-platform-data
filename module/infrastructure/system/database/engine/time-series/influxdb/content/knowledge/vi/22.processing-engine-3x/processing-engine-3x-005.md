# Trigger theo lịch và yêu cầu HTTP theo khả năng hỗ trợ

> **Chương:** Processing Engine (3.x). **Phạm vi:** Tạo và vận hành scheduled trigger cùng HTTP request trigger trong Processing Engine của InfluxDB 3 Core và Enterprise. Bài tập trung vào cú pháp `every:<DURATION>`/`cron:<EXPRESSION>`, callback Python `process_scheduled_call()`, endpoint `request:<path>`, callback `process_request()`, trigger arguments, cấu hình lỗi/đồng thời, xác thực HTTP và khác biệt khi chạy Enterprise cluster. Trigger theo WAL (`table:`/`all_tables`) chỉ được nhắc để phân biệt loại sự kiện; không đi sâu vào xử lý write event.

## 1. Processing Engine và trigger

Processing Engine là môi trường Python được nhúng trong tiến trình InfluxDB 3. Plugin Python được kích hoạt bởi trigger, có thể truy vấn dữ liệu, ghi dữ liệu, ghi log, gọi dịch vụ bên ngoài hoặc trả lời HTTP request. Nhờ vậy, một số tác vụ tự động hóa có thể chạy cùng database mà không cần dựng thêm một worker service riêng.

Trong phạm vi bài này, có hai loại trigger:

- **Scheduled trigger:** chạy theo chu kỳ `every:<DURATION>` hoặc theo lịch `cron:<EXPRESSION>`. Dùng cho kiểm tra sức khỏe, tính toán định kỳ, báo cáo và tác vụ thu thập theo thời gian.
- **HTTP request trigger:** tạo endpoint `/api/v3/engine/<REQUEST_PATH>` bằng `request:<REQUEST_PATH>`. Dùng cho webhook, thao tác on-demand hoặc API nhỏ gắn với database.

Processing Engine của cả **InfluxDB 3 Core** và **InfluxDB 3 Enterprise** đều hỗ trợ scheduled trigger và HTTP request trigger theo tài liệu hiện hành. Enterprise bổ sung cách điều phối trigger trên process node khi chạy cluster; không nên mặc định mọi lệnh cấu hình cluster đều áp dụng cho Core.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định Processing Engine đã được bật và plugin nằm đúng thư mục.
- Chọn `every:` hay `cron:` cho một tác vụ định kỳ.
- Viết đúng callback `process_scheduled_call()` và đọc `schedule_time`.
- Tạo HTTP endpoint bằng `request:<path>` và viết callback `process_request()`.
- Truyền cấu hình bằng `trigger_arguments` và đọc qua `args`.
- Tạo trigger bằng CLI hoặc HTTP API.
- Chọn `run_async` và `error_behavior` phù hợp.
- Kiểm tra trigger, chạy thử plugin, đọc log và xử lý lỗi.
- Cấu hình process node và `node-spec` để tránh chạy lịch trùng trong Enterprise cluster.

## 2. Kiểm tra Processing Engine đã được bật

Processing Engine được kích hoạt khi server được cấu hình `--plugin-dir` hoặc biến môi trường `INFLUXDB3_PLUGIN_DIR`.

| Cách cài đặt | Trạng thái mặc định theo tài liệu InfluxDB 3 |
|---|---|
| Docker image | Đã bật, mặc định `INFLUXDB3_PLUGIN_DIR=/plugins` |
| DEB/RPM | Đã bật, mặc định `/var/lib/influxdb3/plugins` |
| Binary/source | Chưa bật nếu không cấu hình `plugin-dir` |

Nếu chạy từ binary/source, khởi động server với plugin directory:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --node-id influx-node-01 \
  --plugin-dir ~/.influxdb3/plugins
```

Thay `--object-store`, `--data-dir` và `--node-id` theo cách triển khai thực tế. `--plugin-dir` là thư mục server dùng để tải plugin; đường dẫn plugin của trigger phải nằm trong phạm vi thư mục này.

Khi dùng bản cài đặt từ archive, giữ thư mục `python/` đi cùng binary `influxdb3` trong cùng cây cài đặt. Processing Engine sử dụng Python runtime được đóng gói với InfluxDB; không tự tạo virtual environment bằng system Python để chạy plugin.

### 2.1. Chuẩn bị plugin

Một plugin đơn giản là file `.py` chứa callback có chữ ký phù hợp trigger. Ví dụ:

```text
plugins/
  scheduled_health.py
  webhook_handler.py
```

Có thể đặt plugin trong thư mục con của `plugin-dir`, ví dụ `monitoring/scheduled_health.py`. Khi tạo trigger, dùng đường dẫn tương đối hợp lệ theo plugin directory.

Nếu cần thư viện bên thứ ba, cài vào môi trường plugin:

```bash
influxdb3 install package requests
```

Có thể cài bằng HTTP API plugin environment nếu cần tự động hóa. Tài liệu Processing Engine khuyến nghị dùng Python runtime đi kèm InfluxDB. Trong môi trường kiểm soát chặt, cài trước dependency đã được duyệt rồi cấu hình `--package-manager disabled`.

### 2.2. Quyền triển khai plugin

Plugin là mã Python được thực thi trong tiến trình database:

- Xem xét mã trước khi triển khai và thử trên môi trường không phải production.
- Upload plugin bằng `--upload` cần admin token; token resource thông thường không được quyền upload hoặc cập nhật mã plugin.
- Đường dẫn plugin bị kiểm tra để chặn `../`, đường dẫn tuyệt đối và symlink thoát khỏi plugin directory.
- Không ghi token, mật khẩu hoặc webhook secret vào file plugin hay log.
- Plugin có thể tiêu thụ CPU, bộ nhớ và thời gian của tiến trình InfluxDB; tránh vòng lặp vô hạn hoặc thao tác chặn kéo dài.

## 3. Chọn loại trigger phù hợp

| Nhu cầu | Trigger specification | Callback Python |
|---|---|---|
| Chạy mỗi 5 phút | `every:5m` | `process_scheduled_call()` |
| Chạy lúc 8 giờ mỗi ngày | `cron:0 0 8 * * *` | `process_scheduled_call()` |
| Chạy khi client gọi endpoint webhook | `request:webhook` | `process_request()` |
| Chạy khi dữ liệu được ghi vào một table | `table:TABLE_NAME` | `process_writes()` |
| Chạy khi có dữ liệu ghi vào mọi table | `all_tables` | `process_writes()` |

Hai dòng cuối là write/WAL trigger, được liệt kê để phân biệt với schedule và HTTP trigger. Chúng có callback và vòng đời khác, không dùng `process_scheduled_call()` hoặc `process_request()`.

## 4. Scheduled trigger: chạy theo chu kỳ

### 4.1. Dùng every

`every:<DURATION>` chạy plugin theo khoảng thời gian:

```bash
# Chạy mỗi 5 phút
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  scheduled_health
```

Các đơn vị duration được tài liệu CLI hiện hành hỗ trợ:

| Đơn vị | Ví dụ | Ý nghĩa |
|---|---|---|
| `s` | `every:30s` | 30 giây |
| `m` | `every:5m` | 5 phút |
| `h` | `every:1h` | 1 giờ |
| `d` | `every:1d` | 1 ngày |
| `w` | `every:1w` | 1 tuần |
| `M` | `every:1M` | 1 tháng |
| `y` | `every:1y` | 1 năm |

Khoảng lặp tối đa theo tài liệu hiện hành là một năm. Phân biệt `m` (phút) và `M` (tháng).

### 4.2. Dùng cron

`cron:<EXPRESSION>` dùng extended cron sáu trường theo thứ tự:

```text
second minute hour day_of_month month day_of_week
```

Ví dụ chạy mỗi ngày lúc 08:00:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path daily_report.py \
  --trigger-spec "cron:0 0 8 * * *" \
  daily_report
```

Một vài ví dụ khác:

| Trigger specification | Lịch |
|---|---|
| `cron:0 0 8 * * *` | Mỗi ngày lúc 08:00:00 |
| `cron:0 30 14 * * 5` | Thứ Sáu lúc 14:30:00 |
| `cron:0 0 0 1 * *` | Ngày đầu tháng lúc nửa đêm |
| `cron:0 */15 * * * *` | Mỗi 15 phút, tại giây 0 |

Cron của Processing Engine là dạng sáu trường có giây, khác biểu thức cron năm trường thường gặp ở một số hệ điều hành. Không bỏ trường giây khi viết trigger specification.

### 4.3. Múi giờ và thời điểm callback

Callback nhận thời điểm trigger dự kiến qua `schedule_time`. Theo Python API reference, giá trị này:

- Là `datetime` không gắn timezone (`naive datetime`).
- Được tạo từ `datetime.fromtimestamp()`, nên biểu diễn theo múi giờ local của server.
- Bị cắt phần lẻ giây.

Vì vậy, cron và logic diễn giải `schedule_time` cần được thiết kế theo timezone của server. Nếu nghiệp vụ cần mốc UTC hoặc múi giờ cố định, hãy cấu hình timezone của host rõ ràng và chuyển đổi có chủ đích trong plugin; không tự coi `schedule_time` là UTC.

## 5. Viết callback process_scheduled_call()

Một scheduled plugin định nghĩa hàm `process_scheduled_call()`:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    influxdb3_local.info(
        f"Scheduled check fired at {schedule_time.isoformat()}"
    )

    # Trigger arguments are strings.
    threshold = float((args or {}).get("threshold", "80"))

    rows = influxdb3_local.query(
        """
        SELECT AVG(usage_user) AS avg_usage
        FROM cpu
        WHERE time >= now() - INTERVAL '15 minutes'
        """
    )

    avg_usage = rows[0]["avg_usage"] if rows else None
    if avg_usage is None:
        influxdb3_local.warn("No CPU samples found in the last 15 minutes")
        return

    if avg_usage >= threshold:
        influxdb3_local.warn(
            f"CPU usage {avg_usage:.2f} reached threshold {threshold:.2f}"
        )
    else:
        influxdb3_local.info(
            f"CPU usage {avg_usage:.2f} is below threshold {threshold:.2f}"
        )
```

Trong ví dụ:

- `influxdb3_local` là đối tượng runtime do InfluxDB truyền vào, không cần import.
- `schedule_time` là mốc lịch callback được kích hoạt.
- `args` là mapping `str -> str` lấy từ `trigger_arguments`.
- `influxdb3_local.query()` chạy SQL và trả danh sách dictionary theo từng row.
- `info()`, `warn()` và `error()` ghi log vào Processing Engine.

Tên table và field trong SQL phải khớp schema database của bạn. Ví dụ dùng table `cpu` có field `usage_user`; nếu dữ liệu thực tế dùng tên khác, hãy thay đúng tên.

### 5.1. Truyền cấu hình vào scheduled plugin

CLI dùng `--trigger-arguments` với các cặp `key=value` phân tách bằng dấu phẩy:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  --trigger-arguments "threshold=85" \
  scheduled_health
```

Trong plugin, `args["threshold"]` là chuỗi `"85"`; cần chuyển thành `float` hoặc `int` trước khi so sánh số. HTTP API dùng object JSON `trigger_arguments`, nhưng các giá trị vẫn được truyền cho plugin dưới dạng chuỗi.

Không dùng dấu phẩy trong giá trị CLI nếu nó sẽ bị hiểu thành ranh giới giữa các cặp key/value. Với cấu hình phức tạp, ưu tiên API JSON hoặc file cấu hình riêng.

## 6. Tạo scheduled trigger bằng HTTP API

Endpoint tạo trigger là `POST /api/v3/configure/processing_engine_trigger`. Request cấu hình schedule có dạng:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/configure/processing_engine_trigger" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "trigger_name": "scheduled_health",
    "plugin_filename": "scheduled_health.py",
    "trigger_specification": "every:5m",
    "trigger_settings": {
      "run_async": false,
      "error_behavior": "log"
    },
    "trigger_arguments": {
      "threshold": "85"
    },
    "disabled": false
  }'
```

Các trường chính:

| Trường | Vai trò |
|---|---|
| `db` | Database gắn với trigger |
| `trigger_name` | Tên định danh trigger |
| `plugin_filename` | File plugin trong plugin directory |
| `trigger_specification` | `every:<DURATION>` hoặc `cron:<EXPRESSION>` |
| `trigger_settings` | Cách chạy đồng thời và xử lý lỗi |
| `trigger_arguments` | Mapping cấu hình truyền vào `args` |
| `disabled` | Tạo trigger ở trạng thái tắt nếu là `true` |

Request quản trị cần token có quyền phù hợp. Dùng HTTPS trong môi trường có TLS; thay `localhost`, database và token theo triển khai.

## 7. HTTP request trigger: tạo endpoint on-demand

### 7.1. Cấu hình request path

`request:<REQUEST_PATH>` tạo endpoint:

```text
/api/v3/engine/<REQUEST_PATH>
```

Ví dụ tạo endpoint `/api/v3/engine/webhook`:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  webhook_processor
```

Sau khi trigger được tạo và bật, client có thể gọi endpoint bằng HTTP `GET` hoặc `POST`. Endpoint gắn với database mà trigger được tạo.

### 7.2. Viết callback process_request()

HTTP request plugin định nghĩa:

```python
import json


def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    try:
        payload = json.loads(request_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        body = json.dumps({"error": "Request body must be valid JSON"})
        return (body, 400, {"Content-Type": "application/json"})

    event_type = payload.get("event_type")
    device_id = payload.get("device_id")

    if not isinstance(event_type, str) or not event_type:
        body = json.dumps({"error": "event_type is required"})
        return (body, 400, {"Content-Type": "application/json"})

    accepted_event = (args or {}).get("accepted_event", "threshold_exceeded")
    if event_type != accepted_event:
        body = json.dumps({"error": "Unsupported event type"})
        return (body, 422, {"Content-Type": "application/json"})

    influxdb3_local.info(
        f"Received {event_type} for device {device_id or 'unknown'}"
    )

    return {
        "accepted": True,
        "event_type": event_type,
        "device_id": device_id,
    }
```

Chữ ký callback nhận:

- `query_params`: query string của URL, mapping chuỗi sang chuỗi.
- `request_headers`: header của request, tên header được chuyển về chữ thường.
- `request_body`: body nguyên dạng bytes; decode UTF-8 trước khi parse JSON.
- `args`: trigger arguments cấu hình khi tạo trigger.

Python API reference hiện hành nêu rõ header `Authorization` của client bị loại bỏ trước khi truyền `request_headers` cho plugin. Vì vậy, plugin không thể đọc lại Bearer token qua mapping này. Nếu cần xác thực danh tính webhook/client ở tầng ứng dụng, hãy thiết kế cơ chế xác thực tại gateway/reverse proxy hoặc dùng một custom header đã được xác minh bằng secret được quản lý an toàn. Không ghi secret vào mã nguồn hoặc log.

### 7.3. Các kiểu response được hỗ trợ

`process_request()` phải trả về giá trị có thể chuyển thành HTTP response:

| Giá trị trả về | Hành vi |
|---|---|
| `dict` hoặc `list` | JSON response, mặc định HTTP 200 |
| `str` | Body dạng text, mặc định HTTP 200 |
| `(body, status)` | Body và status code theo quy ước Flask |
| `(body, status, headers)` | Body, status và headers |
| Flask-style response object | Chỉ hỗ trợ object đáp ứng giao diện được tài liệu mô tả |

Không trả `None` hoặc object tùy ý; request sẽ lỗi 500. Không trả `bytes` với kỳ vọng nhận nguyên body: API reference cảnh báo `bytes` được xem như iterable số nguyên và có thể tạo body rỗng. Hãy trả string, dictionary hoặc list.

## 8. Tạo HTTP request trigger bằng HTTP API

Ví dụ cấu hình webhook bằng `POST /api/v3/configure/processing_engine_trigger`:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/configure/processing_engine_trigger" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "trigger_name": "webhook_processor",
    "plugin_filename": "webhook_handler.py",
    "trigger_specification": "request:webhook",
    "trigger_settings": {
      "run_async": false,
      "error_behavior": "log"
    },
    "trigger_arguments": {
      "accepted_event": "threshold_exceeded"
    },
    "disabled": false
  }'
```

Gọi endpoint:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/webhook" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "event_type": "threshold_exceeded",
    "device_id": "pump-07",
    "value": 92.4
  }'
```

API reference mô tả endpoint on-request có thể trả 200 khi plugin được thực thi, 400 khi request sai định dạng, 401 khi không được xác thực, 404 khi không tìm thấy plugin và 500 khi xử lý thất bại. Response cụ thể còn phụ thuộc giá trị mà callback trả về.

## 9. Trigger settings: đồng thời và xử lý lỗi

### 9.1. Chạy đồng bộ hay bất đồng bộ

Mặc định trigger chạy đồng bộ: mỗi instance đợi instance trước hoàn thành rồi mới chạy tiếp. Có thể bật `run_async` để cho phép nhiều instance của cùng trigger chạy đồng thời.

| Cấu hình | Hành vi | Phù hợp khi |
|---|---|---|
| `run_async: false` | Các lần chạy cùng trigger xếp hàng, chờ lần trước hoàn tất | Tác vụ cần tránh chồng lấn |
| `run_async: true` | Nhiều lần chạy có thể đồng thời | Tác vụ độc lập, đã kiểm soát concurrency |

Ví dụ CLI:

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  --run-asynchronous \
  webhook_processor_async
```

Khi bật asynchronous, không giả định thứ tự hoàn thành giống thứ tự request đến. Nếu plugin cập nhật cùng một trạng thái, ghi cùng time range hoặc gọi API bên ngoài, hãy thiết kế idempotency key, khóa/đồng bộ hoặc cơ chế chống xử lý trùng phù hợp.

### 9.2. Chọn error_behavior

Có ba cách xử lý lỗi:

| Giá trị | Hành vi |
|---|---|
| `log` | Mặc định; ghi lỗi ra stdout và `system.processing_engine_logs` |
| `retry` | Thử chạy lại ngay sau lỗi |
| `disable` | Tự động tắt trigger khi có lỗi; cần bật lại sau khi sửa |

`retry` có thể khiến thao tác bên ngoài được thực hiện nhiều lần nếu plugin đã gửi request hoặc ghi dữ liệu trước khi phát sinh lỗi. Vì vậy, plugin có side effect nên idempotent hoặc kiểm tra khóa giao dịch trước khi retry. `disable` phù hợp với trigger quan trọng mà lỗi cần được người vận hành xử lý trước khi chạy tiếp.

### 9.3. Trigger arguments

`trigger_arguments` truyền cấu hình tĩnh từ trigger vào plugin. Các giá trị được cung cấp dưới dạng `Dict[str, str]`; ví dụ:

```json
{
  "threshold": "90",
  "lookback": "15m",
  "notification_channel": "ops"
}
```

Plugin phải kiểm tra key có tồn tại, chuyển kiểu và xác thực miền giá trị. Không tin dữ liệu cấu hình chỉ vì nó đến từ trigger; giá trị sai kiểu có thể làm callback lỗi ở runtime.

## 10. Enterprise cluster: process node và node-spec

Trong single-node Core hoặc Enterprise, Processing Engine chạy trên server đã bật plugin directory. Trong Enterprise cluster, tài liệu khuyến nghị chạy Processing Engine trên một process node riêng:

```bash
influxdb3 serve \
  --mode=process \
  --plugin-dir /var/lib/influxdb3/plugins \
  --node-id process-01 \
  --cluster-id telemetry-prod
```

Process node không lưu write và không trực tiếp trả lời query dữ liệu. Plugin dùng internode protocol để truy vấn trên query node, ghi qua ingest node và gửi log về ingest node. Các ingest/query node cần được cấu hình `--internode-bind-addr` theo hướng dẫn cluster.

### 10.1. Pin trigger vào đúng process node

Trong Enterprise cluster, `--node-spec` xác định process node sở hữu trigger:

- Mặc định `all` khiến mọi process node sở hữu trigger.
- Với scheduled trigger, mỗi process node có scheduler riêng; để `all` có thể làm cùng lịch chạy nhiều lần.
- Với HTTP request trigger, route tồn tại trên node sở hữu trigger. Gọi nhầm node có thể nhận 404 hoặc 405.

Vì vậy, trong cluster nên pin trigger vào một process node được chọn:

```bash
influxdb3 create trigger \
  --host http://process-01:8181 \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  --node-spec "nodes:process-01" \
  scheduled_health
```

Tạo request trigger trên cùng process node và gửi request tới node đó:

```bash
influxdb3 create trigger \
  --host http://process-01:8181 \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  --node-spec "nodes:process-01" \
  webhook_processor
```

`--node-spec` là tùy chọn Enterprise cho process node selection; không thêm vào lệnh Core. Nếu có nhiều process node được chỉ định, giữ plugin files và Python packages đồng bộ trên các node có thể thực thi trigger. Khi thay process node, cần cập nhật quyền sở hữu trigger và endpoint routing.

## 11. Quản lý trigger và quan sát hoạt động

### 11.1. Liệt kê trigger

Có thể xem summary của database:

```bash
influxdb3 show summary \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN"
```

Hoặc xem system table:

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table processing_engine_triggers
```

System table giúp kiểm tra tên trigger, plugin, trigger specification và trạng thái disabled. Trong Enterprise cluster, bảng này không nhất thiết thể hiện đầy đủ node ownership (`node-spec`); cần kiểm tra log có `node_id` hoặc cấu hình process node.

### 11.2. Bật, tắt và xóa trigger

Tạm dừng một trigger:

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  webhook_processor
```

Bật lại sau khi sửa plugin:

```bash
influxdb3 enable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  webhook_processor
```

Xóa trigger khi không còn sử dụng:

```bash
influxdb3 delete trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --force \
  webhook_processor
```

Xóa trigger không đồng nghĩa xóa dữ liệu time series đã được plugin ghi trước đó. Cần đánh giá riêng vòng đời dữ liệu nếu plugin tạo bảng hoặc measurement dẫn xuất.

### 11.3. Đọc log của trigger

Plugin có thể ghi:

```python
influxdb3_local.info("Plugin started")
influxdb3_local.warn("No rows found")
influxdb3_local.error("External endpoint returned an error")
```

Log được lưu trong `system.processing_engine_logs` của database gắn với trigger; `_internal` cũng có log tổng hợp từ các trigger:

```sql
SELECT
    event_time,
    trigger_name,
    log_level,
    log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'scheduled_health'
ORDER BY event_time DESC
LIMIT 20
```

Chạy bằng CLI:

```bash
influxdb3 query \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT event_time, log_level, log_text
   FROM system.processing_engine_logs
   WHERE trigger_name = 'scheduled_health'
   ORDER BY event_time DESC
   LIMIT 20"
```

Nếu cần xem log trên mọi database:

```bash
influxdb3 query \
  --database _internal \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT event_time, trigger_name, log_level, log_text
   FROM system.processing_engine_logs
   ORDER BY event_time DESC
   LIMIT 50"
```

Log table hữu ích để kiểm tra logic nghiệp vụ. Python traceback và lỗi khởi tạo plugin có thể xuất hiện trong log của process node/server; khi log table không có thông tin đủ, kiểm tra log tiến trình InfluxDB.

## 12. Kiểm thử plugin trước khi bật lịch production

### 12.1. Kiểm thử scheduled plugin

CLI có lệnh `influxdb3 test schedule_plugin`. Ví dụ:

```bash
influxdb3 test schedule_plugin \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --input-arguments "threshold=85" \
  --schedule "0 0 * * * ?" \
  "$PLUGIN_DIR/scheduled_health.py"
```

Lưu ý: tùy chọn `--schedule` của lệnh test dùng Quartz cron syntax. Đây là cú pháp của test runner; trigger thật vẫn dùng trigger specification như `cron:0 0 8 * * *` hoặc `every:5m`. Không sao chép nguyên chuỗi cron test vào `--trigger-spec` mà không chuyển đổi.

Trong plugin test, query đọc dữ liệu từ server được chỉ định; các write không được gửi vào database thật mà được trả lại trong kết quả test. Đây là cách kiểm tra hành vi ghi mà không tạo side effect dữ liệu production.

### 12.2. Kiểm thử HTTP plugin

Sau khi tạo trigger trên môi trường development, gọi endpoint bằng request mẫu:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/webhook" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"event_type":"threshold_exceeded","device_id":"pump-07"}'
```

Kiểm tra đồng thời:

1. HTTP status và body trả về.
2. Log `INFO`, `WARN`, `ERROR` của trigger.
3. Các query/write mà plugin thực hiện.
4. Trường hợp body rỗng, JSON sai, thiếu field và payload không hợp lệ.
5. Request lặp lại để xác minh xử lý idempotent.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Không thấy lệnh tạo trigger hoạt động | Processing Engine chưa bật hoặc thiếu `plugin-dir` | Kiểm tra `--plugin-dir`, `INFLUXDB3_PLUGIN_DIR` và startup log |
| Plugin not found | Sai filename hoặc file chưa nằm trong plugin directory | Kiểm tra path, tên file và quyền upload |
| Callback không chạy theo lịch | Trigger disabled, cron sai số trường hoặc trigger tạo trên node khác | Kiểm tra `processing_engine_triggers`, schedule và node ownership |
| Lịch chạy hai lần trong Enterprise cluster | Trigger được sở hữu bởi mọi process node (`node-spec all`) | Pin trigger bằng `--node-spec nodes:<process-node-id>` |
| Cron lệch giờ | Hiểu `schedule_time` là UTC trong khi nó là naive server-local datetime | Kiểm tra timezone của server và chuyển đổi rõ ràng |
| `args["threshold"]` gây lỗi kiểu | Trigger arguments luôn là string | Chuyển `float()`/`int()` và kiểm tra lỗi parse |
| HTTP endpoint trả 404 | Sai request path hoặc gọi nhầm process node | Đối chiếu `request:<path>` và route `/api/v3/engine/<path>` |
| HTTP endpoint trả 405 | Gửi request tới node không chạy Processing Engine | Gửi tới process node sở hữu route |
| Plugin không đọc được Authorization | Engine loại client Authorization header trước khi chuyển headers vào plugin | Xác thực tại gateway hoặc dùng custom header/secret phù hợp |
| HTTP request trả 500 dù plugin chạy | Callback trả `None`, object không hỗ trợ hoặc bytes | Trả dict/list/string hoặc tuple response hợp lệ |
| Trigger retry gây gửi webhook trùng | `error_behavior=retry` thực thi lại sau lỗi | Thiết kế idempotency key và xử lý side effect lặp |
| Các lần chạy chồng lấn | `run_async=true` và lần trước chưa kết thúc | Tắt async hoặc bảo đảm logic concurrency-safe |
| Trigger tự disable | `error_behavior=disable` và lần chạy gặp lỗi | Đọc log, sửa plugin rồi enable lại |
| Log table chưa có dòng mới | Đang xem nhầm database hoặc traceback chỉ nằm trong server log | Kiểm tra database trigger, `_internal` và process node log |
| Import package thất bại | Cài vào system Python thay vì plugin environment hoặc package không tương thích | Dùng `influxdb3 install package` và kiểm tra import trong runtime |

## 14. Lab: thiết lập một scheduled trigger kiểm tra CPU

Lab giả định database `telemetry` có table `cpu` và field `usage_user`. Nếu schema khác, thay table/field tương ứng.

### Bước 1 — Tạo plugin

Lưu file `scheduled_health.py` vào plugin directory:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    threshold = float((args or {}).get("threshold", "85"))

    rows = influxdb3_local.query(
        """
        SELECT AVG(usage_user) AS avg_usage
        FROM cpu
        WHERE time >= now() - INTERVAL '15 minutes'
        """
    )

    avg_usage = rows[0]["avg_usage"] if rows else None
    if avg_usage is None:
        influxdb3_local.warn("No CPU data in the last 15 minutes")
        return

    if avg_usage >= threshold:
        influxdb3_local.warn(
            f"High CPU average: {avg_usage:.2f}, threshold: {threshold:.2f}"
        )
    else:
        influxdb3_local.info(
            f"CPU average: {avg_usage:.2f}, threshold: {threshold:.2f}"
        )
```

### Bước 2 — Test callback

```bash
influxdb3 test schedule_plugin \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --input-arguments "threshold=85" \
  "$PLUGIN_DIR/scheduled_health.py"
```

Xác minh output và log không có lỗi query hoặc parse argument.

### Bước 3 — Tạo trigger chạy mỗi 5 phút

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path scheduled_health.py \
  --trigger-spec "every:5m" \
  --trigger-arguments "threshold=85" \
  --error-behavior log \
  scheduled_health
```

### Bước 4 — Xem trigger và log

```bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table processing_engine_triggers

influxdb3 query \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT event_time, log_level, log_text
   FROM system.processing_engine_logs
   WHERE trigger_name = 'scheduled_health'
   ORDER BY event_time DESC
   LIMIT 20"
```

### Bước 5 — Dừng lab

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  scheduled_health
```

Sau khi dừng lab, có thể xóa trigger nếu không cần giữ cấu hình. Dữ liệu nguồn trong table `cpu` không bị thay đổi bởi thao tác disable trigger.

## 15. Lab: tạo webhook HTTP on-demand

### Bước 1 — Tạo plugin

Lưu `webhook_handler.py`:

```python
import json


def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    try:
        payload = json.loads(request_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return (
            json.dumps({"error": "invalid JSON"}),
            400,
            {"Content-Type": "application/json"},
        )

    event_type = payload.get("event_type")
    device_id = payload.get("device_id")
    expected_event = (args or {}).get("accepted_event", "threshold_exceeded")

    if event_type != expected_event:
        return (
            json.dumps({"error": "unsupported event"}),
            422,
            {"Content-Type": "application/json"},
        )

    influxdb3_local.info(
        f"Webhook accepted: event={event_type}, device={device_id}"
    )
    return {
        "accepted": True,
        "event_type": event_type,
        "device_id": device_id,
    }
```

### Bước 2 — Tạo HTTP trigger

```bash
influxdb3 create trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --path webhook_handler.py \
  --trigger-spec "request:webhook" \
  --trigger-arguments "accepted_event=threshold_exceeded" \
  webhook_processor
```

### Bước 3 — Gọi endpoint

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/webhook" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "event_type": "threshold_exceeded",
    "device_id": "pump-07",
    "value": 92.4
  }'
```

Kết quả mong đợi là JSON có `accepted: true`. Nếu gửi JSON sai hoặc event type không đúng, plugin trả lỗi 400 hoặc 422. Kiểm tra log để xác nhận request đã được xử lý.

### Bước 4 — Dừng và xóa trigger thử nghiệm

```bash
influxdb3 disable trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  webhook_processor

influxdb3 delete trigger \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --force \
  webhook_processor
```

## 16. Checklist triển khai production

- [ ] Xác định edition/version InfluxDB 3 Core hoặc Enterprise đang chạy.
- [ ] Processing Engine đã bật bằng `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`.
- [ ] Plugin file nằm trong plugin directory và đã được review.
- [ ] Python dependency được cài vào plugin environment tương thích.
- [ ] Scheduled trigger dùng đúng `every:` hoặc cron sáu trường.
- [ ] Đã xác nhận timezone server và cách diễn giải `schedule_time`.
- [ ] HTTP trigger dùng request path duy nhất, route đúng `/api/v3/engine/<path>`.
- [ ] Callback đúng chữ ký `process_scheduled_call()` hoặc `process_request()`.
- [ ] Plugin xác thực và kiểm tra `args`, query parameters, headers và request body.
- [ ] Không kỳ vọng plugin đọc được client Authorization header.
- [ ] Response HTTP thuộc kiểu được hỗ trợ; không trả `None` hoặc bytes.
- [ ] `run_async` chỉ bật khi logic an toàn khi chạy đồng thời.
- [ ] `error_behavior` được chọn có chủ đích; side effect có idempotency nếu retry.
- [ ] Trigger arguments được kiểm tra kiểu và giá trị.
- [ ] Đã test plugin trước khi bật trigger production.
- [ ] Đã kiểm tra `system.processing_engine_triggers` và `system.processing_engine_logs`.
- [ ] Enterprise cluster đã pin trigger bằng `--node-spec` và route request tới process node sở hữu trigger.
- [ ] Đã có quy trình disable, update, enable và rollback plugin.
- [ ] Secret không nằm trong source code, request log hoặc thông báo lỗi.

## 17. Ghi nhớ và tài liệu tham khảo

- Processing Engine là Python runtime nhúng trong InfluxDB 3; Core và Enterprise hỗ trợ scheduled trigger và HTTP request trigger.
- Scheduled trigger dùng `every:<DURATION>` hoặc `cron:<EXPRESSION>`; cron là biểu thức sáu trường có giây.
- Scheduled callback là `process_scheduled_call(influxdb3_local, schedule_time, args=None)`. `schedule_time` là naive datetime theo local timezone của server, cắt tới giây.
- HTTP trigger dùng `request:<REQUEST_PATH>` và endpoint `/api/v3/engine/<REQUEST_PATH>`.
- HTTP callback là `process_request(influxdb3_local, query_params, request_headers, request_body, args=None)`. Header được lowercase; Authorization của client bị loại bỏ trước callback.
- HTTP handler phải trả dict/list/string hoặc tuple response phù hợp; không trả `None` hoặc bytes với kỳ vọng body nguyên dạng.
- `trigger_arguments` là mapping string-to-string; chuyển kiểu và kiểm tra giá trị trong plugin.
- Mặc định trigger đồng bộ; `run_async` cho phép nhiều instance chạy song song.
- `error_behavior` có `log`, `retry`, `disable`. Retry có thể lặp side effect nếu plugin không idempotent.
- Trong Enterprise cluster, pin scheduled/request trigger vào process node bằng `--node-spec`; gọi HTTP endpoint tại process node sở hữu route để tránh chạy lịch trùng hoặc nhận 404/405.
- Log được ghi vào `system.processing_engine_logs`; trigger configuration được thể hiện trong `system.processing_engine_triggers`.

Tài liệu chính thức:

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — bật Processing Engine, tạo scheduled/HTTP trigger, trigger arguments, run mode và error behavior.
2. [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — chữ ký callback, request response, query/write API và log.
3. [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/) — endpoint quản lý trigger và endpoint on-request.
4. [InfluxDB 3 Core — influxdb3 create trigger](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/trigger/) — cú pháp CLI, trigger specification và options.
5. [InfluxDB 3 Core — Test a scheduling plugin](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/schedule_plugin/) — kiểm thử scheduled plugin và input arguments.
6. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/) — `system.processing_engine_logs`, `system.processing_engine_triggers` và plugin files.
7. [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/) — trigger types và cách chạy plugin trên Enterprise.
8. [InfluxDB 3 Enterprise — influxdb3 create trigger](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/trigger/) — tùy chọn `--node-spec` và trigger CLI.
9. [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/) — điều phối trigger, gọi request và quản lý process node trong cluster.
