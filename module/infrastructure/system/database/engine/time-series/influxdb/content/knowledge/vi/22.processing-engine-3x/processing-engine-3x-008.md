# Kiểm thử plugin, quản lý thư viện và cố định phụ thuộc

## Mục tiêu: biến plugin Processing Engine thành một thành phần có thể kiểm chứng và tái lập

Plugin của InfluxDB 3 là mã Python chạy trong Processing Engine tích hợp bên trong server. Plugin có thể được gọi khi dữ liệu được flush vào WAL, theo lịch hoặc qua HTTP request. Vì plugin chạy ngay trong môi trường database, một thay đổi nhỏ về mã nguồn, thư viện hoặc phiên bản Python cũng có thể ảnh hưởng đến ingest, query, tài nguyên process node và các hệ thống bên ngoài mà plugin gọi tới.

Một plugin chỉ được coi là sẵn sàng triển khai khi nhóm vận hành trả lời được bốn câu hỏi:

1. **Mã nguồn đã được kiểm thử chưa?** Đã kiểm tra logic thuần, chữ ký hàm trigger, dữ liệu đầu vào, output và trường hợp lỗi chưa?
2. **Thư viện chạy ở đâu?** Các package đã được cài vào đúng Python virtual environment mà Processing Engine sử dụng chưa?
3. **Phiên bản có tái lập được không?** Cùng plugin source và dependency lock có tạo ra môi trường tương đương ở development, staging và production không?
4. **Cập nhật có kiểm soát không?** Có thể xác định plugin nào, package nào, version nào đang chạy và có thể quay lại bản đã kiểm chứng không?

Bài này thuộc chương **Processing Engine (3.x)** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Nội dung tập trung vào kiểm thử plugin, cài đặt/quản lý Python package và khóa phụ thuộc. Các ví dụ dùng InfluxDB 3 Core và Enterprise; những điểm chỉ có ở Enterprise hoặc phụ thuộc phiên bản được đánh dấu riêng.

Sau bài học, bạn có thể:

- Phân biệt unit test, server-side plugin test và integration test theo trigger type.
- Dùng `influxdb3 test wal_plugin` và `influxdb3 test schedule_plugin` đúng mục đích.
- Hiểu ranh giới side effect của plugin test: query vẫn truy cập server đích, write được trả về thay vì ghi vào database.
- Tách logic nghiệp vụ khỏi API runtime để dễ kiểm thử.
- Cài thư viện vào đúng embedded Python virtual environment.
- Dùng requirements file để pin package trực tiếp và phụ thuộc bắc cầu.
- Thiết lập package allowlist và hash mode trong Enterprise.
- Phân phối cùng một plugin/dependency set trên các process node.
- Phát hiện lỗi import, package install giả thành công, dependency conflict và plugin source drift.

## 1. Phạm vi runtime và các thành phần cần kiểm soát

### 1.1. Plugin không chạy bằng Python hệ thống

Processing Engine là Python VM nhúng trong InfluxDB 3. Khi server được cấu hình `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`, engine được khởi tạo và tạo Python virtual environment cho plugin:

```text
<PLUGIN_DIR>/
├── .venv/                 # Python virtual environment của Processing Engine
├── temperature_alert.py   # Plugin đơn file
└── scheduled_rollup/      # Ví dụ plugin nhiều file
    ├── __init__.py        # Entry point bắt buộc
    ├── transforms.py
    └── settings.py
```

Virtual environment mặc định nằm tại `<PLUGIN_DIR>/.venv`. Có thể thay vị trí bằng `--virtual-env-location` hoặc biến `VIRTUAL_ENV`. Python đi kèm InfluxDB 3 là runtime mà plugin phải tương thích.

Không cài package vào Python toàn hệ thống rồi giả định plugin sẽ import được. Ví dụ sau không cấu hình môi trường của Processing Engine:

```bash
python -m pip install pandas
```

Hãy dùng lệnh quản lý package của InfluxDB:

```bash
influxdb3 install package pandas
```

Nếu cần tạo một virtual environment tùy chỉnh, phải dùng Python interpreter được đóng gói cùng InfluxDB 3. Dùng system Python để tạo venv có thể dẫn đến lỗi runtime hoặc plugin import thất bại.

### 1.2. Plugin, trigger và package là ba thành phần riêng

| Thành phần | Nội dung cần quản lý |
|---|---|
| Plugin source | File `.py`, thư mục plugin nhiều file, helper module và mã phiên bản |
| Trigger | Database, trigger specification, arguments, trạng thái enable/disable, node placement và error behavior |
| Package environment | Python runtime, package trực tiếp, package bắc cầu, version và nguồn phân phối |

Sửa plugin source không nhất thiết thay đổi trigger configuration. Cập nhật package cũng không tự kiểm tra rằng mọi plugin còn import được. Vì vậy, phải kiểm thử cả ba thành phần trong cùng một release candidate.

### 1.3. Các trigger type ảnh hưởng cách kiểm thử

| Trigger type | Entry point | Khi chạy | Cách kiểm thử phù hợp |
|---|---|---|---|
| WAL rows (`table:` hoặc `all_tables`) | `process_writes(influxdb3_local, table_batches, args=None)` | Khi dữ liệu được flush vào WAL | Unit test logic + `influxdb3 test wal_plugin` |
| Scheduled (`every:` hoặc `cron:`) | `process_scheduled_call(influxdb3_local, call_time, args=None)` | Theo lịch | Unit test logic + `influxdb3 test schedule_plugin` |
| HTTP request (`request:`) | `process_request(influxdb3_local, query_parameters, request_headers, request_body, args=None)` | Khi endpoint `/api/v3/engine/<path>` nhận request | Unit test parser/handler + HTTP integration test trên staging |

WAL trigger thường được gọi khi server flush WAL, mặc định khoảng mỗi giây. Scheduled trigger dùng duration hoặc cron expression. HTTP request trigger tạo endpoint riêng. Không dùng cùng một bộ test input cho cả ba kiểu vì entry point và dữ liệu đầu vào khác nhau.

### 1.4. Core và Enterprise trong cluster

Core có thể chạy Processing Engine trên một node. Trong Enterprise cluster, nên cân nhắc một standalone process node để tách CPU/RAM của plugin khỏi ingest và query.

Một process node không lưu write và không phục vụ query trực tiếp; nó gọi query node và ingest node qua internode protocol. Package được cài vào node nhận lệnh. Nếu cluster có nhiều process node, phải triển khai cùng plugin source và dependency set lên từng node.

Standalone process node hỗ trợ WAL triggers đọc WAL từ các ingest node khác bắt đầu từ InfluxDB 3 Enterprise 3.12.0. Trước 3.12.0, trigger có thể được tạo nhưng WAL trigger trên standalone process node không chạy vì node không đọc được WAL của các node khác. Khi kiểm thử cluster, luôn xác minh version trước khi điều tra lỗi plugin.

## 2. Chiến lược kiểm thử theo nhiều lớp

### 2.1. Lớp 1 — Unit test logic thuần

Phần lớn logic nghiệp vụ không cần truy cập database:

- Chuyển đổi đơn vị đo.
- Phân loại ngưỡng cảnh báo.
- Kiểm tra dữ liệu thiếu hoặc sai kiểu.
- Tính toán rollup.
- Chuẩn hóa tên thiết bị.
- Tạo payload gửi webhook.
- Xác định chính sách retry hoặc deduplication.

Tách logic đó thành hàm Python thuần. Ví dụ:

```python
# transforms.py

def classify_temperature(value_c, threshold_c):
    if value_c is None:
        return "unknown"
    if float(value_c) >= float(threshold_c):
        return "high"
    return "normal"


def normalize_sensor_id(value):
    if value is None:
        raise ValueError("sensor_id is required")
    normalized = str(value).strip().lower()
    if not normalized:
        raise ValueError("sensor_id is empty")
    return normalized
```

Viết unit test cho các nhánh:

```python
# test_transforms.py

import unittest

from transforms import classify_temperature, normalize_sensor_id


class TemperatureTests(unittest.TestCase):
    def test_value_below_threshold(self):
        self.assertEqual(classify_temperature(72.0, 80.0), "normal")

    def test_value_at_threshold(self):
        self.assertEqual(classify_temperature(80.0, 80.0), "high")

    def test_missing_value(self):
        self.assertEqual(classify_temperature(None, 80.0), "unknown")


class SensorIdTests(unittest.TestCase):
    def test_normalizes_whitespace_and_case(self):
        self.assertEqual(normalize_sensor_id(" Sensor-A "), "sensor-a")

    def test_rejects_empty_value(self):
        with self.assertRaises(ValueError):
            normalize_sensor_id("  ")


if __name__ == "__main__":
    unittest.main()
```

Unit test có thể chạy bằng Python development environment thông thường vì chỉ kiểm tra hàm thuần. Không import hoặc khởi tạo `influxdb3_local` trong các test này; runtime sẽ inject đối tượng đó khi gọi plugin.

### 2.2. Lớp 2 — Kiểm thử chữ ký và adapter của Processing Engine

Entry point phải có chữ ký tương thích trigger. Đặt phần gọi API runtime ở lớp adapter mỏng:

Trigger arguments được truyền dưới dạng mapping chuỗi sang chuỗi; hãy parse kiểu dữ liệu tại entry point và kiểm tra lỗi trước khi xử lý batch.

```python
# temperature_alert.py

from transforms import classify_temperature, normalize_sensor_id


def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "80"))

    for table_batch in table_batches:
        table_name = table_batch["table_name"]

        for row in table_batch["rows"]:
            sensor_raw = row.get("sensor_id")
            value_c = row.get("temperature_c")
            if sensor_raw is None or value_c is None:
                influxdb3_local.warn(
                    f"Skip incomplete row from table {table_name}"
                )
                continue

            sensor_id = normalize_sensor_id(sensor_raw)
            severity = classify_temperature(value_c, threshold)

            if severity != "high":
                continue

            line = LineBuilder("temperature_alerts")
            line.tag("sensor_id", sensor_id)
            line.tag("source_table", table_name)
            line.float64_field("temperature_c", float(value_c))
            line.string_field("severity", severity)
            influxdb3_local.write(line)

            influxdb3_local.info(
                f"High temperature detected for sensor {sensor_id}"
            )
```

`LineBuilder` được runtime cung cấp trong plugin; không cần import từ một module Python. `influxdb3_local` cũng là đối tượng runtime được truyền vào entry point, không phải package mà developer tự cài.

Adapter này cần được kiểm thử với các trường hợp:

- Một batch có nhiều row.
- Nhiều table batch trong cùng một lần gọi.
- Field không tồn tại hoặc có giá trị null.
- Giá trị số không hợp lệ.
- Trigger arguments thiếu hoặc sai kiểu.
- Một batch rỗng.
- Nhiều lần nhận cùng dữ liệu.

Nếu plugin ghi dữ liệu dẫn xuất trở lại chính bảng đang kích hoạt `all_tables`, cần có quy tắc loại bảng đích hoặc nhận diện nguồn để tránh vòng lặp tự kích hoạt. Có thể dùng trigger theo `table:<TABLE_NAME>` để thu hẹp phạm vi nếu chỉ cần một bảng nguồn.

### 2.3. Lớp 3 — Server-side plugin test

InfluxDB 3 cung cấp các lệnh `influxdb3 test` để chạy plugin trong môi trường Processing Engine mà không tạo trigger thật:

- `influxdb3 test wal_plugin`: mô phỏng input line protocol cho `process_writes`.
- `influxdb3 test schedule_plugin`: mô phỏng scheduled call cho `process_scheduled_call`.

Trong plugin test:

- Query mà plugin thực hiện vẫn chạy trên server được chỉ định bởi `--host`.
- Write mà plugin yêu cầu không được ghi vào database; kết quả write được trả về cho caller để xem.
- Có thể truyền input arguments để mô phỏng cấu hình trigger.
- Có thể sửa file plugin và chạy lại test để lặp nhanh.

Đây là môi trường tốt để kiểm tra output và lỗi runtime, nhưng không phải sandbox hoàn toàn: query vẫn đọc dữ liệu thật trên server đích và các lời gọi HTTP/SDK tới hệ thống ngoài vẫn có thể tạo side effect nếu plugin tự thực hiện chúng.

Trong production, `influxdb3_local.write()` xếp write vào hàng đợi và flush khi plugin kết thúc; `write_sync()` ghi đồng bộ trong lúc plugin đang chạy. Dùng plugin test để kiểm tra line output, rồi integration test để xác nhận dữ liệu thực sự được ghi vào database.

### 2.4. Lớp 4 — Integration test cho request trigger

Tài liệu CLI hiện hành cung cấp test subcommand cho WAL và scheduled plugin. Với HTTP request plugin, hãy kiểm thử handler thuần bằng unit test, sau đó gọi endpoint thực trong một InfluxDB 3 staging instance hoặc database thử nghiệm.

Ví dụ trigger request:

```bash
influxdb3 create trigger \
  --database plugin_test \
  --path webhook_handler.py \
  --trigger-spec "request:temperature-check" \
  temperature_check
```

Gọi endpoint:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/engine/temperature-check" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"sensor_id":"sensor-01","temperature_c":86.2}'
```

Endpoint request trigger có thể ghi dữ liệu hoặc gọi dịch vụ ngoài theo logic plugin. Chỉ thực hiện integration test trên staging hoặc với dịch vụ giả lập; không gửi payload thử vào endpoint production nếu chưa đánh giá side effect.

## 3. Dùng `influxdb3 test wal_plugin`

### 3.1. Chuẩn bị

Đảm bảo:

- Processing Engine đã được bật bằng `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`.
- Plugin file nằm trong plugin directory mà server sử dụng.
- Database thử nghiệm tồn tại.
- Nếu plugin query một bảng, bảng và dữ liệu test cần thiết đã có.
- Token có quyền cần thiết để truy vấn database test.

Với `wal_plugin`, cung cấp tên file plugin trong plugin directory. Không truyền path tuyệt đối tùy ý thay cho tên plugin nếu CLI version yêu cầu filename.

### 3.2. Test bằng line protocol inline

Ví dụ kiểm tra plugin cảnh báo nhiệt độ:

```bash
influxdb3 test wal_plugin \
  --host http://localhost:8181 \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --lp 'environment,sensor_id=sensor-01 temperature_c=86.2' \
  --input-arguments 'threshold_c=80' \
  temperature_alert.py
```

Kết quả cần xem:

- Plugin có được nạp và gọi đúng entry point không?
- Input row có đúng tên cột và kiểu dữ liệu không?
- Trigger arguments có được đọc đúng không?
- Có lỗi import hoặc exception không?
- Write output có measurement/tag/field đúng không?
- Query result có đúng với dữ liệu trên server test không?

### 3.3. Test bằng file line protocol

Khi cần nhiều trường hợp input, lưu chúng trong file:

```text
environment,sensor_id=sensor-01 temperature_c=72.5
environment,sensor_id=sensor-02 temperature_c=86.2
environment,sensor_id=sensor-03 temperature_c=80.0
```

Chạy:

```bash
influxdb3 test wal_plugin \
  --host http://localhost:8181 \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --file ./fixtures/temperature-input.lp \
  --input-arguments 'threshold_c=80' \
  temperature_alert.py
```

Một file fixture nên có các nhóm:

| Nhóm | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Dưới ngưỡng | 72.5°C | Không tạo cảnh báo |
| Đúng ngưỡng | 80.0°C | Tạo cảnh báo nếu rule dùng `>=` |
| Trên ngưỡng | 86.2°C | Tạo cảnh báo |
| Sensor khác | sensor-02 | Giữ đúng tag sensor |
| Field thiếu | Không có `temperature_c` | Bỏ qua hoặc ghi log theo policy |
| Kiểu dữ liệu sai | Giá trị không chuyển được sang số | Lỗi có kiểm soát, không crash toàn batch nếu thiết kế yêu cầu |

### 3.4. Test nhiều trigger arguments

Không hard-code threshold trong source nếu cùng plugin cần chạy ở nhiều môi trường. Truyền ngưỡng bằng trigger arguments:

```bash
influxdb3 test wal_plugin \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --lp 'environment,sensor_id=sensor-01 temperature_c=86.2' \
  --input-arguments 'threshold_c=85,alert_level=critical' \
  temperature_alert.py
```

Test thêm các giá trị:

- Không truyền argument.
- Giá trị rỗng.
- Giá trị không phải số.
- Giá trị biên đúng bằng threshold.
- Threshold âm hoặc quá lớn nếu domain cho phép.

Plugin cần có default rõ ràng và trả lỗi dễ hiểu nếu argument không hợp lệ.

### 3.5. Giới hạn an toàn của WAL plugin test

WAL plugin test không ghi write output vào database. Tuy nhiên:

- `influxdb3_local.query()` vẫn truy vấn server thật mà CLI kết nối.
- Nếu plugin gọi `requests.post()` hoặc SDK bên ngoài, request vẫn có thể được gửi thật.
- Nếu plugin đọc cache/state dùng chung, cần tránh dùng key production.
- Nếu plugin phụ thuộc vào dữ liệu có sẵn, database test phải có fixture phù hợp.

Do đó, dùng host staging, database test, token giới hạn quyền và endpoint giả lập cho các tích hợp ngoài.

## 4. Dùng `influxdb3 test schedule_plugin`

### 4.1. Kiểm thử scheduled entry point

Scheduled plugin dùng chữ ký:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    args = args or {}
    window = args.get("window", "15m")
    influxdb3_local.info(
        f"Scheduled run at {call_time}; window={window}"
    )
```

Lệnh test:

```bash
influxdb3 test schedule_plugin \
  --host http://localhost:8181 \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --input-arguments 'window=15m' \
  --schedule "0 0 * * * ?" \
  ./plugins/scheduled_rollup.py
```

Tùy chọn `--schedule` dùng Quartz cron expression sáu trường, khác với cron Unix năm trường thường gặp. Ví dụ `0 0 * * * ?` mô phỏng thời điểm đầu mỗi giờ. CLI có lịch mặc định nếu không truyền `--schedule`.

### 4.2. Kiểm thử logic theo thời gian

Scheduled plugin thường có các lỗi liên quan time boundary:

- Hai cửa sổ liên tiếp có bị overlap hoặc bỏ sót điểm ở ranh giới không?
- Time zone của cron có đúng với kỳ vọng không?
- `call_time` được dùng làm mốc xử lý hay plugin gọi `now()` trực tiếp?
- Retry sau restart có tạo rollup trùng không?
- Cửa sổ hiện tại đã hoàn tất dữ liệu hay còn ingest trễ?

Nên tách hàm tính khoảng thời gian khỏi entry point:

```python
def window_bounds(call_time, window_seconds):
    end_time = call_time
    start_time = end_time - window_seconds
    return start_time, end_time
```

Dùng `call_time` do runtime truyền vào thay vì gọi trực tiếp đồng hồ hệ thống ở nhiều vị trí; điều này giúp unit test kiểm soát được mốc thời gian và tránh kết quả thay đổi giữa các lần chạy.

## 5. Kiểm thử request trigger và tích hợp ngoài

### 5.1. Tách parser khỏi phần giao tiếp HTTP

Request plugin nhận query parameters, headers, request body và trigger arguments. Tách việc parse/validate JSON thành hàm thuần:

```python
import json


def parse_temperature_request(request_body):
    if not request_body:
        raise ValueError("request body is required")

    payload = json.loads(request_body)
    sensor_id = str(payload["sensor_id"]).strip().lower()
    temperature_c = float(payload["temperature_c"])

    if not sensor_id:
        raise ValueError("sensor_id is required")

    return sensor_id, temperature_c
```

Unit test parser với JSON hợp lệ, thiếu key, sai kiểu, body rỗng và JSON malformed. Không cần gọi InfluxDB để kiểm tra những trường hợp này.

`query_parameters` và `request_headers` cung cấp thông tin của request; `request_body` chứa nội dung gửi lên để plugin parse theo content type mà endpoint nhận được.

Entry point có thể dùng parser rồi trả response JSON:

```python
def process_request(
    influxdb3_local,
    query_parameters,
    request_headers,
    request_body,
    args=None,
):
    sensor_id, temperature_c = parse_temperature_request(request_body)
    line = LineBuilder("request_temperature_events")
    line.tag("sensor_id", sensor_id)
    line.float64_field("temperature_c", temperature_c)
    influxdb3_local.write(line)

    return {
        "status": "accepted",
        "sensor_id": sensor_id,
        "temperature_c": temperature_c,
    }
```

Giá trị trả về được tự động chuyển thành JSON response. Kiểm tra riêng cả response lẫn write output; hai việc này là hai kết quả khác nhau của handler.

### 5.2. Integration test qua HTTP endpoint

Tạo request trigger trên staging với `request:<REQUEST_PATH>`, sau đó gửi GET/POST tới:

```text
/api/v3/engine/<REQUEST_PATH>
```

Kiểm tra:

- HTTP status và JSON response.
- Header authentication và content type.
- Request body lớn, thiếu field và dữ liệu không hợp lệ.
- Timeout khi gọi dịch vụ ngoài.
- Hành vi khi endpoint bên ngoài trả 429/5xx.
- Idempotency nếu caller gửi lại cùng request.

Nếu plugin gọi webhook hoặc gửi cảnh báo, trỏ tới mock server hoặc sandbox endpoint. Một request test không tự động bị chặn side effect như write output trong `influxdb3 test wal_plugin`.

Trong Enterprise cluster, request endpoint được phục vụ bởi process node. Gửi request tới process node đã nhận trigger; query node hoặc ingest node khác có thể trả HTTP 404/405 cho path đó.

### 5.3. Không nhầm test CLI với trigger đang chạy

`influxdb3 test` chạy plugin để kiểm tra hành vi mà không tạo trigger đã đăng ký. Khi tạo trigger thật, trigger configuration, schedule, retry, node placement và quyền truy cập mới tham gia. Sau server-side test vẫn cần một staging integration test với trigger thực trước khi enable ở production.

## 6. Kiểm thử plugin nhiều file

### 6.1. Cấu trúc plugin

Plugin nhiều file cần `__init__.py` làm entry point:

```text
temperature_alert/
├── __init__.py
├── rules.py
└── formatting.py
```

Ví dụ:

```python
# temperature_alert/rules.py

def is_over_limit(value, limit):
    return value is not None and float(value) >= float(limit)
```

```python
# temperature_alert/formatting.py

def normalize_sensor_id(value):
    return str(value).strip().lower()
```

```python
# temperature_alert/__init__.py

from .rules import is_over_limit
from .formatting import normalize_sensor_id


def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    limit = float(args.get("limit", "80"))

    for table_batch in table_batches:
        for row in table_batch["rows"]:
            value = row.get("temperature_c")
            if not is_over_limit(value, limit):
                continue

            sensor_id = normalize_sensor_id(row["sensor_id"])
            line = LineBuilder("temperature_alerts")
            line.tag("sensor_id", sensor_id)
            line.float64_field("temperature_c", float(value))
            influxdb3_local.write(line)
```

### 6.2. Test import graph

Kiểm thử riêng:

- `__init__.py` import được tất cả helper.
- Không có import vòng tròn.
- Tên file/module không trùng package chuẩn Python.
- Không phụ thuộc current working directory.
- Không dùng đường dẫn tuyệt đối tới file trên máy developer.
- Không giả định package cài ở system Python có sẵn trong `.venv` của Processing Engine.

Với plugin nhiều file, upload cả thư mục plugin; chỉ upload một file entry point sẽ thiếu helper modules nếu chúng chưa tồn tại trên server.

Khi phát triển từ máy local, có thể upload toàn bộ thư mục cùng lúc:

```bash
influxdb3 create trigger \
  --trigger-spec "table:environment" \
  --path ./plugins/temperature_alert \
  --upload \
  --database plugin_test \
  temperature_alert
```

Flag `--upload` yêu cầu admin token và dùng cho workflow phát triển/CI. Trong production, có thể pre-deploy thư mục plugin vào plugin directory bằng cơ chế phát hành file có kiểm soát.

### 6.3. Remote plugin và giới hạn phiên bản

Plugin dùng prefix `gh:` được tải từ `--plugin-repo`. Mặc định repository chính thức trỏ tới nhánh `main`; nguồn này có thể thay đổi theo thời gian.

- InfluxDB fetch remote plugin khi tạo trigger để validate và khi trigger bắt đầu, ví dụ lúc server khởi động hoặc trigger được enable lại.
- Thay đổi file remote không tự động làm trigger đang chạy reload code.
- Từ InfluxDB 3.12.3, có thể dùng `influxdb3 update trigger --path` với `gh:` path để fetch lại source.
- Ở phiên bản trước, cần disable rồi enable trigger để fetch lại source.
- Prefix `gh:` chỉ hỗ trợ plugin đơn file; plugin nhiều file phải upload local.

Trong Enterprise, `--plugin-dir-only` có thể giới hạn server chỉ chấp nhận plugin đã có sẵn trong plugin directory, chặn cài plugin từ nguồn khác. Đây là kiểm soát nguồn plugin; nó khác với `--plugin-package-allowlist`, vốn kiểm soát Python package.

Để release có thể tái lập, tránh trỏ production vào `main` hoặc URL mutable. Dùng local artifact đã version hóa hoặc custom repository chứa đường dẫn bất biến theo release, ví dụ:

```text
https://plugins.example.internal/releases/temperature-alert/1.4.2/temperature_alert.py
```

Ghi lại URL/source revision cùng checksum của plugin trong manifest release.

## 7. Quản lý thư viện Python

### 7.1. Cài package bằng CLI

`influxdb3 install package` cài package vào Processing Engine virtual environment trên node nhận request:

```bash
influxdb3 install package \
  --host http://localhost:8181 \
  --token "$ADMIN_TOKEN" \
  requests pandas
```

Trong Docker:

```bash
docker exec -it influxdb3 \
  influxdb3 install package requests pandas
```

Lệnh cài package cần quyền quản trị. Package được cài vào môi trường plugin, không phải Python toàn hệ thống. API tương ứng là:

```http
POST /api/v3/configure/plugin_environment/install_packages
Content-Type: application/json
Authorization: Bearer <ADMIN_TOKEN>

{
  "packages": ["requests", "pandas", "numpy"]
}
```

API cài package là synchronous: request chờ cho đến khi quá trình cài hoàn tất hoặc trả lỗi.

### 7.2. Cài từ requirements file

Đối với plugin có nhiều dependency, quản lý một file requirements thay vì cài thủ công từng package:

```text
# requirements.txt — ví dụ minh họa; thay bằng các version đã kiểm thử
requests==2.32.4
pandas==2.2.3
```

Cài đặt:

```bash
influxdb3 install package \
  --host http://localhost:8181 \
  --token "$ADMIN_TOKEN" \
  --requirements ./requirements.txt
```

Các package trong ví dụ chỉ là dependency trực tiếp. Một môi trường production cần khóa cả dependency bắc cầu mà resolver cài kèm, không chỉ hai dòng package trực tiếp.

### 7.3. Chọn package tối thiểu

Mỗi dependency làm tăng:

- Thời gian cài và khởi động môi trường.
- Kích thước virtual environment.
- Số package cần theo dõi CVE và cập nhật.
- Nguy cơ conflict về version hoặc binary wheel.
- Số node phải được cập nhật đồng bộ.

Ưu tiên standard library khi đủ dùng. Chỉ thêm `pandas`, `numpy`, HTTP client hoặc thư viện forecasting khi plugin thật sự cần chúng. Tránh cài package tiện ích chỉ để dùng một hàm có thể viết bằng Python chuẩn.

### 7.4. Chọn package có wheel tương thích

Processing Engine dùng Python đi kèm InfluxDB 3. Package có native extension cần wheel tương thích với:

- Python version và ABI mà bản InfluxDB đóng gói.
- Hệ điều hành và kiến trúc CPU của node.
- libc/runtime mà image hoặc host đang sử dụng.

Một package cài thành công trên laptop Windows không chứng minh nó cài được trong container Linux production. Hãy cài và test trên đúng loại image/OS/architecture sẽ triển khai.

### 7.5. Package manager phụ thuộc phiên bản

| Môi trường | Hành vi được tài liệu hiện hành mô tả |
|---|---|
| InfluxDB 3 Core | Mặc định `discover` tự phát hiện `uv` hoặc `pip`; có thể chọn `uv`, `pip` hoặc `disabled` theo phiên bản và cấu hình |
| Enterprise trước 3.10 | Package manager có thể được chọn theo cấu hình phiên bản |
| Enterprise 3.10 trở lên | `--package-manager` đã deprecated; Python và `pip` được bundle, `pip` luôn được dùng; `disabled` vẫn chặn cài package để tương thích |

Do package manager thay đổi theo edition/version, không sao chép flag từ một server khác mà không kiểm tra đúng release. Trên Enterprise 3.10+, loại bỏ cấu hình `--package-manager uv` cũ và dùng cơ chế package management được release hỗ trợ.

### 7.6. Xác nhận package thực sự import được

Không coi lệnh cài package thành công là bằng chứng duy nhất. Package có thể được tải nhưng import vẫn thất bại do thiếu dependency bắc cầu, wheel không tương thích ABI/OS hoặc xung đột version. Sau khi cài, chạy plugin test có import package đó:

```python
def process_scheduled_call(influxdb3_local, call_time, args=None):
    import pandas
    influxdb3_local.info(
        f"pandas version: {pandas.__version__}"
    )
```

Chạy `influxdb3 test schedule_plugin` với plugin này để xác nhận import và version. Enterprise release notes ghi nhận việc sửa lỗi báo thành công khi pip install thất bại; vẫn nên xác minh import vì môi trường có thể thiếu wheel hoặc phụ thuộc hệ điều hành.

## 8. Cố định phụ thuộc để tái lập môi trường

### 8.1. Pin version trực tiếp

Không dùng dependency không có version trong production manifest:

```text
# Không cố định — có thể nhận phiên bản khác ở lần cài sau
requests
pandas

# Cố định phiên bản trực tiếp
requests==2.32.4
pandas==2.2.3
```

Pin version ngăn package trực tiếp tự nâng lên phiên bản mới khi môi trường được dựng lại. Tuy nhiên, chỉ pin package trực tiếp chưa khóa toàn bộ dependency graph.

### 8.2. Khóa cả dependency bắc cầu

Ví dụ `pandas` có thể kéo theo package khác. Nếu các dependency bắc cầu không được pin, hai lần cài ở hai thời điểm có thể tạo ra graph khác nhau dù file requirements trực tiếp không đổi.

Một lock manifest đầy đủ cần ghi:

- Tên package chuẩn hóa.
- Version chính xác.
- Mọi dependency bắc cầu.
- Python runtime version.
- OS/architecture hoặc platform marker liên quan.
- Package index hoặc wheelhouse được phép dùng.
- Hash của artifact nếu yêu cầu kiểm soát supply chain nghiêm ngặt.

Không lấy một lockfile tạo trên Python/OS khác rồi mặc định nó tương thích với Python runtime được bundle trong InfluxDB.

### 8.3. Dùng Enterprise package allowlist

InfluxDB 3 Enterprise hỗ trợ `--plugin-package-allowlist` để giới hạn những package mà lệnh `influxdb3 install package` hoặc package install API được phép thêm vào plugin environment.

Ví dụ file allowlist ở chế độ version-range:

```text
--index-url https://pypi.org/simple
requests==2.32.4
urllib3==2.5.0
certifi==2025.11.12
charset-normalizer==3.4.4
idna==3.11
```

Các version trên chỉ minh họa cách ghi. File thực tế phải chứa đúng package graph đã kiểm thử, gồm cả dependency bắc cầu.

Khởi động server với allowlist:

```bash
influxdb3 serve \
  --node-id process-01 \
  --object-store s3 \
  --plugin-dir /var/lib/influxdb3/plugins \
  --plugin-package-allowlist /etc/influxdb3/plugin-packages.txt
```

Allowlist không tự cài package; nó giới hạn package mà install request có thể thêm. Cần phân phối file allowlist tới mọi node chạy Processing Engine.

Quy tắc của allowlist:

- Phải chỉ rõ nguồn package bằng `--index-url`, hoặc `--no-index` cùng `--find-links`.
- Mỗi entry có thể là package name với version range; tên package trần cho phép mọi version.
- File không được dùng `-r`, `-c`, `-e`, URL hoặc path trong entry.
- Server kiểm tra cả dependency được package yêu cầu kéo vào.
- Mỗi process node đọc bản sao allowlist một lần khi startup; sửa file phải restart node để áp dụng.
- Tài liệu hiện hành yêu cầu pip trong virtual environment có version tối thiểu 26.1 cho chế độ allowlist.
- Không kết hợp allowlist với `--package-manager disabled` hoặc `--disable-package-management`; node sẽ không khởi động.

### 8.4. Hash mode cho dependency graph

Khi file allowlist có `--require-hashes` hoặc một entry có `--hash`, server chuyển sang hash mode. Khi đó:

- Mọi entry phải có dạng `name==version`.
- Mỗi package phải có ít nhất một hash.
- Phải liệt kê mọi package mà install có thể kéo vào, kể cả dependency bắc cầu.

Mẫu cấu trúc:

```text
--index-url https://pypi.org/simple
--require-hashes
package-a==1.4.2 --hash=sha256:<APPROVED_ARTIFACT_HASH>
dependency-b==3.8.1 --hash=sha256:<APPROVED_ARTIFACT_HASH>
dependency-c==0.9.0 --hash=sha256:<APPROVED_ARTIFACT_HASH>
```

Thay các placeholder bằng hash lấy từ artifact đã duyệt. Không chép hash ví dụ từ tài liệu hoặc tự tạo hash giả. Hash mode phù hợp môi trường cần xác minh artifact chính xác được cài.

### 8.5. Lỗi thường gặp với allowlist

| HTTP status | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `400 Bad Request` | Request chứa URL, path hoặc pip option không được cho phép | Dùng package name và version specifier hợp lệ trong file allowlist |
| `403 Forbidden` | Package/version hoặc dependency không nằm trong allowlist | Bổ sung dependency đã duyệt, phân phối allowlist mới và restart node |
| `409 Conflict` | Install request sẽ thay thế package đã cài | Uninstall package trước rồi cài lại theo quy trình |
| `500 Internal Server Error` | Resolver không tìm được package/version trong các giới hạn allowlist | Đọc pip output, kiểm tra version range, index và dependency graph |

Allowlist không giới hạn uninstall. Khi cần đổi package đã cài, phải gỡ package rồi cài lại theo version mới.

### 8.6. Gỡ hoặc nâng cấp package

Trong InfluxDB 3 Enterprise 3.12.3 trở lên, có lệnh:

```bash
influxdb3 uninstall package \
  --host http://localhost:8181 \
  --token "$ADMIN_TOKEN" \
  pandas
```

Lệnh này:

- Chỉ cần tên package; version specifier bị bỏ qua.
- Bỏ qua package chưa cài.
- Không tự gỡ các dependency bắc cầu của package.
- Không cho gỡ `pip`, `setuptools` hoặc `wheel`.
- Yêu cầu admin token.

Để thay version package trong Enterprise, uninstall package rồi install lại từ lock/allowlist đã duyệt. Sau đó chạy lại plugin test cho mọi plugin sử dụng package đó.

## 9. Quản lý dependency trên cluster nhiều process node

### 9.1. Package cài trên node nhận request

Trong Enterprise cluster, lệnh `influxdb3 install package` cài vào virtual environment của node nhận request. Package không tự đồng bộ sang mọi process node khác.

Nếu có hai process node:

```text
process-01: pandas 2.2.3, requests 2.32.4
process-02: pandas 2.2.3, requests 2.32.4
```

Cả hai node phải có cùng dependency graph và plugin source. Nếu chỉ cài trên `process-01`, trigger chạy ở `process-02` có thể lỗi `ModuleNotFoundError` hoặc khác hành vi do version không đồng nhất.

### 9.2. Triển khai theo manifest chung

Quy trình đề xuất:

1. Lưu plugin source theo release ID.
2. Lưu requirements/lock file cùng release.
3. Lưu allowlist hoặc hash manifest nếu dùng Enterprise policy.
4. Cài package trên từng process node.
5. Kiểm tra import/version trên từng node bằng plugin test.
6. Copy/upload đúng plugin source lên từng node.
7. Tạo hoặc cập nhật trigger theo node placement đã định.
8. Chỉ enable trigger sau khi toàn bộ node đã đạt cùng manifest.

Mặc định `--node-spec all` chọn mọi process node. Nếu có nhiều process node, WAL và scheduled trigger có thể chạy nhiều hơn một lần cho cùng event. Khi chỉ cần một lần xử lý, chỉ định node bằng `--node-spec nodes:<PROCESS_NODE_ID>`; nếu cần chạy phân tán, thiết kế plugin idempotent và dùng khóa deduplication ổn định.

Trigger có thể dùng error behavior `log`, `retry` hoặc `disable`. `retry` thử chạy lại ngay sau lỗi; số lần thử mặc định tối đa là 5. External API, write dẫn xuất và thao tác gửi thông báo cần idempotency key để lần chạy retry hoặc phục hồi không tạo side effect trùng.

Trong cluster, `--trigger-work-silence-timeout` mặc định là 60 giây. Nếu node không báo tiến độ trong khoảng này, công việc có thể được node khác nhận lại; vì vậy một plugin có side effect ngoài InfluxDB phải chịu được lần thực thi lặp. Giữ giá trị timeout nhất quán giữa các process node và chỉ giảm sau khi đã đo thời gian xử lý thực tế.

### 9.3. Version trước 3.12.0

Với Enterprise standalone process node, WAL trigger cần khả năng đọc WAL của ingest node khác. Tài liệu quy định tính năng này bắt đầu từ 3.12.0. Nếu chạy phiên bản cũ hơn, có thể thấy trigger được chấp nhận nhưng log báo `Ingest mode not configured; processing engine will not run wal flush triggers`. Không khắc phục lỗi này bằng cách cài thêm Python package; cần nâng lên version hỗ trợ hoặc dùng kiến trúc process phù hợp.

## 10. Cố định plugin source và cấu hình trigger

### 10.1. Release manifest

Mỗi lần phát hành plugin nên có manifest:

```yaml
release: temperature-alert-1.4.2
influxdb:
  edition: enterprise
  minimum_version: 3.12.3
plugin:
  name: temperature_alert
  source: releases/temperature-alert/1.4.2/
  entrypoint: __init__.py
  trigger_type: wal
dependencies:
  requirements_file: requirements.txt
  lock_file: requirements.lock
  python_runtime: bundled-with-influxdb3
tests:
  unit: passed
  wal_plugin: passed
  staging_trigger: passed
```

Đây là mẫu manifest quản lý trong repository của tổ chức, không phải file cấu hình InfluxDB bắt buộc.

### 10.2. Ghi nhận trigger arguments

Trigger arguments có thể thay đổi hành vi mà không sửa plugin source. Để test/release tái lập, ghi lại:

- Database.
- Trigger specification.
- Plugin path và source version.
- Trigger arguments.
- Error behavior và retry settings.
- Node placement.
- Thời điểm enable.

Không chỉ ghi “plugin version 1.4.2” nếu cùng version đó có thể chạy với hai cấu hình threshold khác nhau.

### 10.3. Update plugin không nhất thiết tạo trigger mới

Với plugin local, có thể dùng `influxdb3 update trigger` để thay plugin file đang được trigger tham chiếu và giữ cấu hình trigger. Upload file mới không tự cập nhật trigger đang dùng `gh:` path. Với remote plugin, phải refresh path theo đúng phiên bản InfluxDB.

Trước khi update:

- Test source mới trên staging.
- Xác minh package lock tương thích.
- Lưu source cũ và manifest hiện hành.
- Xác nhận cách rollback nếu plugin mới import lỗi.
- Thực hiện update trong cửa sổ thay đổi đã định.

### 10.4. Tránh source drift

Không dùng một URL mutable như `main/latest` cho production nếu cần tái lập. Nếu dùng custom plugin repository, tạo đường dẫn theo release version và không ghi đè artifact đã phát hành. Nếu plugin được upload local, lưu checksum của file hoặc archive đã upload.

Với plugin nhiều file, checksum cần bao phủ toàn bộ thư mục release, không chỉ `__init__.py`.

## 11. Quy trình CI/CD tham khảo

Một pipeline có thể triển khai theo các stage:

```mermaid
flowchart TD
    A["Commit plugin source + dependency manifest"] --> B["Lint và kiểm tra cú pháp"]
    B --> C["Unit tests cho logic thuần"]
    C --> D["Resolve và khóa dependency graph"]
    D --> E["Build release artifact"]
    E --> F["Cài vào InfluxDB staging process node"]
    F --> G["Test WAL / schedule plugin"]
    G --> H["HTTP integration test nếu có request trigger"]
    H --> I["Kiểm tra logs, output và import package"]
    I --> J["Đóng gói manifest + checksum"]
    J --> K["Deploy source và dependencies lên process nodes"]
    K --> L["Smoke test và enable trigger"]
```

### 11.1. Gate trước staging

- Python syntax/import check.
- Unit test toàn bộ logic thuần.
- Kiểm tra format và schema input.
- Kiểm tra package lock không có version range mở nếu mục tiêu là reproducibility.
- Scan dependency theo quy trình security của tổ chức.
- Kiểm tra không commit token, mật khẩu hoặc private key.

### 11.2. Gate tại staging

- Cài dependency vào đúng Processing Engine venv.
- Xác nhận package import được trong plugin runtime.
- Chạy WAL plugin test với fixture đại diện.
- Chạy schedule plugin test với cron/time boundary.
- Chạy HTTP request test với sandbox endpoint.
- Xác nhận write output và query result.
- Kiểm tra log không có exception hoặc import warning.
- Thử một lần plugin restart để xác minh dependency vẫn tồn tại sau restart.

### 11.3. Gate production

- Cùng InfluxDB version/edition và cùng OS/architecture với staging.
- Cùng plugin source checksum.
- Cùng dependency lock/allowlist.
- Cùng trigger arguments đã được phê duyệt.
- Mỗi process node đã cài đúng package graph.
- Có release manifest và rollback artifact.
- Có người chịu trách nhiệm theo dõi log sau enable.

## 12. Quan sát plugin và chẩn đoán dependency

### 12.1. Kiểm tra plugin files

Query system table trong database `_internal`:

```sql
SELECT *
FROM system.plugin_files
ORDER BY plugin_name;
```

Chạy truy vấn trong database `_internal`, ví dụ:

```bash
influxdb3 query \
  --database _internal \
  "SELECT * FROM system.plugin_files ORDER BY plugin_name" \
  --token "$ADMIN_TOKEN"
```

`system.plugin_files` cung cấp thông tin file như tên plugin, tên file, đường dẫn, kích thước và thời điểm sửa đổi. Bảng này giúp phát hiện source file cũ hoặc file không đúng release.

Một số release có lỗi khiến truy vấn `system.plugin_files` tại process node trả lỗi table không tồn tại. Khi gặp trường hợp này, kiểm tra trực tiếp plugin directory trên node đó; đừng kết luận plugin đã bị xóa chỉ từ kết quả system table rỗng.

### 12.2. Kiểm tra log Processing Engine

Plugin có thể ghi `info`, `warn`, `error` thông qua `influxdb3_local`. Log được ghi vào system data của Processing Engine.

Ví dụ:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

Logs được ghi vào database của trigger và cũng được tổng hợp trong `_internal`. Dùng query sau để xem log của mọi trigger:

```bash
influxdb3 query \
  --database _internal \
  "SELECT *
   FROM system.processing_engine_logs
   ORDER BY time DESC
   LIMIT 50" \
  --token "$ADMIN_TOKEN"
```

Ở các bản cũ, tên cột thời gian có thể xuất hiện là `event_time`; các bản mới dùng `time`. Khi điều tra lỗi, đối chiếu timestamp, trigger name, node ID và message với release manifest. Đừng chỉ nhìn log tổng quát của server nếu cluster có nhiều process node.

### 12.3. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `ModuleNotFoundError` | Package chưa cài vào plugin venv hoặc cài trên node khác | Cài trên đúng process node và test import |
| Import hoạt động ở laptop nhưng lỗi trên server | Dùng system Python hoặc wheel không tương thích runtime/OS | Dùng Python bundled và test trên cùng image/architecture |
| Install trả thành công nhưng import lỗi | Core 3.12 có thể báo thành công khi pip install thất bại | Chạy plugin test có import package và đọc server log |
| Package version khác giữa process nodes | Chỉ cài package lên một node | Triển khai lock file lên tất cả process nodes |
| `403 Forbidden` khi install | Package manager bị disable hoặc allowlist từ chối package/version | Kiểm tra security setting và allowlist |
| `409 Conflict` với allowlist | Install sẽ thay thế package đã cài | Uninstall package rồi cài lại version được duyệt |
| `500` khi install qua allowlist | Resolver không tìm được version/dependency trong phạm vi cho phép | Kiểm tra index, version range và transitive dependencies |
| Process node không start | Allowlist không parse được, thiếu pip phù hợp hoặc cấu hình mâu thuẫn | Kiểm tra file allowlist, pip version và startup log |
| WAL trigger không chạy trên process node | Enterprise trước 3.12.0 không đọc WAL node khác | Xác minh version và kiến trúc node |
| Plugin file update nhưng code cũ vẫn chạy | Remote `gh:` plugin chưa refresh hoặc trigger chưa restart | Dùng update trigger path từ 3.12.3 hoặc disable/enable ở bản cũ |
| Plugin nhiều file thiếu module | Chỉ upload entrypoint, thiếu thư mục helper | Upload toàn bộ plugin directory có `__init__.py` |
| Schedule test pass nhưng production không chạy | Trigger chưa enable, cron khác, node placement sai hoặc quyền thiếu | Kiểm tra trigger config, trạng thái và node |
| Request test ghi dữ liệu ngoài ý muốn | Test gọi endpoint thật và plugin có side effect | Dùng staging database và sandbox service |
| Trigger retry tạo output trùng | Plugin không idempotent hoặc không có dedup key | Thiết kế idempotency key và test retry |
| Plugin không thấy thay đổi package sau restart | Dependency cài nhầm venv hoặc manifest không được áp dụng | Xác minh `PLUGIN_DIR`, venv location và install node |

## 13. Bài thực hành và đáp án

### Bài A — Phân biệt test an toàn

Một WAL plugin gọi `influxdb3_local.query()` rồi `influxdb3_local.write()`. Khi chạy `influxdb3 test wal_plugin`, dữ liệu query và write được xử lý thế nào?

**Đáp án:** Query vẫn chạy trên server mà CLI kết nối. Write output không được commit vào database; nó được trả về cho caller. Nếu plugin gọi HTTP service ngoài, request đó vẫn có thể tạo side effect.

### Bài B — Test scheduled plugin

Plugin cần chạy đầu mỗi giờ và nhận argument `window=1h`. Lệnh test nào phù hợp?

```bash
influxdb3 test schedule_plugin \
  --database plugin_test \
  --token "$INFLUX_TOKEN" \
  --input-arguments 'window=1h' \
  --schedule "0 0 * * * ?" \
  ./plugins/hourly_rollup.py
```

**Đáp án:** Dùng `schedule_plugin`, truyền database/token, input arguments và Quartz cron sáu trường. Sau đó kiểm tra time boundary trong unit test và log.

### Bài C — Pin package

Plugin dùng `requests` và `pandas`. Vì sao `requirements.txt` chỉ ghi hai tên package là chưa đủ để tái lập?

**Đáp án:** Resolver có thể chọn version mới của hai package và các dependency bắc cầu ở lần cài sau. Cần khóa version chính xác của package trực tiếp lẫn dependency bắc cầu, ghi Python runtime/platform và tốt hơn là xác minh artifact bằng hash.

### Bài D — Hai process node

Cluster có `process-01` và `process-02`. Package được cài trên `process-01` nhưng trigger chạy trên `process-02` bị `ModuleNotFoundError`. Nguyên nhân?

**Đáp án:** Package install chỉ tác động node nhận lệnh. Cần cài cùng lock trên mọi process node và xác nhận import trên từng node.

### Bài E — Enterprise allowlist

Một install request bị `403` dù package trực tiếp đã có trong allowlist. Nguyên nhân nào cần kiểm tra?

**Đáp án:** Dependency bắc cầu mà package kéo vào có thể chưa được liệt kê. Với hash mode, mọi dependency phải có version chính xác và hash. Kiểm tra index, toàn bộ dependency graph và phân phối allowlist tới tất cả process node.

### Bài F — Remote plugin thay đổi

Một trigger dùng `gh:org/plugin.py`. File trên repository đã cập nhật nhưng trigger vẫn chạy source cũ.

**Đáp án:** Remote source được fetch khi tạo trigger và khi trigger bắt đầu, không tự reload khi file thay đổi. Từ 3.12.3 dùng `influxdb3 update trigger --path` để refresh; phiên bản cũ disable rồi enable trigger. Production nên dùng artifact URL bất biến theo release.

## 14. Checklist trước khi enable trigger production

- [ ] Đã xác nhận InfluxDB edition và version.
- [ ] Processing Engine đã được bật trên đúng node.
- [ ] Plugin entry point có chữ ký phù hợp trigger type.
- [ ] Logic thuần có unit test cho nhánh thành công và lỗi.
- [ ] WAL plugin đã chạy `influxdb3 test wal_plugin`.
- [ ] Scheduled plugin đã chạy `influxdb3 test schedule_plugin`.
- [ ] Request plugin đã được integration test trên staging.
- [ ] Đã hiểu query trong plugin test vẫn truy cập server đích.
- [ ] Đã kiểm tra side effect ngoài database bằng mock/sandbox.
- [ ] Plugin source có version/checksum và không dùng URL mutable trong production.
- [ ] Plugin nhiều file có `__init__.py` và được upload đầy đủ.
- [ ] Package được cài vào đúng Processing Engine venv.
- [ ] Đã dùng Python bundled với InfluxDB 3 khi tạo custom venv.
- [ ] Requirements file pin package trực tiếp và dependency bắc cầu.
- [ ] Enterprise allowlist/hash mode được kiểm tra nếu áp dụng.
- [ ] Mọi process node có cùng plugin source và dependency graph.
- [ ] Đã xác nhận package import thành công bằng plugin test.
- [ ] Đã kiểm tra trigger arguments, retry và idempotency.
- [ ] Đã kiểm tra log và plugin files trên node phù hợp.
- [ ] Có release manifest, rollback artifact và người theo dõi sau enable.

## 15. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/) — plugin, trigger types, `influxdb3 test`, WAL plugin và schedule plugin.
2. [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/) — tạo plugin, upload/update, dependency installation, source repository và plugin security.
3. [InfluxDB 3 Core — `influxdb3 test wal_plugin`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/wal_plugin/) — input line protocol, file fixture và trigger arguments.
4. [InfluxDB 3 Core — `influxdb3 test schedule_plugin`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/schedule_plugin/) — cron simulation, input arguments và database.
5. [InfluxDB 3 Core — `influxdb3 install package`](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/install/package/) — requirements file, virtual environment và package manager.
6. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — `plugin-package-allowlist`, hash mode, package manager và plugin directory.
7. [InfluxDB 3 Enterprise — Standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/) — process node, package installation trên node nhận request và yêu cầu version 3.12.0 cho WAL trigger trên standalone node.
8. [InfluxDB 3 Enterprise — `influxdb3 uninstall package`](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/uninstall/package/) — gỡ package từ 3.12.3.
9. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — lưu ý version-specific về package install, Processing Engine và package manager.
10. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — thay đổi dependency allowlist, uninstall package và các bản sửa lỗi Processing Engine.
11. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — schema của `system.plugin_files`, `system.processing_engine_logs` và cách truy vấn trong `_internal`.
12. [InfluxDB 3 Enterprise — Trigger configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — node placement, package policy, retry và các cấu hình Processing Engine.

**Ghi nhớ:** Kiểm thử plugin phải bao gồm logic thuần, server-side test và integration test đúng trigger type. `influxdb3 test wal_plugin` và `schedule_plugin` không commit write output vào database, nhưng query vẫn chạy trên server đích. Package phải được cài vào embedded Python environment của đúng process node. Pin version trực tiếp lẫn dependency bắc cầu; trong Enterprise có thể dùng allowlist và hash mode để kiểm soát package graph. Cố định cả plugin source, trigger configuration và dependency manifest để mỗi release có thể tái lập và kiểm chứng.

