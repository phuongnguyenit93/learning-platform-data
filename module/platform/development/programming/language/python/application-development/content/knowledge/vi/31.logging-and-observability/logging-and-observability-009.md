# Kiểm thử che secret, payload và thuộc tính nhạy cảm trước khi ghi log hoặc xuất span

> **Trọng tâm bài học:** Kiểm chứng hợp đồng dữ liệu của log và span bằng allowlist, tín hiệu vận hành và sự vắng mặt của marker giả trong bộ nhớ. **Nguyên tắc cốt lõi:** Không thu thập dữ liệu riêng tư ngay từ API phát telemetry, rồi kiểm tra cả record trước định dạng lẫn span đã kết thúc thay vì chỉ nhìn một dòng log đã che.

## Mục tiêu học tập

- Phân biệt loại bỏ dữ liệu, che giá trị và kiểm tra sự vắng mặt của marker giả.
- Viết allowlist cho cả **tên trường lẫn miền giá trị** của log và span.
- Kiểm tra `LogRecord` trước định dạng và nội dung sau định dạng.
- Quan sát span đã kết thúc bằng bộ thu trong bộ nhớ, không cấu hình exporter.
- Kết hợp khẳng định “không có dữ liệu riêng tư” với khẳng định “vẫn có tín hiệu đúng”.

Một dòng log đã thay mật khẩu bằng `***` vẫn có thể giữ nguyên payload trong `extra`. Một span không có thuộc tính `password` vẫn có thể chứa thông tin riêng tư trong tên, event hoặc mô tả lỗi. Vì vậy, kiểm thử bảo vệ dữ liệu phải kiểm tra **vật mang dữ liệu thực sự đi qua ranh giới quan sát**, không chỉ ảnh chụp một dòng chữ trên màn hình.

Trong phát triển ứng dụng Python, cùng một nghiệp vụ có thể được gọi từ CLI, API trên máy chủ WSGI/ASGI hoặc tác vụ nền. Bài này xây dựng một hợp đồng telemetry dùng chung cho những đường gọi đó: chỉ phát dữ liệu đã được cho phép, giữ tín hiệu vận hành cần thiết và kiểm tra bằng dữ liệu giả trong bộ nhớ.

## 1. Bối cảnh và phạm vi an toàn

Mọi ví dụ chỉ dành cho mã và pipeline mà nhóm sở hữu, được cô lập trong tiến trình kiểm thử. Dữ liệu mang tiền tố `SYNTH_` là nhãn giả thông thường, không phải thông tin xác thực. Không dùng bản sao log thật, tài khoản thật, request thật hay dịch vụ đang chạy. Không kết nối collector, backend giám sát, exporter mạng hoặc exporter console. Các kiểm tra ở đây không thử vượt cơ chế che dữ liệu và không đánh giá hệ thống của bên khác.

## 2. Hợp đồng dữ liệu trước khi viết kiểm thử

### 2.1. Ưu tiên không thu thập

Có ba lựa chọn khác nhau:

| Lựa chọn | Ví dụ chính sách | Hệ quả kiểm thử |
| --- | --- | --- |
| Loại bỏ | Không đưa header, body, cookie, tham số SQL vào telemetry | Kiểm tra các trường đó không xuất hiện |
| Che toàn phần | Chỉ phát hằng `[OMITTED]` thay cho nội dung payload | Kiểm tra đúng hằng và không có bản gốc ở nơi khác |
| Giữ dữ liệu đã phân loại | `app.outcome` chỉ nhận `ok` hoặc `error` | Kiểm tra cả tập khóa và miền giá trị |

Trong bài, payload luôn được biểu diễn bằng hằng `[OMITTED]`. Không có việc đọc rồi thay từng chuỗi bên trong payload. Secret, thông tin cá nhân và nội dung ngoại lệ không được chuyển vào lớp quan sát ngay từ đầu.

Regex nhận diện một vài mẫu chỉ hỗ trợ chính sách có phạm vi hẹp; nó không quyết định được dữ liệu nào có quyền rời ứng dụng. Cắt ngắn chuỗi cũng không chứng minh chuỗi đã hết nhạy cảm. Đổi sang giá trị băm vẫn có thể tạo định danh liên kết giữa các bản ghi. Với ví dụ này, không giữ một phần, không băm và không suy ra định danh từ dữ liệu riêng tư.

### 2.2. Một schema nhỏ, có miền giá trị rõ ràng

Đặt hợp đồng sau cho nghiệp vụ mẫu:

| Trường | Giá trị cho phép | Nguồn |
| --- | --- | --- |
| `app.operation` | `order.create`, `report.build` | Hằng trong mã nghiệp vụ |
| `app.outcome` | `ok`, `error` | Nhánh xử lý |
| `app.error_code` | `none`, `operation_failed` | Phân loại lỗi nội bộ |
| `app.payload` | Luôn là `[OMITTED]` | Hằng, không lấy từ request |

Ràng buộc bổ sung: `ok` đi với `none`; `error` đi với `operation_failed`. Tên message, tên span và tên event cũng phải là hằng hoặc giá trị từ tập đã duyệt. Không dùng đường dẫn URL thực, tên khách hàng, câu SQL, nội dung file hay nội dung lỗi để đặt tên chúng.

Một allowlist chỉ kiểm tra tên khóa là chưa đủ. Nếu cho phép `app.operation` nhưng nhận nguyên một chuỗi từ request làm giá trị, dữ liệu riêng tư vẫn đi qua khóa hợp lệ. Miền giá trị hữu hạn giúp kiểm thử chính sách này rõ ràng hơn. Các trường như thời lượng hoặc số lần thử lại cần hợp đồng riêng về kiểu, giới hạn và nguồn đo nội bộ; không tự thêm chúng vào schema đang được kiểm tra.

## 3. Chọn đúng điểm quan sát

```mermaid
flowchart TD
    A["Dữ liệu nghiệp vụ riêng tư"] --> B["Mã nghiệp vụ"]
    B --> C["Phân loại bằng hằng nội bộ"]
    C --> D["SafeEvent theo allowlist"]
    D --> E["logging.LogRecord"]
    D --> F["Span SDK"]
    E --> G["Handler bộ nhớ: record trước format"]
    G --> H["JSON sau format"]
    F --> I["on_end bộ nhớ: span đã kết thúc"]
    I --> J["Tên, thuộc tính, event, status, resource và scope"]
    G --> K["Kiểm tra schema, marker và tín hiệu"]
    H --> K
    J --> K
```

`LogRecord` có thể giữ riêng `msg`, `args`, các trường thêm qua `extra` và thông tin ngoại lệ. `getMessage()` ghép message với đối số; vì thế chỉ kiểm tra message đã ghép không bao phủ toàn bộ record. Trong hệ phân cấp logger, record còn có thể đến handler của logger cha nếu bật propagation. Thiết kế fixture phải xét cả hai điều này. [Tham chiếu `logging` của Python 3.11](https://docs.python.org/3.11/library/logging.html)

Với OpenTelemetry, cần xem ngoài `span.attributes`: tên span, events, links, status description, resource và instrumentation scope. `SpanProcessor.on_end` nhận `ReadableSpan` khi span kết thúc, được gọi đồng bộ; bộ thu thử nghiệm chỉ giữ span và để assertion chạy sau callback. [Tham chiếu SDK trace](https://opentelemetry-python.readthedocs.io/en/stable/sdk/trace.html)

Hai mức kiểm thử bổ sung nhau:

1. **Mức hợp đồng:** kiểm tra bộ dựng sự kiện chỉ tạo các trường đã duyệt.
2. **Mức tích hợp cục bộ:** gọi đường nghiệp vụ sở hữu với fixture giả, rồi kiểm tra record và span thực sự được tạo.

Bộ thu không được tự che thêm dữ liệu trước khi assertion. Nếu bộ thu sửa dữ liệu hộ mã ứng dụng, kiểm thử có thể báo đạt dù ranh giới trước đó đã nhận dữ liệu không được phép.

## 4. Sản phẩm mẫu: không nhận payload trong API phát telemetry

**Kịch bản đầu-cuối:** Một lời gọi `order.create` nhận dict nghiệp vụ giả có header, body, trường liên hệ và đối số job lồng nhau như fixture ở mục 5. Nhánh thành công trả lại chính dict đó; nhánh lỗi phát lại `ValueError` có nội dung giả `SYNTH_ERROR_MESSAGE`. Cả hai nhánh chỉ được tạo một log và một span trong bộ nhớ của tiến trình thử do nhóm sở hữu.

**Sản phẩm bàn giao:** Hai tệp minh họa ở mục 4–5 tạo thành một bộ mã và kiểm thử hợp đồng hoàn chỉnh. Với nhánh thành công, JSON log mong đợi có dạng sau; span mang cùng bốn thuộc tính, tên `order.create`, một event `application.result` với `app.outcome: ok` và status `UNSET`:

```json
{
  "message": "application_event",
  "level": "INFO",
  "telemetry": {
    "app.operation": "order.create",
    "app.outcome": "ok",
    "app.error_code": "none",
    "app.payload": "[OMITTED]"
  }
}
```

**Nhánh ngoại lệ:** Nếu nghiệp vụ thất bại, mức log đổi thành `WARNING`, outcome thành `error`, mã lỗi thành `operation_failed` và status span thành `ERROR`. Tên message/event không đổi, description không chứa nội dung ngoại lệ và bên gọi vẫn nhận lỗi ban đầu. Một operation không nằm trong tập duyệt bị từ chối trước khi tạo span, không được tự đổi thành một tên lấy từ đầu vào.

Ví dụ gồm hai tệp minh họa dưới đây. Chúng không phải cấu hình production. Môi trường kiểm thử cần Python 3.11 trở lên cùng `opentelemetry-api` và `opentelemetry-sdk` tương thích, được khóa phiên bản trong dự án. Không dùng phiên bản “mới nhất” làm giả định tái lập kết quả; đối chiếu API theo bộ phụ thuộc đang khóa khi áp dụng.

Tệp minh họa `telemetry_policy.py`:

```python
from dataclasses import dataclass
import json
import logging

from opentelemetry.context import Context
from opentelemetry.trace import Status, StatusCode


@dataclass(frozen=True)
class SafeEvent:
    operation: str
    outcome: str
    error_code: str

    def __post_init__(self):
        allowed = (
            (self.operation, {"order.create", "report.build"}),
            (self.outcome, {"ok", "error"}),
            (self.error_code, {"none", "operation_failed"}),
        )
        for value, choices in allowed:
            if type(value) is not str or value not in choices:
                raise ValueError("invalid telemetry field")
        if (self.outcome == "ok") != (self.error_code == "none"):
            raise ValueError("inconsistent telemetry outcome")

    def attributes(self):
        # Tạo dict mới; không giữ tham chiếu tới payload nghiệp vụ.
        return {
            "app.operation": self.operation,
            "app.outcome": self.outcome,
            "app.error_code": self.error_code,
            "app.payload": "[OMITTED]",
        }


class EventJSONFormatter(logging.Formatter):
    def format(self, record):
        # Formatter này chỉ dành cho logger hợp đồng của ví dụ.
        packet = {
            "message": record.getMessage(),
            "level": record.levelname,
            "telemetry": record.telemetry,
        }
        return json.dumps(packet, ensure_ascii=False, sort_keys=True)


def publish(logger, span, event):
    attributes = event.attributes()
    span.set_attributes(attributes)
    span.add_event(
        "application.result", {"app.outcome": event.outcome}
    )
    if event.outcome == "error":
        # Không đưa str(exception) vào description.
        span.set_status(Status(StatusCode.ERROR))
    level = logging.WARNING if event.outcome == "error" else logging.INFO
    logger.log(
        level,
        "application_event",
        extra={"telemetry": attributes},
    )


def observe_call(work, *, operation, logger, tracer):
    # Xác minh tên operation trước khi dùng nó làm tên span.
    success = SafeEvent(operation, "ok", "none")
    failure = SafeEvent(operation, "error", "operation_failed")
    with tracer.start_as_current_span(
        success.operation,
        context=Context(),
        record_exception=False,
        set_status_on_exception=False,
    ) as span:
        try:
            result = work()
        except Exception:
            publish(logger, span, failure)
            raise
        else:
            publish(logger, span, success)
            return result
```

Những quyết định quan trọng của ví dụ:

- `publish()` không có đối số `payload`, `headers`, `exception` hoặc `**extra`. Phần nghiệp vụ được gọi vẫn xử lý dữ liệu riêng tư, nhưng kết quả đó không trở thành dữ liệu quan sát.
- Validation dùng thông báo lỗi cố định, không nhúng giá trị bị từ chối vào một lỗi mới.
- Lỗi nghiệp vụ được phát lại bằng `raise`, không bị đổi thành kết quả thành công chỉ để kiểm thử dễ hơn. Thông tin lỗi có thể còn trong luồng nghiệp vụ; yêu cầu ở đây là không sao chép nó vào telemetry.
- `Context()` rỗng là lựa chọn **cô lập của bài thử**. Không sao chép nguyên lựa chọn này vào hệ thống cần truyền trace qua request hoặc tác vụ nền.
- `except Exception` không bao phủ mọi tình huống hủy tác vụ hoặc kết thúc tiến trình. Các đường đó cần hợp đồng riêng, không được coi là đã kiểm thử bởi ví dụ này.

API context manager tracing có các tùy chọn ghi exception và đặt status tự động. `record_exception()` ghi ngoại lệ thành event. Ví dụ tắt hai tùy chọn tự động và tự phát mã lỗi đã duyệt, tránh chuyển nội dung lỗi sang span. Đây không phải công tắc tắt instrumentation khác trong ứng dụng. [Tham chiếu API trace](https://opentelemetry-python.readthedocs.io/en/stable/api/trace.html)

## 5. Bộ thu và kiểm thử chỉ trong bộ nhớ

Tệp minh họa `test_telemetry_policy.py` sử dụng `unittest`. Không có handler ghi file, không có exporter và không thay global tracer provider.

```python
import copy
import json
import logging
import unittest
import uuid

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import StatusCode

from telemetry_policy import (
    EventJSONFormatter, SafeEvent, observe_call,
)


MARKERS = (
    "SYNTH_PRIVATE_CREDENTIAL",
    "SYNTH_REQUEST_BODY",
    "SYNTH_PERSONAL_FIELD",
    "SYNTH_ERROR_MESSAGE",
    "SYNTH_JOB_PAYLOAD",
)


class MemoryLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []
        self.lines = []
        self.setFormatter(EventJSONFormatter())

    def emit(self, record):
        # Chụp record trước format, không sửa hoặc che dữ liệu tại đây.
        self.records.append(dict(record.__dict__))
        self.lines.append(self.format(record))


class MemorySpanProbe(SpanProcessor):
    def __init__(self):
        self.spans = []

    def on_start(self, span, parent_context=None):
        pass

    def on_end(self, span):
        self.spans.append(span)

    def shutdown(self):
        pass

    def force_flush(self, timeout_millis=30000):
        return True


def span_snapshot(span):
    scope = span.instrumentation_scope
    return {
        "serialized": span.to_json(),
        "name": span.name,
        "attributes": dict(span.attributes or {}),
        "events": [
            {"name": event.name,
             "attributes": dict(event.attributes or {})}
            for event in span.events
        ],
        "links": [dict(link.attributes or {}) for link in span.links],
        "status_description": span.status.description,
        "resource": dict(span.resource.attributes),
        "scope": {
            "name": scope.name,
            "version": scope.version,
            "schema_url": scope.schema_url,
            "attributes": dict(scope.attributes or {}),
        },
    }


class TelemetryContractTests(unittest.TestCase):
    def setUp(self):
        # Tên riêng để không sửa logger của ứng dụng khác.
        self.logger = logging.getLogger("lesson." + uuid.uuid4().hex)
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False
        self.capture = MemoryLogHandler()
        self.logger.addHandler(self.capture)
        self.addCleanup(self.capture.close)
        self.addCleanup(self.logger.removeHandler, self.capture)

        self.probe = MemorySpanProbe()
        self.provider = TracerProvider(
            sampler=ALWAYS_ON,
            resource=Resource.get_empty(),
            shutdown_on_exit=False,
        )
        self.addCleanup(self.provider.shutdown)
        self.provider.add_span_processor(self.probe)
        self.tracer = self.provider.get_tracer("lesson.telemetry", "1.0")

    def assert_clean(self, text):
        for marker in MARKERS:
            if marker in text:
                # Không chép toàn bộ artifact vào thông báo thất bại.
                raise AssertionError("synthetic marker detected")

    def assert_contract(self, outcome, error_code, status_code):
        # Oracle độc lập, không lấy danh sách khóa từ mã cần kiểm thử.
        expected = {
            "app.operation": "order.create",
            "app.outcome": outcome,
            "app.error_code": error_code,
            "app.payload": "[OMITTED]",
        }
        self.assertEqual(len(self.capture.records), 1)
        self.assertEqual(len(self.capture.lines), 1)
        self.assertEqual(len(self.probe.spans), 1)

        record = self.capture.records[0]
        packet = json.loads(self.capture.lines[0])
        span = self.probe.spans[0]
        level = "WARNING" if outcome == "error" else "INFO"

        self.assertEqual(record["msg"], "application_event")
        self.assertEqual(record["args"], ())
        self.assertEqual(record["levelname"], level)
        self.assertEqual(record["telemetry"], expected)
        for key in ("exc_info", "exc_text", "stack_info"):
            self.assertIsNone(record.get(key))
        self.assertEqual(packet, {
            "message": "application_event",
            "level": level,
            "telemetry": expected,
        })

        self.assertEqual(span.name, "order.create")
        self.assertEqual(dict(span.attributes), expected)
        self.assertEqual(span.status.status_code, status_code)
        self.assertIsNone(span.status.description)
        self.assertEqual(len(span.events), 1)
        self.assertEqual(span.events[0].name, "application.result")
        self.assertEqual(dict(span.events[0].attributes), {
            "app.outcome": outcome,
        })
        self.assertEqual(len(span.links), 0)
        self.assertEqual(dict(span.resource.attributes), {})
        self.assertEqual(span.instrumentation_scope.name, "lesson.telemetry")
        self.assertEqual(span.instrumentation_scope.version, "1.0")
        self.assertEqual(dict(span.instrumentation_scope.attributes or {}), {})

        self.assert_clean(repr(record))
        self.assert_clean(self.capture.lines[0])
        self.assert_clean(json.dumps(span_snapshot(span), ensure_ascii=False))

    def test_success_omits_raw_input_and_preserves_result(self):
        raw = {
            "headers": {"Authorization": MARKERS[0]},
            "body": {"note": MARKERS[1], "contact": MARKERS[2]},
            "job": {"arguments": [MARKERS[4]]},
        }
        before = copy.deepcopy(raw)
        result = observe_call(
            lambda: raw,
            operation="order.create",
            logger=self.logger,
            tracer=self.tracer,
        )
        self.assertIs(result, raw)
        self.assertEqual(raw, before)
        self.assert_contract("ok", "none", StatusCode.UNSET)

    def test_failure_keeps_error_out_of_telemetry(self):
        def fail():
            raise ValueError(MARKERS[3])

        with self.assertRaises(ValueError) as raised:
            observe_call(
                fail,
                operation="order.create",
                logger=self.logger,
                tracer=self.tracer,
            )
        self.assertEqual(str(raised.exception), MARKERS[3])
        self.assert_contract("error", "operation_failed", StatusCode.ERROR)

    def test_contract_rejects_unapproved_values(self):
        invalid = (
            (MARKERS[0], "ok", "none"),
            ("order.create", MARKERS[1], "none"),
            ("order.create", "error", MARKERS[3]),
            ("order.create", "ok", "operation_failed"),
            ("order.create", "error", "none"),
            ("order.create", "ok", {"private": MARKERS[2]}),
        )
        for values in invalid:
            with self.subTest(case=invalid.index(values)):
                with self.assertRaises(ValueError):
                    SafeEvent(*values)
        self.assertEqual(self.capture.records, [])
        self.assertEqual(self.probe.spans, [])

    def test_marker_guard_detects_an_ordinary_marker(self):
        # Chỉ một dict giả trong bộ nhớ, không phải log/span bị làm rò rỉ.
        with self.assertRaisesRegex(AssertionError, "synthetic marker"):
            self.assert_clean(json.dumps({"private": MARKERS[0]}))
```

`Resource.get_empty()` được dùng để không kéo metadata môi trường vào fixture. Trong ứng dụng thật, resource thường mô tả dịch vụ và phải có hợp đồng riêng; `Resource.create()` có thể bổ sung thuộc tính ngoài phần truyền vào, nên không giả định resource chỉ gồm dict cấu hình của bạn. [Tham chiếu SDK resources](https://opentelemetry-python.readthedocs.io/en/stable/sdk/resources.html)

### Cách đọc bộ kiểm thử

- Nhánh thành công đưa marker vào header, body lồng nhau, trường liên hệ và đối số tác vụ. Mã quan sát không duyệt chúng; nhờ vậy kết quả nghiệp vụ vẫn giữ nguyên nhưng telemetry chỉ có bốn trường đã duyệt.
- Nhánh lỗi tạo ngoại lệ giả có marker, kiểm tra ngoại lệ vẫn đến bên gọi, còn log/span chỉ có mã lỗi cố định.
- Assertion số lượng ngăn kiểm thử “đạt” vì logger bị tắt, sampler không ghi hoặc span chưa kết thúc.
- Assertion dict bằng nhau bắt cả khóa thừa lẫn khóa thiếu. Kiểm tra `exc_info`, `exc_text` và `stack_info` bắt tình huống formatter không hiển thị dữ liệu nhưng record vẫn giữ nó.
- Đối chứng của bộ tìm marker chỉ kiểm tra một nhãn giả thông thường. Nó xác nhận assertion đang hoạt động, không phải một phép thử né tránh cơ chế bảo vệ.

`MemoryLogHandler` chỉ chụp nông record, phù hợp ví dụ đơn luồng này vì dict telemetry được tạo mới và không sửa sau phát. Nếu ứng dụng dùng hàng đợi, thread hoặc tái sử dụng đối tượng mutable, cần kiểm tra snapshot tại thời điểm đưa vào hàng đợi và tại sink bằng cơ chế sao chép đã thiết kế rõ ràng. Không suy rộng fixture này thành bộ thu thread-safe.

## 6. Vì sao một assertion “không chứa marker” chưa đủ?

Bốn trường hợp đều có thể làm kiểm tra vắng marker báo đạt nhưng kết quả không có giá trị:

1. **Không phát gì:** log level, sampling hoặc cấu hình SDK chặn toàn bộ tín hiệu.
2. **Quan sát sai handler:** dữ liệu đi sang handler khác nhưng test chỉ đọc một buffer.
3. **Quan sát sau một bước sửa hộ:** bộ thu hoặc formatter đã bỏ dữ liệu, còn record/hàng đợi phía trước vẫn giữ bản gốc.
4. **Mất khả năng chẩn đoán:** mọi lỗi đều bị xóa cả mã trạng thái, outcome và tên thao tác.

Vì vậy, điều kiện đạt của ví dụ là phép kết hợp:

```text
đúng số lượng tín hiệu
AND đúng schema và miền giá trị
AND đúng kết quả/thất bại nghiệp vụ
AND không có marker giả trong các artifact đã thu
```

Kiểm tra chuỗi nguyên văn không chứng minh an toàn cho mọi dữ liệu hay mọi cách biểu diễn. Ví dụ chỉ dùng nhãn ASCII thông thường và không biến đổi chúng. Bằng chứng mạnh hơn ở đây đến từ API không nhận payload, miền giá trị hữu hạn và assertion toàn bộ cấu trúc được phép. Không trình bày việc không tìm thấy một marker như chứng nhận rằng toàn bộ hệ thống đã hết dữ liệu nhạy cảm.

## 7. Mở rộng sang ứng dụng Python thực tế

Bộ ví dụ kiểm tra đường quan sát do ứng dụng tự viết. Nó chưa kiểm tra access log của server, instrumentation tự động, thư viện DB, worker hay adapter CLI. Khi tích hợp, lập ma trận theo **nguồn phát** thay vì chỉ theo tên hàm che dữ liệu.

| Nguồn phát do nhóm sở hữu | Tín hiệu nên giữ | Dữ liệu phải được loại khỏi telemetry | Kiểm thử cục bộ cần bổ sung |
| --- | --- | --- | --- |
| CLI | Mã thao tác, outcome, mã thoát đã phân loại | Toàn bộ argv, giá trị cấu hình riêng tư, nội dung file | Gọi entry point bằng tham số giả; thu các sink trong bộ nhớ |
| API WSGI/ASGI | Route template, nhóm status, mã lỗi | URL kèm query, header, body, nội dung validation riêng tư | Dùng client trong tiến trình, stub I/O và kiểm tra cả nhánh lỗi |
| Cơ sở dữ liệu | Tên thao tác cố định, loại lỗi đã duyệt | DSN, giá trị bind, dữ liệu hàng, câu SQL chứa literal | Stub tầng truy cập dữ liệu; không mở kết nối DB thật |
| Tác vụ nền | Loại job cố định, outcome, số lần thử đã giới hạn | Payload, kết quả riêng tư, đối số retry | Gọi handler trực tiếp với fixture; không dùng broker thật |
| Instrumentation tự động | Schema đã được nhóm duyệt | Những thuộc tính hoặc exception event ngoài hợp đồng | Nạp đúng cấu hình và bản thư viện đã khóa trong tiến trình thử cô lập |

Các giá trị ở cột “nên giữ” là đề xuất thiết kế, không phải cam kết framework sẽ tự tạo chúng đúng như vậy. Tên thuộc tính semantic convention và các tùy chọn instrumentation có thể thay đổi theo bản thư viện. Khi thêm tích hợp, tra tài liệu chính thức của đúng thành phần, cập nhật oracle rồi mới kết luận về phạm vi được bảo vệ.

### Ngoại lệ và các kênh phụ

Một test cho `app.error_code` chưa bao phủ mọi nơi ghi lỗi. Đặc biệt, kiểm tra chính sách tại nơi gọi `logger.exception`, nơi truyền `exc_info`, middleware xử lý lỗi và bộ instrumentation tự ghi exception event. Chỉ thêm test cho mã thuộc phạm vi sở hữu, với ngoại lệ giả và sink cô lập; không dùng dữ liệu lỗi từ production.

Tương tự, không tự động đổ baggage vào attributes, không ghép payload vào tên event, không dùng trường nhạy cảm làm resource hay instrumentation scope. Nếu có lớp log tương quan trace, kiểm tra các định danh được phép là định danh vận hành do hệ thống tạo, không phải định danh được suy ra từ thông tin cá nhân.

### Hàng đợi, nhiều handler và vòng đời span

- Với log bất đồng bộ, ranh giới cần bảo vệ có thể nằm **trước queue**, vì queue đã là một nơi giữ record. Che ở formatter cuối cùng có thể quá muộn so với hợp đồng.
- Nếu có nhiều handler, mỗi handler phải nhận dữ liệu đúng chính sách. Không dựa vào việc một handler sửa record dùng chung để bảo vệ handler khác.
- Chỉ kiểm tra span sau khi đã kết thúc. Không dùng chờ một khoảng thời gian tùy ý thay cho cơ chế đồng bộ xác định.
- Callback của probe không phát thêm log hoặc span, không làm I/O và không chạy assertion; sự cố trong callback có thể làm mất bằng chứng hoặc tạo vòng lặp quan sát.
- Khi thêm batch/queue trong ứng dụng, thay biên ngoài bằng bộ thu giả trong bộ nhớ và đồng bộ theo API vòng đời được tài liệu hóa. Không cấu hình exporter thật chỉ để chứng minh việc che dữ liệu.

## 8. Tổ chức kiểm thử trong CI và lúc nâng cấp

1. **Khóa môi trường:** lưu phiên bản Python, bộ SDK/instrumentation và cấu hình capture đã duyệt trong cơ chế quản lý phụ thuộc của dự án.
2. **Tách bootstrap:** không khởi động entry point production vốn tự gắn exporter; fixture inject logger và tracer riêng như ví dụ.
3. **Giữ dữ liệu giả:** fixture do test tự tạo, không đọc credential, mailbox, kho bí mật hoặc bản dump production.
4. **Chạy đủ hai chiều:** assert vắng marker và assert schema, số lượng, mức log, outcome, status; đồng thời kiểm tra kết quả nghiệp vụ không bị đổi.
5. **Kiểm soát artifact:** không in toàn bộ record hoặc payload khi assertion thất bại; báo tên test và đường trường. Không lưu snapshot nhạy cảm để “sửa sau”.
6. **Kiểm lại sau thay đổi:** formatter, handler, middleware, cách ghi exception, auto-instrumentation hoặc SDK đều có thể đổi bề mặt dữ liệu. Không tự chấp nhận snapshot mới chỉ vì test cũ thất bại.

Kết quả mong đợi của ví dụ là các kiểm thử thành công, với một log và một span cho mỗi lời gọi nghiệp vụ được quan sát. Đây là tiêu chí cần xác nhận trong môi trường phụ thuộc đã khóa, không phải kết quả chạy được giả định sẵn. Nếu số lượng bằng không, sửa fixture hoặc cấu hình gây mất tín hiệu; không bỏ assertion đó để làm bộ kiểm thử xanh.

Nếu test phát hiện marker, dừng việc phát hành thay đổi telemetry liên quan và xác định nguồn đưa dữ liệu vào record/span. Sửa tại biên dựng sự kiện trước khi nó đi vào nơi lưu hoặc nơi xuất. Nếu một sự cố thật đã xảy ra ngoài bài thử, xử lý theo quy trình riêng của tổ chức; bài học này không yêu cầu truy cập hay thu hồi dữ liệu thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ kiểm tra JSON sau format có `[OMITTED]` | `extra`, `args` hoặc `exc_info` trong record vẫn có thể giữ dữ liệu trước khi formatter bỏ nó | Chụp `record.__dict__` trước format, kiểm tra `args`, các trường lỗi và dict telemetry; đối chiếu thêm JSON sau format |
| Chấp nhận mọi giá trị dưới khóa `app.operation` | Allowlist chỉ khóa không ngăn nội dung riêng tư đi qua một tên trường hợp lệ | Chỉ nhận `order.create` hoặc `report.build`, kiểm tra kiểu chuỗi và từ chối giá trị ngoài tập trước khi mở span |
| Chỉ assert không thấy marker trong buffer | Logger bị tắt hoặc span chưa kết thúc cũng tạo kết quả “sạch” giả | Assert đúng một record, một JSON và một span đã kết thúc trước khi kiểm tra schema và marker |
| Dùng nội dung ngoại lệ làm status description hoặc gọi ghi exception tự động | Event hoặc description có thể chứa lỗi gốc dù attributes chính đúng | Giữ ngoại lệ ở luồng nghiệp vụ, chỉ phát `operation_failed`, tắt ghi exception tự động trong fixture và assert description trống |
| Để logger thử nghiệm propagate lên logger cha | Handler ngoài fixture có thể nhận record mà test không quan sát | Dùng logger tên riêng, `propagate = False`, gắn handler bộ nhớ riêng và tháo handler khi dọn fixture |
| Dùng bộ thu để xóa trường ngoài hợp đồng rồi mới assert | Bộ thu sửa hộ dữ liệu, làm mất bằng chứng ranh giới trước đó đã nhận dữ liệu sai | Để bộ thu chỉ chụp, không che hay lọc; sửa chính API dựng sự kiện và dùng oracle độc lập để bắt cả khóa thừa |
| Giả định `Resource.create()` chỉ giữ dict được truyền vào | Metadata bổ sung có thể làm phạm vi thu thập rộng hơn dự kiến | Dùng resource rỗng trong fixture này, kiểm tra cả resource/scope và tách hợp đồng resource production khỏi bài thử |

## Bài thực hành

Chỉ dùng dữ liệu giả trong môi trường cô lập, không gắn exporter và không gọi dịch vụ bên ngoài.

### Bài 1 — Phân loại theo schema

Cho ba packet telemetry giả: A gồm `app.operation=order.create`, `app.outcome=ok`, `app.error_code=none`, `app.payload=[OMITTED]`; B giống A nhưng operation là `SYNTH_UNAPPROVED_OPERATION`; C giống A nhưng thêm `app.note=SYNTH_PRIVATE_NOTE`. Không dùng các packet này để phát log/span.

**Đầu ra:** Bảng chấp nhận/từ chối từng packet, lý do theo khóa hoặc miền giá trị, và một dict expected độc lập cho packet được chấp nhận. Nêu vì sao chỉ tìm marker không thay thế được kiểm tra bằng nhau toàn bộ dict.

### Bài 2 — Giá trị không hợp lệ trước khi mở span

Cho lời gọi `observe_call` với operation `SYNTH_UNAPPROVED_OPERATION`, hàm nghiệp vụ giả trả hằng `7`, logger và tracer riêng có bộ thu ban đầu rỗng. Không thay đổi allowlist để chấp nhận operation đó.

**Đầu ra:** Thiết kế các assertion cho loại lỗi, thông báo cố định, số lần gọi nghiệp vụ và số record/span. Giải thích ranh giới nào phải từ chối dữ liệu trước khi có tín hiệu và vì sao không nên ghép operation bị từ chối vào thông báo lỗi.

### Bài 3 — Phân biệt sạch dữ liệu với mất tín hiệu

Cho hai kết quả giả trong bộ nhớ của một lời gọi `order.create` thành công: X có 0 record, 0 JSON, 1 span đúng schema; Y có 1 record, 1 JSON và 1 span, trong đó record/span đúng hợp đồng nhưng JSON ghi `app.outcome=error` thay vì `ok`. Tất cả artifact không có marker. Không sửa nội dung snapshot để làm chúng đạt.

**Đầu ra:** Bảng chỉ ra assertion bắt lỗi ở X và Y, kết luận đạt/không đạt và bước kiểm tra cấu hình hoặc nơi dựng sự kiện tương ứng. Thiết kế thứ tự kiểm tra để tránh đọc phần tử đầu của buffer rỗng.

### Bài 4 — Hợp đồng cho tác vụ nền giả

**Đề bài:** Mở rộng hợp đồng cho thao tác `report.build` trong một handler tác vụ nền giả. Handler nhận dict có nội dung báo cáo riêng tư và một cấu trúc danh sách lồng nhau. Nhánh thành công trả lại kết quả nghiệp vụ giả; nhánh lỗi phát lại một ngoại lệ giả. Không đưa dict, danh sách hay ngoại lệ vào API phát telemetry.

Dữ kiện cụ thể: input là `{"content": "SYNTH_REPORT_CONTENT", "rows": [{"notes": ["SYNTH_REPORT_ITEM"]}]}`; nhánh thành công trả lại chính dict input, nhánh lỗi phát sinh `ValueError("SYNTH_REPORT_FAILURE")`. Các chuỗi này chỉ là marker giả thông thường và không được chuyển vào thuộc tính, tên hoặc event của telemetry.

Yêu cầu:

1. Giữ đúng bốn khóa của hợp đồng, tên span là `report.build`, tên event vẫn cố định.
2. Dùng các marker giả mới, được viết tường minh, không có hình dạng credential thật.
3. Kiểm tra record trước format, JSON sau format và span đã kết thúc.
4. Chứng minh input không bị sửa và nhánh lỗi vẫn phát lại ngoại lệ.
5. Có đối chứng cho assertion marker, đồng thời yêu cầu đúng số lượng tín hiệu.
6. Viết hai câu xác định rõ thành phần chưa được kiểm thử, ví dụ broker và auto-instrumentation.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** A được chấp nhận; dict expected phải ghi tường minh bốn khóa với các giá trị `order.create`, `ok`, `none`, `[OMITTED]`. B bị từ chối vì operation ngoài miền duyệt dù tên khóa đúng. C bị từ chối vì có khóa ngoài schema. So sánh dict bằng nhau bắt cả khóa thừa/thiếu lẫn giá trị sai; một giá trị không hợp lệ không nhất thiết chứa marker đã biết.

**Bài 2:** Mong đợi `ValueError` với thông báo `invalid telemetry field`, 0 lần gọi nghiệp vụ, 0 record, 0 JSON và 0 span. Có thể dùng bộ đếm cục bộ cho hàm nghiệp vụ giả để xác nhận nó chưa được gọi. `SafeEvent` đầu tiên được dựng trước context manager nên phải từ chối operation trước khi mở span; thông báo cố định tránh sao chép giá trị bị từ chối sang một kênh lỗi khác.

**Bài 3:** Cả X và Y đều không đạt. X thất bại ở assertion số lượng record/JSON bằng 1; kiểm tra mức logger và việc gắn handler của fixture thay vì bỏ assertion. Y thất bại khi so JSON với expected cho outcome `ok` và khi đối chiếu hai lớp log; kiểm tra dữ liệu đi vào formatter/nơi dựng packet thay vì sửa snapshot. Thứ tự hợp lý là số lượng, cấu trúc và giá trị, tín hiệu nghiệp vụ, rồi vắng marker; chỉ truy cập phần tử sau khi số lượng đã đạt.

**Bài 4 — Gợi ý tự đối chiếu:**

- Oracle cho bài tập phải ghi độc lập `app.operation: report.build`, không gọi `SafeEvent.attributes()` để tạo expected.
- Payload giả chỉ xuất hiện trong đầu vào/kết quả nghiệp vụ; telemetry chỉ có `[OMITTED]`.
- Lỗi dùng `operation_failed` và status `ERROR`, không có status description hoặc exception event mang nội dung lỗi.
- Không cần serializer “đọc hết rồi che” cho dữ liệu lồng nhau, vì hợp đồng không thu thập cấu trúc đó.
- Cần xác nhận fixture thực sự phát tín hiệu, không chỉ xác nhận các buffer trống không chứa marker.

Vì `report.build` đã nằm trong allowlist, thay operation trong lời gọi nghiệp vụ và oracle bằng hằng đó là đủ cho nhánh này; không cần cho phép payload làm thuộc tính. Hai test phải xác nhận một tín hiệu mỗi loại ở từng nhánh, kết quả thành công đúng và ngoại lệ giả vẫn được phát lại. Giới hạn có thể ghi: “Bài thử chỉ bao phủ handler được gọi trực tiếp và pipeline bộ nhớ do nhóm sở hữu. Broker, middleware và instrumentation tự động chưa nằm trong bằng chứng này.”

</details>

### Rubric tự chấm riêng cho Bài 4: 10 điểm

| Tiêu chí | Điểm | Bằng chứng cần có |
| --- | --- | --- |
| Hợp đồng tối thiểu | 2 | Đúng tập khóa, đúng miền giá trị và tên thao tác đã duyệt |
| Kiểm thử log đủ hai lớp | 2 | Record không giữ dữ liệu riêng tư, JSON đúng cấu trúc |
| Kiểm thử span đủ trường liên quan | 2 | Đúng attributes, event, status; kiểm tra resource/scope và không có link ngoài hợp đồng |
| Bảo toàn hành vi nghiệp vụ | 2 | Input không bị sửa, kết quả giữ đúng, ngoại lệ được phát lại |
| Chất lượng assertion | 1 | Có đối chứng marker và assertion số lượng, không dựa vào buffer trống |
| Cô lập và nêu giới hạn | 1 | Không I/O ngoài; ghi rõ phần chưa được bao phủ |

Bài chưa đạt nếu bỏ assertion để chấp nhận dữ liệu ngoài hợp đồng, dùng dữ liệu thật hoặc nối tới nơi xuất telemetry thật, dù tổng điểm các mục khác cao.

## Câu hỏi tự kiểm tra

1. Loại bỏ payload ở API phát telemetry khác gì với thay nó bằng `[OMITTED]` ở formatter cuối cùng?
2. Vì sao allowlist cần kiểm tra cả khóa và miền giá trị?
3. Một buffer không chứa marker nhưng rỗng có chứng minh được hợp đồng telemetry không? Vì sao?
4. Ngoài `span.attributes`, những bề mặt nào của span cần được đối chiếu với hợp đồng?
5. Vì sao oracle không nên gọi `SafeEvent.attributes()` để dựng expected?
6. Nếu nghiệp vụ phát sinh ngoại lệ, việc giữ nguyên ngoại lệ cho bên gọi có mâu thuẫn với việc không ghi nội dung lỗi vào telemetry không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. API không nhận payload làm giảm dữ liệu đi vào record/span từ đầu. Formatter cuối chỉ đổi cách hiển thị, không bảo đảm queue, record hoặc handler khác chưa giữ dữ liệu gốc.
2. Khóa hợp lệ vẫn có thể mang chuỗi riêng tư. Miền giá trị hữu hạn cùng kiểm tra kiểu ngăn đầu vào tùy ý trở thành operation, outcome hoặc mã lỗi.
3. Không. Buffer rỗng có thể do log level, sampler hoặc vòng đời span; cần assert số lượng cùng schema và kết quả nghiệp vụ để biết đã quan sát đúng đường gọi.
4. Tên span, event và thuộc tính event, links, status description, resource và instrumentation scope. Chúng đều có thể chứa dữ liệu ngoài hợp đồng dù attributes chính đã đúng.
5. Nếu mã dựng sự kiện và mã dựng expected cùng sai, test có thể xác nhận chính lỗi đó. Oracle ghi tường minh hợp đồng độc lập sẽ phát hiện thay đổi ngoài ý muốn.
6. Không. Ngoại lệ thuộc luồng nghiệp vụ vẫn được `raise` cho bên gọi, còn telemetry chỉ nhận mã phân loại cố định; hai ranh giới phục vụ mục đích khác nhau nên không cần sao chép nội dung lỗi.

</details>

## Checklist nghiệm thu

- [ ] API phát telemetry chỉ nhận sự kiện đã duyệt, không nhận payload, exception hoặc `**extra` tùy ý.
- [ ] Oracle ghi độc lập đúng bốn khóa, miền giá trị và cặp outcome/error code hợp lệ.
- [ ] Giá trị operation không hợp lệ bị từ chối trước khi gọi nghiệp vụ và mở span.
- [ ] Mỗi nhánh nghiệp vụ hợp lệ tạo đúng một record, một JSON và một span đã kết thúc.
- [ ] Record trước format có message cố định, `args` rỗng và không giữ `exc_info`, `exc_text`, `stack_info`.
- [ ] JSON sau format khớp expected; không chỉ kiểm tra chuỗi `[OMITTED]` hiện diện.
- [ ] Span khớp tên, attributes, event, status, links, resource và scope trong hợp đồng fixture.
- [ ] Marker giả thông thường vắng trong record, JSON và snapshot span; đối chứng trong dict giả xác nhận assertion marker hoạt động.
- [ ] Nhánh thành công giữ nguyên input/kết quả; nhánh lỗi phát lại ngoại lệ mà không sao chép nội dung vào telemetry.
- [ ] Logger, provider và handler được cô lập, dọn đúng vòng đời; không có exporter, broker, DB thật hoặc I/O mạng trong fixture.
- [ ] Khi assertion thất bại, thông báo chỉ nêu lỗi kiểm tra cần thiết, không đổ toàn bộ artifact hoặc payload.
- [ ] Phạm vi chưa kiểm thử và phiên bản phụ thuộc được ghi rõ; không diễn giải vắng marker thành chứng nhận toàn hệ thống.

## 9. Tóm tắt

Kiểm thử bảo vệ log và span bắt đầu từ việc giảm dữ liệu được thu thập. Hãy dựng sự kiện nhỏ từ hằng nội bộ, kiểm tra tên khóa cùng miền giá trị, quan sát cả trước và sau định dạng, rồi đối chiếu span đã kết thúc trong bộ nhớ. Vắng marker chỉ là một bằng chứng giới hạn; schema đúng, tín hiệu còn hữu ích và hành vi nghiệp vụ được giữ nguyên mới làm bộ kiểm thử có ý nghĩa.

## Tài liệu tham khảo

- [Python 3.11 — logging](https://docs.python.org/3.11/library/logging.html): Tra cấu trúc `LogRecord`, cách ghép message/args, handler, formatter và propagation để xác định đúng nơi quan sát log.
- [OpenTelemetry Python — Trace API](https://opentelemetry-python.readthedocs.io/en/stable/api/trace.html): Tra context manager của span, các tùy chọn ghi exception và API status dùng trong đường thành công/thất bại.
- [OpenTelemetry Python — Trace SDK](https://opentelemetry-python.readthedocs.io/en/stable/sdk/trace.html): Tra `SpanProcessor`, vòng đời `on_end` và dữ liệu của span đã kết thúc để thiết kế bộ thu trong bộ nhớ.
- [OpenTelemetry Python — Resources SDK](https://opentelemetry-python.readthedocs.io/en/stable/sdk/resources.html): Tra resource rỗng và cách tạo resource để không bỏ sót metadata ngoài attributes chính của span.
