# Vai trò Python plugin nhúng trong InfluxDB 3 Core và Enterprise

> **Chương:** Processing Engine (3.x). **Phạm vi:** hiểu vì sao InfluxDB 3 tích hợp Python Processing Engine, plugin và trigger kết nối với nhau như thế nào, dữ liệu được chuyển cho plugin ra sao, plugin có thể query/write/cache/log những gì, và cách triển khai khác nhau giữa Core đơn nút với Enterprise cluster. Ví dụ dùng database **telemetry**, table **env_sensor**, tag **site**/**device_id** và field **temperature_c**.

Processing Engine đưa một phần logic ứng dụng đến gần dữ liệu time-series. Thay vì để mọi phép biến đổi, kiểm tra ngưỡng hoặc tác vụ định kỳ chạy trong một dịch vụ Python riêng rồi gọi ngược lại database, InfluxDB 3 có thể nạp plugin Python vào runtime nhúng và gọi plugin khi một trigger được kích hoạt. Plugin có thể nhận batch vừa ghi, chạy theo lịch hoặc xử lý HTTP request; nó có API để query SQL, ghi Line Protocol, log và lưu trạng thái tạm trong cache.

Vai trò của plugin là mở rộng InfluxDB bằng các tác vụ hướng dữ liệu: chuẩn hóa dữ liệu mới đến, tạo metric dẫn xuất, cảnh báo, downsampling, tích hợp webhook hoặc cung cấp endpoint nghiệp vụ nhỏ. Plugin không thay thế engine lưu trữ, query engine hay hệ thống thu thập như Telegraf. Nó là lớp xử lý và tự động hóa được kích hoạt bởi sự kiện hoặc lịch, chạy trong môi trường Python mà InfluxDB quản lý.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Processing Engine là Python virtual machine nhúng trong tiến trình InfluxDB 3.
2. Phân biệt plugin, trigger, trigger specification và trigger arguments.
3. Mô tả ba loại trigger: WAL/data-write, scheduled và HTTP request.
4. Hiểu thời điểm write trigger chạy và vì sao plugin nhận batch thay vì một callback đồng bộ cho từng point.
5. Viết đúng entry point `process_writes()`, `process_scheduled_call()` hoặc `process_request()`.
6. Dùng API `influxdb3_local` để query SQL, ghi dữ liệu, log và cache.
7. Phân biệt Core chạy Processing Engine trên node đơn với Enterprise có thể tách process node trong cluster.
8. Cấu hình plugin directory, trigger, plugin path và Python dependencies.
9. Hiểu chế độ đồng bộ/bất đồng bộ và hành vi khi plugin lỗi.
10. Thiết kế plugin idempotent, tránh vòng lặp trigger và xử lý an toàn khi retry.
11. Kiểm tra log, plugin file và trigger để vận hành, gỡ lỗi.
12. Nhận biết ranh giới bảo mật: plugin là mã thực thi được tin cậy trong tiến trình server, không phải sandbox để chạy mã bất kỳ.

## 2. Processing Engine giải quyết vấn đề gì?

### 2.1 Đưa xử lý đến gần nơi dữ liệu được ghi

Một hệ thống giám sát thường có pipeline:

```mermaid
flowchart LR
    A["Telegraf / applications"] --> B["InfluxDB 3"]
    B --> C["Raw time-series tables"]
    B --> D["Processing Engine"]
    D --> E["Transform / enrich"]
    D --> F["Alert / webhook"]
    D --> G["Aggregate / rollup"]
    D --> H["Custom HTTP endpoint"]
    E --> I["Derived tables"]
    G --> I
    C --> J["SQL queries / dashboards"]
    I --> J
```

Nếu mọi tác vụ đều nằm trong một ứng dụng bên ngoài, ứng dụng đó phải tự nhận biết dữ liệu mới, truy vấn lại database, quản lý lịch, lưu trạng thái và ghi kết quả. Processing Engine cung cấp điểm móc có sẵn trong InfluxDB để triển khai các tác vụ phù hợp mà không cần thêm một dịch vụ điều phối chỉ để phản ứng với dữ liệu vừa đến.

### 2.2 Các vai trò tiêu biểu

| Vai trò | Ví dụ |
|---|---|
| Biến đổi khi ingest | Chuẩn hóa đơn vị, thêm nhãn suy ra, lọc dữ liệu không hợp lệ |
| Tạo dữ liệu dẫn xuất | Tính metric phụ, ghi sự kiện vượt ngưỡng, tạo rollup |
| Cảnh báo | Phát hiện nhiệt độ hoặc độ trễ vượt ngưỡng và gửi thông báo |
| Tác vụ định kỳ | Tổng hợp theo giờ/ngày, kiểm tra deadman, đối soát dữ liệu |
| Tích hợp | Gọi dịch vụ bên ngoài, nhận webhook, đẩy sự kiện sang hệ thống khác |
| API tùy chỉnh | Cung cấp endpoint nhỏ để truy vấn hoặc kích hoạt logic nghiệp vụ |

Một plugin có thể query dữ liệu đã lưu, xử lý kết quả rồi ghi point mới hoặc gọi hệ thống ngoài. Việc xử lý vẫn phải tuân theo giới hạn tài nguyên, bảo mật và tính đúng đắn của pipeline.

### 2.3 Khi nào nên dùng plugin?

Dùng plugin khi logic có liên hệ chặt với dữ liệu trong InfluxDB và có thể mô tả rõ thời điểm kích hoạt. Ví dụ, khi `env_sensor` nhận batch mới, plugin kiểm tra nhiệt độ và ghi một dòng cảnh báo vào table riêng.

Nếu công việc cần xử lý dài, chạy song song quy mô lớn, điều phối nhiều dịch vụ hoặc có yêu cầu cô lập tiến trình mạnh, một worker/service bên ngoài thường phù hợp hơn. Plugin là một điểm mở rộng trong database; không nên biến nó thành một nền tảng orchestration tổng quát.

## 3. Plugin, trigger và runtime

### 3.1 Plugin là gì?

Plugin là file Python định nghĩa một hàm entry point có chữ ký tương thích với loại trigger. File có thể là một module `.py` đơn hoặc một thư mục nhiều module.

- Plugin chứa logic xử lý.
- Trigger gắn plugin với một database và quy định khi nào plugin chạy.
- Trigger arguments truyền cấu hình riêng cho lần kích hoạt.
- Processing Engine nạp và gọi entry point khi trigger xảy ra.

Một file Python không tự chạy chỉ vì được đặt trong plugin directory. Cần có trigger tham chiếu đến file đó.

### 3.2 Trigger specification

InfluxDB 3 hỗ trợ ba nhóm trigger:

| Loại | Trigger specification | Entry point |
|---|---|---|
| Data write/WAL | `table:TABLE_NAME` hoặc `all_tables` | `process_writes()` |
| Scheduled | `every:DURATION` hoặc `cron:EXPRESSION` | `process_scheduled_call()` |
| HTTP request | `request:REQUEST_PATH` | `process_request()` |

Trigger xác định database, plugin path, tên trigger, specification và các argument tùy chọn. Một plugin có thể được dùng bởi trigger khác nhau nếu entry point và cấu hình tương thích.

### 3.3 Runtime nhúng, không phải Python process độc lập

Processing Engine chạy Python virtual machine bên trong tiến trình server InfluxDB 3. InfluxDB cung cấp các binding qua runtime; plugin không tự import API native của engine. Khi gọi entry point, runtime truyền đối tượng **influxdb3_local** để plugin query, write, log và quản lý cache.

Điều này giúp plugin truy cập database trực tiếp và tránh một số bước mạng trung gian. Đổi lại, mã plugin và dependency trở thành một phần của môi trường thực thi server. Lỗi, tiêu thụ CPU/bộ nhớ quá mức hoặc tác dụng phụ trong plugin có thể ảnh hưởng đến hoạt động của Processing Engine và workload khác.

## 4. Core và Enterprise: phần chung và khác biệt triển khai

### 4.1 Phần chung

InfluxDB 3 Core và Enterprise đều có Processing Engine với:

- Python VM nhúng.
- Plugin Python và trigger.
- Ba loại trigger: WAL/data-write, scheduled và HTTP request.
- API `influxdb3_local` để query, write, log và cache.
- Plugin directory, quản lý dependency và cơ chế cấu hình trigger.

Vì vậy, nhiều plugin có thể dùng chung source code giữa Core và Enterprise nếu chỉ dựa trên API được cả hai edition hỗ trợ. Khi dùng API hoặc tính năng riêng của Enterprise, cần kiểm tra tài liệu và phiên bản cụ thể.

### 4.2 InfluxDB 3 Core

Core là bản triển khai đơn nút. Processing Engine chạy trong tiến trình Core khi được bật bằng plugin directory. Docker và DEB/RPM packages hiện cấu hình Processing Engine sẵn theo mặc định; binary/source build mặc định không bật nếu không cấu hình `--plugin-dir`.

Ví dụ bật khi khởi động binary:

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir ~/.influxdb3/plugins
```

`--plugin-dir` là nơi server nạp plugin. Với bản cài từ tar archive, giữ thư mục `python/` đi cùng thư mục chứa binary `influxdb3`; runtime nhúng cần các thành phần này.

### 4.3 InfluxDB 3 Enterprise

Enterprise có thể chạy Processing Engine trong cluster. Mô hình khuyến nghị là một **standalone process node** với `--mode=process` và `--plugin-dir`. Process node chuyên chạy trigger; nó không nhận write dữ liệu nghiệp vụ và không trả lời truy vấn dữ liệu như ingest/query node.

Luồng phối hợp trong cluster:

1. Process node đọc WAL của ingest nodes từ object storage để nhận batch mới cho write trigger.
2. Schedule trigger được process node gọi theo lịch.
3. Request trigger được process node phục vụ tại endpoint của engine.
4. `influxdb3_local.query()` gửi query đến query node.
5. `influxdb3_local.write()` và log được chuyển đến ingest node qua internode protocol.

Các ingest node và query node cần cấu hình `--internode-bind-addr` theo hướng dẫn cluster. Trigger có thể được pin vào process node bằng `--node-spec`.

### 4.4 Tránh chạy trigger trùng trong cluster

Mặc định `--node-spec all` chọn mọi process node. Nếu chọn nhiều process node, WAL và scheduled triggers có thể chạy nhiều lần cho cùng một event. Với tác vụ gửi email, tạo ticket hoặc ghi dữ liệu dẫn xuất, điều này có thể tạo tác dụng phụ trùng lặp.

Trong cluster, chỉ định node cụ thể khi muốn một process node chịu trách nhiệm cho trigger:

```bash
influxdb3 create trigger \
  --host http://process-node:8181 \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --node-spec "nodes:process-01" \
  env_sensor_alert
```

Thay `process-01` bằng node ID thực tế. Dù đã pin trigger, logic quan trọng vẫn nên có khóa idempotency hoặc cơ chế chống gửi lặp vì retry, restart và các tình huống vận hành khác vẫn có thể làm một tác vụ được thực hiện lại.

## 5. Bật Processing Engine và bố trí plugin directory

### 5.1 Điều kiện kích hoạt

Processing Engine được bật khi cấu hình **--plugin-dir** hoặc biến môi trường **INFLUXDB3_PLUGIN_DIR**. Nếu không cấu hình, Python environment và các binding PyO3 không được khởi tạo; các thao tác plugin sẽ báo không có plugin directory.

| Cách cài đặt | Trạng thái mặc định theo tài liệu hiện hành |
|---|---|
| Docker images | Bật, thường dùng `INFLUXDB3_PLUGIN_DIR=/plugins` |
| DEB/RPM packages | Bật, thường dùng `/var/lib/influxdb3/plugins` |
| Binary/source | Tắt nếu không cấu hình plugin directory |

Muốn tắt trong Docker, cần unset biến môi trường hoặc dùng cơ chế unset của image. Đặt `INFLUXDB3_PLUGIN_DIR=""` không tương đương với bỏ cấu hình. Với DEB/RPM, xóa hoặc comment `plugin-dir` trong file cấu hình rồi restart service.

### 5.2 Cấu trúc plugin

Plugin đơn file:

```text
plugins/
  env_sensor_alert.py
```

Plugin nhiều file:

```text
plugins/
  env_sensor_alert/
    __init__.py
    rules.py
    formatting.py
    settings.py
```

Thư mục plugin nhiều file phải có `__init__.py`; entry point của trigger được định nghĩa trong file này. Các module khác chứa hàm hỗ trợ và được import tương đối từ package.

### 5.3 Đường dẫn plugin

Khi không dùng `--upload`, đường dẫn `--path` được giải quyết tương đối với plugin directory. Có thể dùng file đơn hoặc thư mục plugin nhiều file. Hệ thống xác thực đường dẫn để ngăn `../`, đường dẫn tuyệt đối hoặc symlink thoát khỏi plugin directory.

Ví dụ plugin nằm trong `plugins/transforms/normalize.py` thì trigger tham chiếu `transforms/normalize.py`, không trỏ tùy ý đến một file hệ thống khác.

## 6. Data-write trigger: xử lý batch từ WAL

### 6.1 Khi nào trigger chạy?

Data-write trigger dùng specification:

- `table:env_sensor`: nhận batch từ table `env_sensor`.
- `all_tables`: nhận batch từ mọi table trong database gắn với trigger.

Trigger được kích hoạt khi database flush dữ liệu ingest vào Write-Ahead Log (WAL) trong object storage. Theo cấu hình mặc định được tài liệu mô tả, WAL flush diễn ra khoảng mỗi giây. Do đó, plugin không phải callback đồng bộ cho từng dòng Line Protocol và không nên được xem như một bước xác thực chặn trước khi point được ghi.

### 6.2 Plugin nhận gì?

Entry point:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    ...
```

`table_batches` là một sequence các dictionary, mỗi dictionary đại diện cho một table:

- `table_name`: tên table.
- `rows`: danh sách hàng được ghi.
- Mỗi row là dictionary chứa column theo schema, gồm tag, field và time.
- Column không có giá trị ở hàng đó có thể là `None`.
- Timestamp trong row được biểu diễn bằng số nguyên nanosecond.

Không giả định một lần gọi chỉ chứa một row hoặc chỉ một table. Luôn lặp qua `table_batches` và lọc `table_name` trước khi xử lý.

### 6.3 Trường hợp sử dụng

- Chuẩn hóa field hoặc tạo field dẫn xuất.
- Ghi một sự kiện khi nhiệt độ vượt ngưỡng.
- Làm giàu dữ liệu bằng metadata có sẵn.
- Cập nhật một cache phục vụ lần xử lý tiếp theo.
- Gửi thông báo khi batch thỏa điều kiện.

Nếu plugin ghi dữ liệu vào table khác, cấu hình trigger chỉ cho table nguồn để tránh vòng lặp. Nếu trigger dùng `all_tables`, phải tự loại table đầu ra hoặc dùng điều kiện kiểm soát tương đương.

## 7. Scheduled trigger: tác vụ theo lịch

Scheduled trigger dùng:

- `every:5m`: chạy theo chu kỳ thời lượng.
- `cron:0 0 8 * * *`: chạy theo biểu thức cron mở rộng có giây, ví dụ 08:00 mỗi ngày.

Entry point:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    ...
```

`schedule_time` là datetime không có timezone (naive), được tạo từ timestamp theo timezone cục bộ của server và bị cắt đến độ chính xác giây. Khi so sánh với timestamp UTC của dữ liệu, hãy chuyển đổi rõ ràng timezone; không tự giả định `schedule_time` là UTC.

Scheduled trigger phù hợp cho:

- Tổng hợp dữ liệu theo giờ/ngày.
- Kiểm tra deadman hoặc dữ liệu ingest bị gián đoạn.
- Gửi báo cáo định kỳ.
- Dọn dẹp trạng thái tạm hoặc kiểm tra chất lượng dữ liệu.
- Chạy đối soát và backfill có phạm vi giới hạn.

Ví dụ tạo trigger mỗi 5 phút:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path periodic_check.py \
  --trigger-spec "every:5m" \
  --token "$ADMIN_TOKEN" \
  periodic_check
```

Schedule trigger không tự động bảo đảm tác vụ hoàn tất đúng thời điểm nghiệp vụ nếu server bận, plugin lỗi hoặc trigger bị disable. Hãy theo dõi thời gian chạy, lỗi và khoảng trễ thực tế.

## 8. HTTP request trigger: endpoint tùy chỉnh

HTTP trigger dùng `request:PATH`. Ví dụ `request:webhook` tạo endpoint:

```text
/api/v3/engine/webhook
```

Entry point:

```python
def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    ...
```

Plugin nhận:

- `query_params`: query parameters dưới dạng mapping string/string.
- `request_headers`: header dạng mapping; tên header được chuyển thành chữ thường.
- `request_body`: raw bytes của body.
- `args`: trigger arguments.

Header `Authorization` của request client bị loại bỏ trước khi plugin nhận. Vì vậy không thiết kế logic phụ thuộc vào việc đọc lại Bearer token từ `request_headers`. Xác thực request phải được thiết kế tại lớp gateway hoặc dùng cơ chế xác thực phù hợp khác; không để endpoint thực hiện thao tác nhạy cảm chỉ dựa trên việc URL khó đoán.

Plugin có thể trả dictionary để runtime chuyển thành JSON response:

```python
def process_request(influxdb3_local, query_params, request_headers, request_body, args=None):
    influxdb3_local.info("Received webhook request")
    return {
        "status": "accepted",
        "source": query_params.get("source", "unknown"),
    }
```

HTTP trigger phù hợp với webhook, API nhỏ và thao tác on-demand. Với tác vụ dài hoặc yêu cầu độ tin cậy cao, nên trả response nhanh rồi chuyển công việc sang cơ chế xử lý có kiểm soát thay vì giữ request mở quá lâu.

## 9. API runtime mà plugin được cung cấp

Runtime truyền `influxdb3_local` vào entry point. Plugin không cần import module API của engine; các object được inject trước khi function chạy. API quan trọng gồm:

| API | Vai trò |
|---|---|
| `influxdb3_local.query()` | Chạy SQL và trả danh sách row dictionary |
| `influxdb3_local.write()` | Xếp hàng một LineBuilder để ghi vào database gắn với trigger |
| `influxdb3_local.write_to_db()` | Xếp hàng write đến database khác |
| `influxdb3_local.write_sync()` | Ghi đồng bộ vào write buffer |
| `influxdb3_local.info()` | Ghi log mức INFO |
| `influxdb3_local.warn()` | Ghi log mức WARN |
| `influxdb3_local.error()` | Ghi log mức ERROR |
| `influxdb3_local.cache` | Cache trong bộ nhớ giữa các lần chạy |

### 9.1 Query dữ liệu bằng SQL

```python
rows = influxdb3_local.query(
    "SELECT site, AVG(temperature_c) AS avg_temp "
    "FROM env_sensor "
    "WHERE time > now() - INTERVAL '10 minutes' "
    "GROUP BY site"
)
```

`query()` thực thi SQL và trả list các dictionary. Nếu không chỉ định database, query dùng database gắn với trigger; có thể truyền `database=` khi cần truy vấn database khác theo quyền cho phép.

Các giá trị timestamp trả về là số nguyên nanosecond; tag dictionary-encoded được chuyển thành chuỗi; SQL NULL trở thành `None`. API hỗ trợ một tập Arrow type nhất định; kiểu ngoài tập hỗ trợ có thể gây `ValueError`. Truy vấn phải được kiểm tra theo schema thực tế, không giả định mọi kiểu Arrow đều tự động chuyển thành Python scalar.

### 9.2 Ghi dữ liệu bằng LineBuilder

`LineBuilder` được cài vào Python builtins; plugin dùng trực tiếp mà không import:

```python
line = LineBuilder("derived_metrics")
line.tag("site", "hcm")
line.float64_field("avg_temperature_c", 29.4)
influxdb3_local.write(line)
```

LineBuilder hỗ trợ tag, field kiểu số nguyên có dấu/không dấu, float, string, boolean và timestamp nanosecond. Nó xử lý escaping Line Protocol và kiểm tra tên measurement/key.

`write()` và `write_to_db()` xếp hàng write; các write này được flush khi plugin return. `write_sync()` và `write_sync_to_db()` ghi đồng bộ trong lúc plugin đang chạy; `no_sync` là tham số bắt buộc. Chỉ dùng synchronous write khi có lý do rõ ràng vì nó giữ thời gian thực thi của plugin lâu hơn.

### 9.3 Cache giữa các lần chạy

Cache lưu object Python trong bộ nhớ:

- Trigger-local cache được scope theo cặp database/trigger.
- Global cache được chia sẻ giữa các trigger trong cùng process khi chọn `use_global=True`.
- Có thể đặt TTL để dữ liệu tự hết hạn.
- Server xóa cache khi restart.

Cache phù hợp cho trạng thái tạm như giá trị gần nhất đã cảnh báo hoặc bộ đếm ngắn hạn. Không dùng cache làm nguồn lưu trữ bền vững, checkpoint duy nhất hoặc kho dữ liệu cần khôi phục sau restart. Nếu trạng thái phải sống qua restart, ghi nó vào table riêng hoặc một hệ thống lưu trữ bền vững.

### 9.4 Logging

Các lệnh `info`, `warn`, `error` ghi thông điệp vào log của Processing Engine. Log xuất hiện trong stdout và table `system.processing_engine_logs` của database gắn với trigger; đầu ra test plugin cũng có thể hiển thị log. Dùng log có cấu trúc, tránh ghi token, secret hoặc toàn bộ payload nhạy cảm.

## 10. Ví dụ: phát hiện nhiệt độ vượt ngưỡng khi ingest

**Bối cảnh:** Telegraf ghi dữ liệu cảm biến vào database `telemetry`, table `env_sensor`. Plugin kiểm tra field `temperature_c`; nếu vượt ngưỡng, nó ghi một point vào table `env_sensor_alert`. Trigger chỉ theo dõi `env_sensor`, nên point được ghi vào `env_sensor_alert` không kích hoạt lại cùng trigger.

### 10.1 File plugin

Lưu file `env_sensor_alert.py` trong plugin directory:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "35"))

    for table_batch in table_batches:
        if table_batch["table_name"] != "env_sensor":
            continue

        for row in table_batch["rows"]:
            temperature = row.get("temperature_c")
            if temperature is None or float(temperature) < threshold:
                continue

            line = LineBuilder("env_sensor_alert")

            site = row.get("site")
            device_id = row.get("device_id")

            if site is not None:
                line.tag("site", str(site))
            if device_id is not None:
                line.tag("device_id", str(device_id))

            line.float64_field("temperature_c", float(temperature))
            line.float64_field("threshold_c", threshold)

            event_time = row.get("time")
            if event_time is not None:
                line.time_ns(int(event_time))

            influxdb3_local.write(line)
            influxdb3_local.warn(
                "Temperature threshold exceeded",
                site,
                device_id,
                temperature,
            )
```

Ví dụ dùng timestamp gốc của row để sự kiện cảnh báo giữ event time của phép đo. Nếu cần lưu thời điểm plugin phát hiện, thêm field riêng như `detected_at_ns` thay vì thay timestamp gốc mà không giải thích.

### 10.2 Tạo trigger

```bash
influxdb3 create trigger \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --trigger-arguments "threshold_c=35" \
  --token "$ADMIN_TOKEN" \
  env_sensor_alert
```

Trigger nhận dữ liệu từ table `env_sensor`; `threshold_c` được truyền vào `args` dưới dạng string và plugin chuyển thành float. Tên table đầu ra là `env_sensor_alert`.

Trong Enterprise explicit schema mode, khai báo trước table `env_sensor_alert` cùng các tag/field cần ghi. Trong implicit schema mode, table và column có thể được tạo khi dữ liệu được ghi lần đầu. Quyền tạo trigger/upload plugin và quyền write dữ liệu là các quyền khác nhau; triển khai bằng credential có quyền phù hợp.

### 10.3 Xác minh kết quả

Truy vấn table cảnh báo:

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c,
  threshold_c
FROM env_sensor_alert
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 50;
```

So sánh số alert với raw source và log plugin. Nếu cùng một batch có thể được xử lý lại do retry hoặc triển khai cluster, thiết kế khóa sự kiện/logic downstream để chống tạo cảnh báo trùng. Ví dụ tối giản trên minh họa luồng dữ liệu; production cần bổ sung deduplication, policy cảnh báo lặp và xử lý lỗi gửi notification.

## 11. Trigger arguments và cấu hình tách khỏi code

Không hardcode threshold, endpoint hoặc tên nguồn trong plugin nếu các giá trị đó cần thay đổi theo môi trường. Dùng trigger arguments:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --trigger-arguments "threshold_c=35,alert_level=critical" \
  --token "$ADMIN_TOKEN" \
  env_sensor_alert
```

Runtime truyền arguments vào `args` dạng mapping string/string. Plugin cần kiểm tra key thiếu, chuyển kiểu và xác thực giá trị trước khi dùng. Không lưu secret trực tiếp trong trigger arguments nếu có cơ chế secret management phù hợp hơn; arguments thường được dùng cho cấu hình không nhạy cảm.

## 12. Đồng bộ, bất đồng bộ và xử lý lỗi

### 12.1 Đồng bộ là mặc định

Theo mặc định, trigger chạy đồng bộ: một instance trước của cùng trigger phải hoàn tất trước khi instance tiếp theo chạy. Cách này giúp tránh các lần thực thi cùng trigger chồng lấn nhưng cũng khiến một plugin chậm làm trễ lần chạy kế tiếp.

### 12.2 Chạy bất đồng bộ

Có thể bật `run_async` hoặc tùy chọn CLI tương ứng để cho phép nhiều instance của cùng trigger chạy đồng thời. Điều này tăng khả năng xử lý song song nhưng có thể làm thay đổi thứ tự hoàn thành và tạo race condition nếu plugin cùng ghi một aggregate hoặc dùng chung state.

Chỉ bật async khi plugin đã an toàn với chạy đồng thời: partition theo khóa, dùng thao tác idempotent, tránh cập nhật state không khóa và có giới hạn tải.

### 12.3 Error behavior

Trigger hỗ trợ các chính sách lỗi:

| Giá trị | Hành vi |
|---|---|
| `log` | Mặc định; ghi lỗi vào stdout và `system.processing_engine_logs` |
| `retry` | Thử chạy lại plugin ngay sau lỗi |
| `disable` | Tự động disable trigger khi có lỗi |

Ví dụ cấu hình CLI:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path env_sensor_alert.py \
  --trigger-spec "table:env_sensor" \
  --error-behavior retry \
  --token "$ADMIN_TOKEN" \
  env_sensor_alert
```

`retry` có thể lặp lại tác dụng phụ đã thực hiện một phần trước khi lỗi, chẳng hạn gửi webhook thành công nhưng write rollup thất bại. Vì vậy, không giả định retry là exactly-once. Thiết kế idempotency key, lưu trạng thái xử lý hoặc để hệ thống nhận webhook tự loại trùng.

### 12.4 Cancellation

Khi server shutdown hoặc trigger bị disable/delete, runtime có thể hủy lần chạy đang thực hiện. Logging, query và write có thể phát sinh `KeyboardInterrupt`; plugin không nên bắt `BaseException` một cách rộng rãi rồi nuốt tín hiệu hủy. Dùng `try/except Exception` cho lỗi ứng dụng và để cancellation thoát ra bình thường.

## 13. Quản lý plugin và dependency

### 13.1 Plugin local và plugin repository

Có thể triển khai plugin theo ba cách:

1. Đặt file trong plugin directory trên server.
2. Upload file/thư mục từ máy phát triển bằng `--upload`.
3. Tham chiếu plugin từ repository qua prefix `gh:` và `--plugin-repo`.

Ví dụ tham chiếu plugin chính thức:

```bash
influxdb3 create trigger \
  --database telemetry \
  --path "gh:influxdata/system_metrics/system_metrics.py" \
  --trigger-spec "every:1m" \
  --token "$ADMIN_TOKEN" \
  system_metrics
```

`gh:` không bắt buộc repository phải là GitHub; nó trỏ đến URL repository phục vụ raw plugin file theo cấu hình. Với plugin `gh:` một file, server fetch source khi tạo trigger và khi trigger khởi động. Thay source từ xa không tự động reload trong mọi phiên bản; từ v3.12.3, dùng `influxdb3 update trigger --path` để refresh path `gh:` theo tài liệu.

### 13.2 Upload và update

Upload plugin bằng `--upload` thuận tiện khi phát triển hoặc CI/CD. Upload/update plugin cần admin token vì đây là thao tác đưa mã thực thi vào server. Standard resource token không có quyền upload hoặc sửa plugin code.

Trong production, nên pre-deploy file qua kênh tin cậy, review code, dùng repository đã kiểm duyệt và áp dụng change control. Không tự động tải plugin chưa kiểm tra từ một URL không đáng tin.

### 13.3 Python dependencies

Khi bật `--plugin-dir`, InfluxDB 3 tạo Python virtual environment trong plugin directory, thường là `.venv`. Cài thư viện qua:

```bash
influxdb3 install package pandas requests numpy
```

Dùng Python interpreter đi kèm InfluxDB 3 khi cần tạo hoặc kiểm tra virtual environment. Tạo venv bằng system Python có thể dẫn đến lỗi runtime do không tương thích môi trường nhúng.

Với môi trường air-gapped hoặc yêu cầu kiểm soát supply chain, có thể cài trước dependencies được phê duyệt rồi chạy server với `--package-manager disabled`. Cấu hình này chặn lệnh cài package, nhưng không biến plugin thành mã bị giới hạn quyền thực thi.

## 14. Bảo mật và ranh giới cô lập

### 14.1 Plugin là mã thực thi được tin cậy

Plugin chạy trong Python process của Processing Engine; tài liệu Core nêu tất cả plugin dùng chung một Python process và thay đổi do plugin này gây ra có thể ảnh hưởng plugin khác. Vì vậy, coi plugin như mã server-side có đặc quyền, không phải sandbox để chạy code của người dùng cuối.

- Chỉ cho admin hoặc pipeline triển khai tin cậy upload/update plugin.
- Review code và dependency trước khi deploy.
- Hạn chế quyền file system của tài khoản chạy InfluxDB.
- Không ghi secret hoặc payload nhạy cảm vào log.
- Không đặt secret dài hạn trong source code hoặc repository công khai.
- Theo dõi plugin và trigger sau mỗi lần thay đổi.

### 14.2 Kiểm tra đường dẫn và quyền upload

Server chặn path traversal (`../`), absolute path và symlink thoát khỏi plugin directory. Tuy vậy, path validation không thay thế code review hay kiểm soát dependency.

Upload plugin và update trigger yêu cầu admin token. Không dùng admin token trong Telegraf hoặc ứng dụng chỉ query/write dữ liệu. Tách quyền quản trị plugin khỏi quyền ingest/query.

### 14.3 Bảo vệ HTTP trigger

Với request trigger, header `Authorization` của client bị loại khỏi mapping header mà plugin nhận. Không giả định plugin có thể tự đọc Bearer token của request. Nếu endpoint dùng để thay đổi trạng thái hoặc ghi dữ liệu nhạy cảm, đặt xác thực ở gateway hoặc thiết kế cơ chế xác thực riêng có kiểm soát; không để endpoint công khai chỉ dựa vào path khó đoán.

## 15. Quan sát và gỡ lỗi

### 15.1 Liệt kê plugin đã nạp

CLI:

```bash
influxdb3 show plugins --token "$ADMIN_TOKEN"
```

Có thể dùng JSON cho tự động hóa:

```bash
influxdb3 show plugins --format json --token "$ADMIN_TOKEN"
```

### 15.2 Xem file plugin

Table `system.plugin_files` trong database `_internal` cung cấp metadata file plugin, chẳng hạn tên plugin, file, đường dẫn, kích thước và thời điểm sửa đổi. Truy vấn này cần credential quản trị phù hợp.

### 15.3 Xem log

Query log trong database gắn với trigger:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

Kiểm tra các mức INFO/WARN/ERROR, tên trigger và thông điệp lỗi. Log hữu ích để phân biệt plugin không được kích hoạt, plugin chạy nhưng không có row thỏa điều kiện, query lỗi hay write bị từ chối.

### 15.4 Kiểm tra trigger và trạng thái

Dùng lệnh `influxdb3 show summary --database telemetry` để xem thông tin trigger liên quan database; kiểm tra trigger có bị disable sau lỗi hay không. Với cluster Enterprise, xác minh trigger đang được pin vào process node mong muốn và request endpoint được gửi đến đúng node.

## 16. Giới hạn và nguyên tắc thiết kế

1. **WAL trigger là batch event:** không giả định một callback cho mỗi point hoặc một lần chạy đúng mỗi giây.
2. **Không có bảo đảm exactly-once tổng quát:** retry, restart và cluster routing đòi hỏi idempotency.
3. **Không tạo vòng lặp:** write vào table đầu ra không nên kích hoạt lại cùng trigger một cách vô hạn.
4. **Giới hạn thời gian xử lý:** tránh query không giới hạn, vòng lặp dài và gọi dịch vụ ngoài chậm trong trigger đồng bộ.
5. **Cache không bền vững:** server restart sẽ xóa cache; dùng table cho trạng thái phải khôi phục.
6. **Query API có giới hạn kiểu:** kiểm tra kiểu Arrow trước khi dùng kết quả trong Python.
7. **Enterprise cluster cần định tuyến:** write, query và request có thể đi tới các loại node khác nhau.
8. **Nhiều process node có thể chạy trùng:** pin trigger hoặc thiết kế chống trùng.
9. **Explicit schema cần chuẩn bị output:** khai báo table/column đích trước khi plugin ghi nếu database dùng explicit schema.
10. **Plugin code ảnh hưởng server:** review dependency, giới hạn quyền deploy và theo dõi tài nguyên.

## 17. Ví dụ chọn đúng trigger

| Nhu cầu | Trigger phù hợp | Lý do |
|---|---|---|
| Kiểm tra từng batch sensor vừa ghi | `table:env_sensor` | Nhận dữ liệu mới của table cụ thể |
| Kiểm tra deadman toàn database | `every:1m` | Chạy định kỳ và query khoảng dữ liệu gần nhất |
| Tạo báo cáo lúc 08:00 | `cron:0 0 8 * * *` | Chạy theo lịch giờ cố định |
| Nhận webhook từ hệ thống ngoài | `request:webhook` | Plugin được gọi qua endpoint HTTP |
| Theo dõi nhiều table nhưng bỏ qua table debug | `all_tables` + filter | Dùng chung một plugin, loại table không cần |
| Downsample mỗi 5 phút | `every:5m` hoặc plugin Downsampler phù hợp | Tác vụ tổng hợp theo lịch |
| Gửi cảnh báo ngay khi batch mới có nhiệt độ cao | `table:env_sensor` | Xử lý sau WAL flush, không cần polling liên tục |

## 18. Bài tập tự kiểm tra

### Bài A — Vai trò Processing Engine

Processing Engine khác một Python script chạy bằng cron bên ngoài ở điểm nào?

**Đáp án:** Processing Engine là Python VM nhúng trong InfluxDB 3; plugin được trigger bởi WAL write, schedule hoặc HTTP request và có API nội bộ để query/write/log/cache. Cron bên ngoài cần tự kết nối database và điều phối thực thi.

### Bài B — WAL trigger

Một `table:env_sensor` trigger có chạy đồng bộ trước khi point được ghi vào WAL để từ chối dữ liệu sai không?

**Đáp án:** Không. Trigger chạy khi dữ liệu được flush vào WAL/object storage; nó nhận batch sau sự kiện write, không phải callback chặn trước write.

### Bài C — Chọn entry point

Nếu plugin cần chạy mỗi 10 phút để tổng hợp dữ liệu, cần định nghĩa hàm nào?

**Đáp án:** `process_scheduled_call(influxdb3_local, schedule_time, args=None)` và tạo trigger `every:10m`.

### Bài D — HTTP request

Plugin HTTP không thấy header Authorization. Vì sao?

**Đáp án:** Runtime loại header Authorization của client trước khi chuyển `request_headers` cho plugin. Thiết kế xác thực ở gateway hoặc cơ chế riêng; không dựa vào header này trong plugin.

### Bài E — Cache

Giá trị trong `influxdb3_local.cache` có còn sau khi restart server không?

**Đáp án:** Không. Cache trong bộ nhớ được xóa khi server restart; dữ liệu cần bền vững phải được ghi vào database hoặc kho lưu trữ khác.

### Bài F — Enterprise cluster

Vì sao không nên để trigger schedule chạy trên mọi process node mà không có thiết kế chống trùng?

**Đáp án:** Khi chọn nhiều process node, WAL và schedule triggers có thể chạy nhiều lần cho cùng event. Pin trigger vào một process node hoặc làm logic idempotent.

### Bài G — Retry

Plugin gửi webhook thành công rồi lỗi trước khi ghi kết quả vào database. Nếu `error_behavior=retry`, điều gì cần tính đến?

**Đáp án:** Plugin có thể chạy lại và gửi webhook lần nữa. Cần idempotency key, lưu trạng thái hoặc cơ chế nhận webhook loại trùng.

## 19. Checklist triển khai Processing Engine plugin

- [ ] Đã xác định edition Core hay Enterprise và cách triển khai đơn nút/cluster.
- [ ] Đã bật Processing Engine bằng `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`.
- [ ] Đã giữ đúng Python runtime đi kèm InfluxDB 3.
- [ ] Plugin có entry point phù hợp trigger specification.
- [ ] Trigger gắn đúng database, path, schedule hoặc table.
- [ ] `args` được kiểm tra và chuyển kiểu an toàn.
- [ ] Write trigger xử lý batch, không giả định một row mỗi lần gọi.
- [ ] Query SQL có time range và kiểu dữ liệu được xác minh.
- [ ] Output dùng `LineBuilder` và đúng timestamp/tag/field.
- [ ] Table output đã tồn tại nếu dùng explicit schema.
- [ ] Trigger không tự kích hoạt vòng lặp qua table đầu ra.
- [ ] Retry và async không tạo tác dụng phụ trùng.
- [ ] Cache chỉ dùng cho state tạm; state bền vững được lưu riêng.
- [ ] Plugin/dependency đã được review và cài bằng môi trường Python nhúng.
- [ ] Chỉ admin token được dùng cho upload/update plugin.
- [ ] Đã kiểm tra log, `show plugins` và trigger summary.
- [ ] Enterprise cluster đã pin trigger vào process node và định tuyến request đúng.
- [ ] Có kế hoạch disable/rollback plugin khi lỗi.

## 20. Kết luận

Processing Engine là lớp mở rộng Python nhúng trong InfluxDB 3 Core và Enterprise. Plugin chứa logic; trigger quyết định khi nào logic chạy; `influxdb3_local` cung cấp API query, write, log và cache. Ba trigger chính là WAL/data-write, scheduled và HTTP request, phục vụ xử lý batch ingest, tác vụ định kỳ và endpoint tùy chỉnh.

Core chạy Processing Engine trên node đơn; Enterprise có thể tách process node chuyên xử lý trigger trong cluster, định tuyến query/write qua các node phù hợp và pin trigger để tránh chạy trùng. Vì plugin chạy trong môi trường server và dùng chung Python process, triển khai phải có code review, dependency control, idempotency, logging và giám sát. Dùng plugin cho các tác vụ hướng dữ liệu, có phạm vi rõ ràng; chọn worker/service bên ngoài cho workload dài hoặc cần cô lập và điều phối phức tạp.

### Tài liệu chính thức

- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/).
- [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).
- [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/).
- [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
- [InfluxDB 3 Core — Plugin library](https://docs.influxdata.com/influxdb3/core/plugins/library/).
- [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/).
- [InfluxDB 3 Enterprise — Processing engine reference](https://docs.influxdata.com/influxdb3/enterprise/reference/processing-engine/).
- [InfluxDB 3 Enterprise — Process data](https://docs.influxdata.com/influxdb3/enterprise/get-started/process/).
