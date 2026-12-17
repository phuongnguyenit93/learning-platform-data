# Tích hợp OpenTelemetry SDK và instrumentation HTTP, HTTP client, worker cùng cơ sở dữ liệu theo vòng đời ứng dụng

> **Trọng tâm bài học:** nối đúng span HTTP, truy vấn dữ liệu và công việc nền bằng OpenTelemetry SDK cùng context được truyền qua từng ranh giới. **Nguyên tắc cốt lõi:** một phạm vi ứng dụng sở hữu pipeline và chỉ thu snapshot, flush rồi shutdown sau khi công việc cùng các span đã kết thúc; cùng trace ID chưa đủ nếu quan hệ parent sai.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt API, SDK, instrumentation, propagation và nơi lưu telemetry.
- Chọn nơi khởi tạo và kết thúc provider theo vòng đời CLI, web app và worker.
- Nối span HTTP client → HTTP server → truy vấn dữ liệu → producer → consumer.
- Kiểm tra quan hệ cha–con và tín hiệu lỗi bằng dữ liệu trong bộ nhớ thay vì chỉ tìm một dòng log.
- Tránh span trùng, rò rỉ context, mất span khi thoát và nhãn metric có số lượng giá trị không giới hạn.

Một ứng dụng Python có thể trả HTTP `202` rất nhanh nhưng công việc phía sau lại thất bại. Nếu chỉ đo thời gian ở handler, ta không biết lỗi thuộc truy vấn dữ liệu, bước gửi việc hay worker. OpenTelemetry giúp giữ mối quan hệ giữa các thao tác này; SDK quyết định cách ghi nhận tín hiệu, còn instrumentation đặt các điểm đo vào thư viện và mã nghiệp vụ.

Bài này thuộc chủ đề **Log và quan sát** trong phát triển ứng dụng Python. Trọng tâm là tích hợp đúng vòng đời, không phải dựng một hệ thống thu thập từ xa. Mọi ví dụ đều dùng ứng dụng WSGI tự sở hữu, HTTP transport trong cùng tiến trình, SQLite `:memory:`, hàng đợi giả và dữ liệu tổng hợp. Không có máy chủ lắng nghe, DNS, exporter mạng, tài khoản hay đích đang hoạt động. Mã được trình bày để nghiên cứu và đối chiếu, không phải báo cáo một lần chạy đã thực hiện.

Kiến thức nền: context manager, `try/finally`, giao thức WSGI ở mức cơ bản, HTTP client và thao tác cursor của DB-API. Mẫu dùng Python 3.11 làm mốc ngôn ngữ; cần chọn bộ dependency hỗ trợ phiên bản Python của dự án.

## 1. Nhìn đúng các thành phần

| Thành phần | Trách nhiệm | Không thay thế cho |
|---|---|---|
| OpenTelemetry API | Hợp đồng tạo tracer, meter, span và context | SDK lưu/xử lý tín hiệu |
| SDK | Provider, sampler, processor, reader và giới hạn dữ liệu | Instrumentation cho từng thư viện |
| Instrumentation | Đo ranh giới WSGI, HTTPX, DB-API hoặc nghiệp vụ | Cấu hình vòng đời toàn ứng dụng |
| Propagator | Mã hóa/khôi phục context qua carrier, chẳng hạn header hoặc metadata công việc | Cơ chế xác thực hay truyền payload nghiệp vụ |
| Span exporter | Nhận các span đã hoàn tất từ processor | Kho lưu trữ bền vững tự động |
| Metric reader | Thu thập kết quả tổng hợp từ SDK | Một bản ghi riêng cho từng request |

Một `Tracer` là công cụ tạo span; nó không phải một trace. Một trace gồm nhiều span có cùng `trace_id`, mỗi span có `span_id` riêng. `Resource` mô tả thực thể phát tín hiệu, còn instrumentation scope xác định thư viện đặt điểm đo. Vì vậy không đặt tên dịch vụ bằng tên request, và không dùng `service.name` để thay cho tên instrumentation. Xem [hướng dẫn instrumentation Python](https://opentelemetry.io/docs/languages/python/instrumentation/) và [Resources SDK](https://opentelemetry-python.readthedocs.io/en/latest/sdk/resources.html).

Luồng xử lý trong fixture:

```text
WSGI / HTTPX / sqlite3 / span nghiệp vụ
                    │
                    ▼
TracerProvider → SimpleSpanProcessor → InMemorySpanExporter

MeterProvider → counter + histogram → InMemoryMetricReader

logging.Logger → handler riêng → danh sách log tổng hợp
```

Trong bài, traces và metrics đi qua OpenTelemetry SDK. Log dùng thư viện chuẩn, được gắn ID của span hiện hành rồi giữ trong danh sách. Đây là **log correlation**, không phải cấu hình OpenTelemetry Logs SDK và không phải log exporter. Phân biệt này tránh hiểu nhầm rằng chỉ tạo `TracerProvider` là log tự được xuất theo.

### Chọn một chủ sở hữu cấu hình

Thư viện nghiệp vụ nên nhận tracer/meter hoặc dùng API; điểm vào của ứng dụng sở hữu SDK. Không tạo provider trong từng request, từng câu SQL hoặc từng message.

Có hai lựa chọn hợp lệ, nhưng không ghép chúng một cách vô thức:

1. Ứng dụng tự cấu hình SDK và instrumentation rõ ràng.
2. Một cơ chế auto-instrumentation sở hữu cấu hình, ứng dụng chỉ bổ sung span nghiệp vụ.

Fixture chọn cách thứ nhất, truyền provider trực tiếp và không gọi lệnh auto-instrumentation. HTTPX có cả instrumentor toàn cục, instrumentor theo client và transport có telemetry; chỉ chọn **một** cách cho cùng client. SQLite cũng chỉ bọc đúng connection của fixture. Các phạm vi này được mô tả trong [HTTPX instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/httpx/httpx.html) và [SQLite3 instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlite3/sqlite3.html).

## 2. Vòng đời quan trọng hơn vị trí đặt import

Một trình tự tích hợp có thể kiểm soát được:

```mermaid
flowchart TD
    A["Khởi động đơn vị ứng dụng hoặc tiến trình sở hữu"] --> B["Tạo resource, provider, processor và reader"]
    B --> C["Lấy tracer và meter dùng lại"]
    C --> D["Bọc app, client và connection thuộc quyền sở hữu"]
    D --> E["Nhận request hoặc công việc"]
    E --> F["Ngừng nhận việc mới"]
    F --> G["Hoàn tất hoặc hủy có kiểm soát việc đang chạy"]
    G --> H["Kết thúc span, đóng response, client, cursor và connection"]
    H --> I["Thu snapshot hoặc force_flush trong ngân sách thời gian"]
    I --> J["Shutdown provider đúng một lần"]
    D -->|"Startup thất bại"| K["Đóng client và connection đã tạo nếu có"]
    K --> J
```

| Kiểu ứng dụng | Nơi sở hữu khởi tạo | Nơi kết thúc |
|---|---|---|
| CLI | Hàm điều phối một lần gọi chương trình | `finally` ngoài cùng sau khi các span đã kết thúc |
| WSGI | Factory hoặc hook khởi động của tiến trình phục vụ | Hook dừng của tiến trình, sau khi request đang xử lý đã thoát |
| ASGI | Phần startup của lifespan hoặc cơ chế khởi động phù hợp framework | Phần shutdown sau khi dừng tác vụ do ứng dụng tạo |
| Worker | Hook khởi động của tiến trình worker | Sau khi ngừng lấy việc và hoàn tất/hủy việc đang giữ |
| Fixture kiểm thử | Phạm vi fixture | Teardown sau snapshot và sau khi đóng tài nguyên |

`force_flush()` không đóng span còn mở và không thay cho việc đợi worker. `shutdown()` là kết thúc pipeline, không phải thao tác gọi sau mỗi request. Với Python SDK, hãy xem chữ ký và giá trị trả về của từng provider: không giả định trace provider, metric provider và exporter có hợp đồng hoàn toàn giống nhau. Tham khảo [TracerProvider](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.html), [MeterProvider](https://opentelemetry-python.readthedocs.io/en/latest/sdk/metrics.html) và [span processors](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.export.html).

Ứng dụng dài hạn thường cần batching để giảm công việc trên đường xử lý request. Fixture dùng `SimpleSpanProcessor` vì exporter chỉ ghi vào bộ nhớ và kết quả dễ đối chiếu ngay sau khi span kết thúc. Đây không phải khuyến nghị dùng exporter chậm đồng bộ cho mọi request. Với batching, flush có thể không hoàn tất trong thời hạn; ứng dụng phải dành ngân sách dừng và xử lý kết quả thất bại, không gọi flush liên tục trong handler. [Tài liệu exporters Python](https://opentelemetry.io/docs/languages/python/exporters/) giải thích lựa chọn processor đơn giản và theo lô.

**Lưu ý tiến trình:** không sao chép cấu hình chứa thread/kết nối từ tiến trình cha rồi mặc định nó phù hợp mọi worker sau fork. SDK hiện hành có hỗ trợ khởi tạo lại trạng thái nội bộ của batch processor khi fork trên nền tảng thích hợp, nhưng điều đó không bảo đảm mọi exporter/transport đều an toàn. Khởi tạo pipeline thuộc từng worker là một lựa chọn cho cấu hình thủ công; không khởi tạo thêm lần nữa nếu auto-instrumentation đã sở hữu nó. Đối chiếu [hướng dẫn fork-process chính thức](https://opentelemetry-python.readthedocs.io/en/latest/examples/fork-process-model/README.html) theo phiên bản thực tế, thay vì khẳng định tuyệt đối rằng mọi bản SDK đều không hỗ trợ fork.

## 3. Thiết kế phép đo trước khi thêm mã

Fixture có hai request tổng hợp: `/jobs/ok` và `/jobs/fail`. Cả hai đều đọc một giá trị SQLite và xếp việc thành công, nên trả `202`. Worker xử lý việc thứ nhất thành công; việc thứ hai phát sinh `ValueError` có thông điệp cố định. Không có retry hay broker thật.

Cây quan hệ dự kiến cho mỗi request:

```text
fixture.run                              INTERNAL, gốc của phiên fixture
└── HTTPX request                         CLIENT
    └── WSGI request                      SERVER
        ├── truy vấn SQLite               CLIENT, tên do instrumentation chọn
        └── fixture.enqueue               PRODUCER
            └── fixture.process           CONSUMER, bắt đầu sau khi HTTP đã trả
                └── fixture.compute       INTERNAL, chỉ ở nhánh thành công
```

Hai lần gọi HTTP tạo hai nhánh dưới cùng `fixture.run`. Khoảng thời gian của consumer không cần nằm bên trong khoảng thời gian producer: quan hệ cha–con diễn tả nguồn gốc công việc, không buộc cha phải còn mở. Không giữ server span mở chỉ để bao cả thời gian worker chờ việc.

Ranh giới cần nhớ:

- HTTPX tạo client span và chèn trace context vào header; WSGI middleware đọc context để tạo server span.
- Producer tạo carrier riêng **khi producer span đang hiện hành**. Carrier được lưu cùng thông điệp giả.
- Consumer khôi phục context từ carrier, không lấy tình cờ context của công việc trước đó.
- Truy vấn sử dụng connection đã instrument và cursor tạo từ connection đó.
- Span nghiệp vụ bổ sung thông tin mà span thư viện không biết, thay vì bọc lại mọi câu SQL bằng một span truy vấn thứ hai.

`inject` và `extract` là thao tác propagation, không phải gửi telemetry. Context có thể truyền bằng giá trị tường minh hoặc attach/detach theo phạm vi; nếu tự attach, luôn detach trong `finally`. Xem [propagation Python](https://opentelemetry.io/docs/languages/python/propagation/) và [Context API](https://opentelemetry-python.readthedocs.io/en/latest/api/context.html).

## 4. Sản phẩm mẫu: fixture hoàn chỉnh, chỉ giữ tín hiệu trong bộ nhớ

Kịch bản đầu-cuối dùng hai đầu vào `/jobs/ok` và `/jobs/fail`, mỗi việc mang giá trị SQLite tổng hợp `7`. Sản phẩm là hàm `build_fixture()` dưới đây trả snapshot gồm `spans`, `metrics`, `logs` và `outcomes`; kết quả nghiệp vụ dự kiến là `("ok", "error")`, không phải hai việc thành công dù cả hai HTTP response đều là `202`. Nhánh ngoại lệ cố ý phát `ValueError("fixture-rejected")`, giữ tín hiệu lỗi ở consumer và vẫn đi qua teardown. Mục 5 cung cấp các điều kiện đối chiếu đầu ra, không yêu cầu thực thi bài học.

### Phụ thuộc và giới hạn phiên bản

Các package trực tiếp cần cho mẫu là `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-wsgi`, `opentelemetry-instrumentation-httpx`, `opentelemetry-instrumentation-sqlite3` và `httpx`; `sqlite3` thuộc thư viện chuẩn. Đây là danh sách phụ thuộc, **không phải lock file**.

Trong dự án, khóa API/SDK và bộ contrib tương thích, khóa HTTPX, giữ lock file trong quản lý phiên bản và kiểm tra API của đúng bản đã khóa. Không ép số phiên bản contrib bằng số phiên bản SDK; hai nhóm có cách đánh số khác nhau. Chữ ký mẫu được đối chiếu với tài liệu chính thức được liên kết, không cam kết mọi bản cũ đều có cùng tham số. Không cài exporter từ xa hoặc bổ sung cơ chế tự cấu hình vào môi trường fixture này.

Fixture giả định một tiến trình thử nghiệm riêng, không chạy đồng thời với ứng dụng khác dùng global propagator, không có agent tự động gắn thêm instrumentation và không bật thu thập header. Nó tạm thay global propagator rồi khôi phục khi thoát. Provider được truyền trực tiếp, không thay global tracer/meter provider. Việc tránh thay global provider còn giúp không vướng cơ chế chỉ cho thiết lập global tracer provider một lần của [Trace API Python](https://opentelemetry-python.readthedocs.io/en/latest/_modules/opentelemetry/trace.html).

### Mã nguồn minh họa

Đoạn dưới định nghĩa một hàm fixture. `WSGITransport` gọi thẳng Python app; `http://fixture.invalid` chỉ là tên tổng hợp trong request, không phải endpoint mạng. Không thay transport bằng transport mạng. [Tài liệu HTTPX transports](https://www.python-httpx.org/advanced/transports/) mô tả cơ chế WSGI này.

```python
from contextlib import ExitStack
import logging
import sqlite3
from time import perf_counter

import httpx
from opentelemetry import propagate, trace
from opentelemetry.context import Context
from opentelemetry.instrumentation.httpx import SyncOpenTelemetryTransport
from opentelemetry.instrumentation.sqlite3 import SQLite3Instrumentor
from opentelemetry.instrumentation.wsgi import OpenTelemetryMiddleware
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.resources import Resource, ResourceDetector
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator,
)


class FixtureResourceDetector(ResourceDetector):
    def detect(self):
        # Detector cố định: không đọc host, cloud metadata hay môi trường.
        return Resource({
            "service.name": "python-application-fixture",
            "service.version": "fixture-v1",
        })


class MemoryLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.rows = []

    def emit(self, record):
        sc = trace.get_current_span().get_span_context()
        self.rows.append({
            "message": record.getMessage(),
            "level": record.levelname,
            "trace_id": f"{sc.trace_id:032x}" if sc.is_valid else None,
            "span_id": f"{sc.span_id:016x}" if sc.is_valid else None,
        })


def build_fixture():
    # ExitStack gọi các callback theo thứ tự ngược đăng ký, kể cả khi lỗi.
    with ExitStack() as cleanup:
        previous = propagate.get_global_textmap()
        cleanup.callback(propagate.set_global_textmap, previous)
        propagate.set_global_textmap(TraceContextTextMapPropagator())

        resource = FixtureResourceDetector().detect()
        span_store = InMemorySpanExporter()
        tp = TracerProvider(
            resource=resource, sampler=ALWAYS_ON, shutdown_on_exit=False,
        )
        cleanup.callback(tp.shutdown)
        tp.add_span_processor(SimpleSpanProcessor(span_store))

        metric_reader = InMemoryMetricReader()
        mp = MeterProvider(
            resource=resource,
            metric_readers=[metric_reader],
            shutdown_on_exit=False,
        )
        cleanup.callback(mp.shutdown)
        tracer = tp.get_tracer("fixture.application", "1.0")
        meter = mp.get_meter("fixture.application", "1.0")
        completed = meter.create_counter("fixture.worker.completed", unit="{job}")
        duration = meter.create_histogram("fixture.worker.duration", unit="s")

        log_sink = MemoryLogHandler()
        cleanup.callback(log_sink.close)
        logger = logging.Logger("fixture.worker", level=logging.INFO)
        logger.propagate = False
        logger.addHandler(log_sink)
        cleanup.callback(logger.removeHandler, log_sink)

        raw_db = sqlite3.connect(":memory:")
        cleanup.callback(raw_db.close)
        db = SQLite3Instrumentor.instrument_connection(
            raw_db, tracer_provider=tp,
        )
        pending = []

        def app(environ, start_response):
            path = environ["PATH_INFO"]
            if (
                environ["HTTP_HOST"] != "fixture.invalid"
                or environ["REQUEST_METHOD"] != "GET"
                or path not in {"/jobs/ok", "/jobs/fail"}
            ):
                start_response("404 Not Found", [("Content-Type", "text/plain")])
                return [b"fixture only"]

            cursor = db.cursor()
            try:
                # Cả SQL lẫn tham số đều là dữ liệu tổng hợp, không có dữ liệu thật.
                cursor.execute("SELECT ?", (7,))
                value = cursor.fetchone()[0]
            finally:
                cursor.close()

            with tracer.start_as_current_span(
                "fixture.enqueue", kind=SpanKind.PRODUCER,
            ):
                carrier = {}
                propagate.inject(carrier)
                pending.append({
                    "carrier": dict(carrier),
                    "value": value,
                    "reject": path == "/jobs/fail",
                })

            start_response("202 Accepted", [("Content-Type", "text/plain")])
            return [b"queued"]

        def consume(message):
            parent = propagate.extract(message["carrier"], context=Context())
            with tracer.start_as_current_span(
                "fixture.process", context=parent, kind=SpanKind.CONSUMER,
            ) as span:
                started = perf_counter()
                outcome = "ok"
                try:
                    if message["reject"]:
                        raise ValueError("fixture-rejected")
                    with tracer.start_as_current_span("fixture.compute"):
                        value = message["value"] * 2
                        assert value == 14
                    logger.info("fixture.completed")
                except ValueError as exc:
                    outcome = "error"
                    # Lỗi bị xử lý ở đây nên cần ghi rõ vào span hiện hành.
                    span.record_exception(exc)
                    span.set_status(Status(StatusCode.ERROR))
                    logger.warning("fixture.failed")
                finally:
                    labels = {"outcome": outcome}
                    completed.add(1, labels)
                    duration.record(perf_counter() - started, labels)
                return outcome

        observed_app = OpenTelemetryMiddleware(
            app, tracer_provider=tp, meter_provider=mp,
        )
        local_transport = httpx.WSGITransport(app=observed_app)
        observed_transport = SyncOpenTelemetryTransport(
            local_transport, tracer_provider=tp, meter_provider=mp,
        )
        with httpx.Client(
            transport=observed_transport,
            base_url="http://fixture.invalid",
            trust_env=False,
            follow_redirects=False,
        ) as client:
            with tracer.start_as_current_span("fixture.run", context=Context()):
                for path in ("/jobs/ok", "/jobs/fail"):
                    with client.stream("GET", path) as response:
                        assert response.status_code == 202
                        assert response.read() == b"queued"

        # Root và HTTP span đã kết thúc. Carrier vẫn giữ được quan hệ nguồn gốc.
        outcomes = [consume(message) for message in pending]
        pending.clear()

        if not tp.force_flush(timeout_millis=2000):
            raise RuntimeError("fixture trace flush timed out")
        if not mp.force_flush(timeout_millis=2000):
            raise RuntimeError("fixture metric flush timed out")

        # Đọc trước shutdown; trả snapshot, không trả provider đã bị đóng.
        result = {
            "spans": tuple(span_store.get_finished_spans()),
            "metrics": metric_reader.get_metrics_data(),
            "logs": tuple(dict(row) for row in log_sink.rows),
            "outcomes": tuple(outcomes),
        }
        return result
```

`Resource` được tạo trong một detector cố định theo ngoại lệ dành cho detector của API, không dùng resource discovery. Dữ liệu resource chỉ có giá trị tổng hợp đã khai báo. Span exporter trong bộ nhớ có thể xem ở [mã nguồn SDK chính thức](https://github.com/open-telemetry/opentelemetry-python/blob/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py).

Bốn quyết định đáng chú ý:

1. **Truyền provider trực tiếp:** WSGI, HTTPX và SQLite đều đi vào cùng pipeline fixture. Không có sự phụ thuộc ngầm vào global provider của chương trình khác.
2. **Không patch toàn cục:** transport chỉ thuộc client này; DB wrapper chỉ thuộc connection này. Khi kết thúc, không còn app/client được phục vụ hay connection đang mở để tiếp tục phát tín hiệu.
3. **Context worker tách biệt:** `Context()` làm nền cho extraction; worker không nhận nhầm parent từ context đang hiện hành của người gọi. Context manager khôi phục context sau mỗi việc.
4. **Thu snapshot trước shutdown:** span phải kết thúc trước khi lấy danh sách; metrics được thu lúc reader còn hoạt động. `InMemoryMetricReader` phù hợp kiểm thử và trả dữ liệu qua `get_metrics_data()`, theo [API metric reader](https://opentelemetry-python.readthedocs.io/en/latest/sdk/metrics.export.html).

Ở đây worker xử lý lần lượt trong cùng luồng. Không suy từ ví dụ này rằng một SQLite connection có thể dùng tùy ý qua nhiều luồng, hoặc hàng đợi trong bộ nhớ có đặc tính bền vững/acknowledgment của broker. Đó là những thiết kế khác cần adapter và kiểm thử riêng.

## 5. Đọc và kiểm tra tín hiệu, không phụ thuộc tên span tự động

Không kiểm tra bằng cách so sánh nguyên văn JSON của toàn bộ trace. Tên span tự động, khóa attribute và metric HTTP/DB có thể thay đổi theo phiên bản và chế độ semantic conventions. Kiểm tra quan hệ, loại span và attribute nghiệp vụ do chính ứng dụng sở hữu trước.

Đoạn đối chiếu sau vẫn chỉ thao tác với fixture trong bộ nhớ. Đây là mã kiểm tra minh họa, chưa phải kết quả thực thi:

```python
result = build_fixture()
spans = result["spans"]
root = next(s for s in spans if s.name == "fixture.run")
servers = [s for s in spans if s.kind == SpanKind.SERVER]
clients = [
    s for s in spans
    if s.kind == SpanKind.CLIENT
    and s.instrumentation_scope.name == "opentelemetry.instrumentation.httpx"
]
db_spans = [
    s for s in spans
    if s.instrumentation_scope.name == "opentelemetry.instrumentation.sqlite3"
]
producers = [s for s in spans if s.name == "fixture.enqueue"]
consumers = [s for s in spans if s.name == "fixture.process"]

assert root.parent is None
assert len(servers) == len(clients) == len(db_spans) == 2
assert len(producers) == len(consumers) == 2
assert all(s.context.trace_id == root.context.trace_id for s in spans)
assert all(s.parent.span_id == root.context.span_id for s in clients)
assert all(s.parent.span_id in {c.context.span_id for c in clients} for s in servers)
assert all(s.parent.span_id in {p.context.span_id for p in servers} for s in db_spans)
assert all(s.parent.span_id in {p.context.span_id for p in servers} for s in producers)
assert all(s.parent.span_id in {p.context.span_id for p in producers} for s in consumers)
assert result["outcomes"] == ("ok", "error")
assert sum(s.status.status_code == StatusCode.ERROR for s in consumers) == 1
assert len(result["logs"]) == 2
assert {row["span_id"] for row in result["logs"]} == {
    f"{s.context.span_id:016x}" for s in consumers
}


def points_for(metrics_data, name):
    assert metrics_data is not None
    return [
        point
        for resource_metrics in metrics_data.resource_metrics
        for scope_metrics in resource_metrics.scope_metrics
        for metric in scope_metrics.metrics
        if metric.name == name
        for point in metric.data.data_points
    ]


counts = points_for(result["metrics"], "fixture.worker.completed")
assert {p.attributes["outcome"]: p.value for p in counts} == {
    "ok": 1, "error": 1,
}
histograms = points_for(result["metrics"], "fixture.worker.duration")
assert sum(p.count for p in histograms) == 2
assert all(p.sum >= 0 for p in histograms)
```

Các điều kiện dự kiến cần giải thích được, không chỉ sao chép:

| Tín hiệu | Kỳ vọng của dữ liệu tổng hợp | Ý nghĩa |
|---|---|---|
| HTTP server/client | Mỗi bên hai span, cùng trace, đúng parent | Header propagation hoạt động qua transport |
| SQLite | Hai span query dưới server span | Dùng đúng cursor từ connection đã instrument |
| Producer/consumer | Mỗi loại hai span, consumer trỏ về producer | Carrier được tạo đúng thời điểm và khôi phục đúng |
| Lỗi worker | Một consumer có `ERROR` và event exception | Lỗi đã bắt vẫn được biểu diễn rõ |
| Counter | `ok=1`, `error=1` ở lần thu cumulative của fixture | Đo số lần xử lý, không phải số HTTP request thành công |
| Histogram | Tổng `count=2`, đơn vị giây, không cố định số mili giây | Đo thời gian xử lý worker, không gồm chờ hàng đợi |
| Log | Hai dòng có ID của consumer tương ứng | Có thể nối log với trace mà không đưa ID vào nhãn metric |

Trạng thái HTTP `202` không nói worker đã hoàn tất. Cũng không ép mọi span HTTP `4xx` đều là lỗi ở cả hai phía: semantic conventions phân biệt server và client. Khi kiểm tra thuộc tính HTTP, dùng schema đúng bản đang khóa. Xem [quy ước HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/).

### Lỗi đã bắt và lỗi thoát khỏi context manager

Trong `consume`, `ValueError` được bắt trước khi rời span context, nên mã ghi exception và đặt status một cách tường minh. Nếu exception được để thoát khỏi `start_as_current_span`, hành vi ghi lỗi còn phụ thuộc các tùy chọn của context manager. Không vừa ghi exception thủ công vừa để cùng exception được tự động ghi lần nữa mà không có chủ đích. Tham khảo [ghi exception và span status trong Python](https://opentelemetry.io/docs/languages/python/instrumentation/#record-exceptions-in-spans).

Không đổi span sang `OK` vô điều kiện trong `finally`, vì có thể che mất trạng thái `ERROR`. Exception message và stack trace cũng là dữ liệu cần kiểm soát; fixture chỉ phát thông điệp hằng, không lấy nội dung từ người dùng hoặc cơ sở dữ liệu thật.

## 6. Mở rộng cách nghĩ sang ứng dụng Python thực tế

### HTTP server: đúng một lớp sở hữu inbound span

WSGI middleware dùng được ở ranh giới WSGI, nhưng không nên đặt thêm một lớp middleware inbound tổng quát lên app đã được framework instrumentor tạo server span nếu không hiểu mục đích. Với ASGI, dùng middleware/instrumentor ASGI phù hợp, không dùng WSGI middleware để bọc coroutine. ASGI có thể phát thêm span cho các sự kiện nội bộ, nên không chuyển nguyên điều kiện đếm span của fixture WSGI sang ASGI. [ASGI instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/asgi/asgi.html) mô tả các hook và lựa chọn loại trừ span nội bộ.

Thứ tự wrapper phải cho phép handler và các thư viện bên trong nhìn thấy server span hiện hành. Khi framework biết route template như `/items/{item_id}`, dùng template thay vì tự tạo tên span chứa ID thay đổi. Endpoint tổng hợp của fixture chỉ có hai giá trị cố định.

### HTTP client: một client có vòng đời rõ ràng

Dùng lại client theo phạm vi ứng dụng khi thiết kế cho phép; đóng response và client đúng hạn. Request hook chỉ thêm metadata đã cho phép, không đọc rồi lưu toàn bộ header/body. Trong fixture, chọn transport có telemetry nên không gọi thêm `HTTPXClientInstrumentor.instrument_client()` trên cùng client. Nếu chọn cách instrument theo instance ở một thiết kế khác, chỉ gỡ instrumentation do chính phạm vi đó đã cài. [API HTTPX instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/httpx/httpx.html) là nơi kiểm tra chữ ký tương ứng.

HTTPX ASGI transport không tự điều phối ASGI lifespan. Vì vậy một bài kiểm thử ASGI cần xử lý startup/shutdown bằng cơ chế fixture/lifespan thích hợp, không cho rằng có response thành công là provider đã được khởi tạo và đóng đúng. Điều này được nêu trong [HTTPX ASGI startup and shutdown](https://www.python-httpx.org/advanced/transports/#asgi-startup-and-shutdown).

### Worker: ranh giới công việc, không phải một span cho cả tiến trình

Một worker sống nhiều giờ không nên có một span kéo dài cho toàn bộ đời tiến trình thay cho các span công việc. Mỗi lần xử lý có phạm vi riêng, metadata riêng và kết quả riêng. Context cần được truyền qua metadata của từng message, không cất trong biến global rồi ghi đè cho việc tiếp theo.

Mẫu dùng một producer làm parent cho một consumer. Khi có nhiều nguồn gộp vào một việc, một span không thể có nhiều parent; có thể cần span links để diễn tả quan hệ. Khi có retry, phân biệt số **lần xử lý** và số **việc nghiệp vụ hoàn tất**; counter của bài đo số lần xử lý. Không lấy telemetry làm cơ chế chống xử lý trùng hoặc xác nhận giao dịch.

### Database: chọn ranh giới đo và giữ quyền sở hữu connection

Bọc connection không có nghĩa mọi cách gọi tắt đều được thư viện instrument giống nhau. Mẫu chủ động tạo cursor rồi gọi `cursor.execute`, đúng cách dùng được ghi trong tài liệu SQLite3. Khi dùng ORM có instrumentation riêng và driver bên dưới cũng được instrument, quyết định rõ muốn giữ những lớp span nào để tránh trùng tín hiệu không có ích.

Query span không nhất thiết bao gồm thời gian chờ lấy connection từ pool, chờ transaction nghiệp vụ hay chi phí xử lý kết quả ở ứng dụng. Nếu cần phân biệt, đặt phép đo riêng có tên đúng phạm vi thay vì đổi nhãn query thành thời gian tổng. Không bật capture tham số SQL để “có thêm dữ liệu” khi chưa có chính sách. `SELECT ?` trong fixture giữ hằng số ngoài văn bản SQL và không cần dữ liệu thật; xem [DB-API instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/dbapi/dbapi.html).

## 7. Kiểm soát chất lượng và chi phí telemetry

### Attribute có chủ đích

| Vị trí | Phù hợp trong fixture | Không đưa vào |
|---|---|---|
| Resource | Tên dịch vụ và phiên bản fixture cố định | Bí mật, thông tin host tự phát hiện không cần thiết |
| Tên span | `fixture.process`, route hữu hạn | UUID, email, toàn bộ URL/query biến động |
| Metric attributes | `outcome` với `ok` hoặc `error` | `trace_id`, `span_id`, mã công việc riêng lẻ |
| Span attributes/events | Thông tin tổng hợp tối thiểu có giới hạn | Payload, token, cookie, tham số truy vấn thật |
| Log | Thông điệp cố định và ID để đối chiếu | Nội dung header/body tùy ý |

Cardinality là số tổ hợp giá trị attribute tạo ra các chuỗi metric khác nhau. Chỉ riêng `outcome` ở ví dụ có hai giá trị. Nếu thêm một ID duy nhất cho mỗi công việc, số chuỗi tăng theo số việc và mất lợi ích tổng hợp. Dùng trace/log để tra cứu một trường hợp cụ thể; không biến mỗi trường hợp thành một chuỗi metric.

### Sampling không phải phép lọc thống nhất cho mọi tín hiệu

Fixture đặt `ALWAYS_ON` để phép đối chiếu traces không bị ngẫu nhiên mất span. Đó là lựa chọn kiểm thử, không phải chính sách chi phí của dịch vụ. Sampler kiểm soát traces; không suy rằng giảm tỷ lệ trace tự động giảm counter hoặc log. Nếu chọn sampling dựa vào parent, quyết định từ context nhận vào có thể ảnh hưởng trace ở phía nhận. Đối chiếu [sampling SDK Python](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.sampling.html) trước khi đặt chính sách.

### Semantic conventions là một phần của hợp đồng nâng cấp

Khóa attribute HTTP/DB và đơn vị metric tự động có thể chịu ảnh hưởng của giai đoạn chuyển đổi conventions. Không trộn số liệu chỉ vì hai metric có tên gần giống nhau. Khi nâng dependency:

1. Ghi lại bộ phiên bản và chế độ conventions đang chọn.
2. So sánh tên/đơn vị/attribute của tín hiệu cần dùng trên cùng fixture tổng hợp.
3. Xác minh quan hệ trace, nhãn metric và log correlation vẫn đúng.
4. Cập nhật kiểm thử, truy vấn và tài liệu một cách có chủ đích.

Các chế độ chuyển đổi được mô tả theo từng instrumentation, chẳng hạn [SQLite3 semantic conventions](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlite3/sqlite3.html#stable-semantic-conventions). Không suy rằng conventions ổn định trong đặc tả đồng nghĩa mọi phiên bản thư viện mặc định đã chuyển sang chúng.

## Lỗi thường gặp và cách sửa

| Dấu hiệu trên fixture | Nguyên nhân cần kiểm tra và hệ quả | Cách sửa thiết kế |
|---|---|---|
| Có request nhưng không có span | Provider thiếu processor, sampler không ghi nhận hoặc snapshot lấy trước khi span kết thúc; thiếu bằng chứng trong bộ nhớ | Kiểm tra processor/sampler và sửa thứ tự khởi tạo/kết thúc, không thêm exporter mạng để thử |
| HTTPX và WSGI ở hai trace | Propagator/header carrier không thống nhất hoặc middleware bọc sai app; mất liên kết client–server | Thống nhất propagation và wrapper thực sự được WSGI transport gọi |
| Mỗi request có hai lớp client span giống nhau | Vừa transport telemetry vừa instrument theo instance/toàn cục; tín hiệu bị đếm lặp | Giữ một lớp sở hữu HTTP client |
| Không có query span | Cursor lấy từ connection thô, không phải connection được bọc; truy vấn không đi qua instrumentation | Dùng biến connection trả về từ `instrument_connection` rồi tạo cursor từ biến đó |
| Worker thành root mới | Carrier rỗng hoặc lấy sai message; inject ngoài producer có thể gây sai parent dù cùng trace; mất quan hệ nguồn gốc dự kiến | Chụp carrier trong đúng phạm vi producer và khôi phục theo từng việc |
| Worker thứ hai nối vào worker thứ nhất | Context được attach mà không detach hoặc dùng biến context chung | Dùng context manager hoặc `finally` để khôi phục |
| Metric đúng nhưng trace thiếu | Chính sách sampling và vòng đời span khác cơ chế tổng hợp metric | Chẩn đoán riêng từng pipeline |
| Chỉ mất tín hiệu cuối phiên | Việc đang chạy chưa kết thúc hoặc snapshot/shutdown quá sớm | Ngừng nhận việc, drain, kết thúc span rồi mới thu/đóng |
| `Overriding of current TracerProvider is not allowed` | Mã thử nhiều lần thay global provider | Truyền provider cục bộ hoặc có một chủ sở hữu bootstrap |

Phân biệt “không được ghi nhận” với “chưa kết thúc” và “đã kết thúc nhưng chưa xuất”. Thêm log trong exporter hoặc hook một cách thiếu kiểm soát còn có thể tạo vòng lặp telemetry. Trong phạm vi bài, chỉ đối chiếu snapshot bộ nhớ và tín hiệu tổng hợp đã biết.

## Bài thực hành

### Đề bài

Không cần máy chủ, database hoặc collector bên ngoài. Giữ transport trong tiến trình và dữ liệu tổng hợp của fixture. Mỗi bài là một biến thể độc lập của fixture hai request `/jobs/ok`, `/jobs/fail` và giá trị SQLite `7`, trừ khi đề nêu phạm vi khác. Chỉ nộp sơ đồ, bảng kỳ vọng hoặc mã giả trên giấy; không thực thi bài học.

1. Vẽ lại hai nhánh trace và đánh dấu parent của hai consumer sau khi `fixture.run` đã kết thúc. Vì sao consumer vẫn thuộc cùng trace?
2. Trong một bản sửa giả định, chuyển `propagate.inject(carrier)` xuống sau khi thoát `fixture.enqueue`. Parent của consumer sẽ thay đổi thế nào nếu server span vẫn đang hiện hành? Phép kiểm tra nào phát hiện sai khác?
3. Thiết kế ca kiểm tra carrier rỗng. Nêu kỳ vọng về root của consumer, số trace và việc không tái sử dụng context của công việc trước. Xét carrier của cả hai message đều rỗng, vẫn extract trên nền `Context()`; đầu ra là ba điều kiện kỳ vọng cho snapshot chứa cả các span HTTP gốc.
4. Giả sử thêm hai lần thử lại cho một công việc tổng hợp bị lỗi. Counter hiện tại sẽ phản ánh điều gì? Đề xuất cách tách số lần xử lý khỏi số việc nghiệp vụ hoàn tất mà không dùng ID làm metric label. Xét riêng công việc này, cả ba lần đều lỗi; nộp bảng phép đếm, điểm tăng, giá trị dự kiến và tập nhãn hữu hạn.
5. Đề xuất một ca kiểm tra startup thất bại sau khi đã tạo connection. Cần quan sát tài nguyên nào được đóng, và vì sao chỉ dựa vào `atexit` là chưa đủ? Lỗi xảy ra ngay sau đăng ký callback đóng connection, trước tạo cursor/client; nộp thứ tự thu hồi và danh sách tài nguyên chưa tạo.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Hai nhánh cùng thuộc một trace của `fixture.run`: mỗi nhánh có HTTPX `CLIENT` → WSGI `SERVER`, rồi server có query `CLIENT` và enqueue `PRODUCER`; consumer `CONSUMER` là con của producer tương ứng. Chỉ nhánh thành công có compute `INTERNAL` dưới consumer. Carrier chứa trace context của producer tại thời điểm enqueue. Span đã kết thúc không xóa mối quan hệ được mã hóa trong carrier; consumer có parent producer tương ứng, không cần giữ HTTP request mở.
2. Injection khi server đang hiện hành sẽ chụp server context thay vì producer. Trace ID có thể vẫn đúng, nên kiểm tra “cùng trace” chưa đủ; assertion consumer parent nằm trong tập producer span ID sẽ phát hiện lỗi.
3. Với `extract(carrier, context=Context())` và carrier rỗng, không có parent hợp lệ để tiếp nối. Consumer khởi tạo trace mới; không được nối vào span của việc trước chỉ vì hai lần xử lý dùng cùng worker. Hai consumer đều có `parent is None`, mỗi consumer có trace ID riêng, nên snapshot có ba trace ID phân biệt kể cả trace HTTP gốc.
4. Mỗi lần gọi `consume` tăng counter một lần. Ba lần thử là ba lần xử lý, không tự động là ba việc độc lập. Counter hiện tại có `error=3`; không có điểm `ok` nếu chưa ghi lần nào. Phép đếm số lần xử lý tăng cuối mỗi lần thử với `outcome` thuộc `{ok, error}`; phép đếm việc hoàn tất chỉ tăng khi trạng thái nghiệp vụ xác nhận thành công, nên ca này chưa có lần tăng. Dùng hai phép đếm có ý nghĩa khác nhau, quy định điểm tăng dựa trên trạng thái nghiệp vụ được kiểm soát; không hứa “exactly once” nhờ telemetry.
5. Đóng connection đã mở và shutdown các provider đã được tạo, kể cả khi chưa nhận request nào. Callback chạy ngược đăng ký: đóng connection → gỡ handler → đóng handler → shutdown meter provider → shutdown tracer provider → khôi phục propagator. Cursor/client/response chưa tạo nên không có đối tượng tương ứng để đóng. Đăng ký cleanup ngay sau mỗi bước thành công giúp không bỏ sót tài nguyên khi bước sau lỗi. Hook thoát tiến trình không thay cho teardown có thứ tự trong vòng đời ứng dụng hoặc kiểm thử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có tracer từ API chưa chứng minh span đã được lưu trong snapshot?
2. `propagate.inject` có gửi telemetry hay chỉ truyền context? Carrier có thay thế cơ chế xác thực không?
3. Vì sao `force_flush()` không thay thế việc đợi worker và không tương đương `shutdown()`?
4. `MemoryLogHandler` của fixture có phải OpenTelemetry Logs SDK không? Dấu hiệu nào cho phép nối log với span?
5. Vì sao giảm sampling trace không tự giảm counter, và vì sao không dùng `trace_id` làm nhãn metric?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. API cung cấp hợp đồng; SDK provider, sampler, processor và exporter mới quyết định ghi nhận/lưu span. Span phải kết thúc trước khi được lấy từ danh sách finished spans, nên chỉ tạo tracer hoặc nhận HTTP response chưa đủ.
2. `inject` mã hóa context hiện hành vào carrier để bên nhận khôi phục quan hệ trace, không xuất telemetry. Carrier không phải thông tin xác thực; processor/exporter và cơ chế xác thực có trách nhiệm riêng.
3. Flush xử lý tín hiệu đã chuyển vào pipeline, không đóng span còn mở hay hoàn tất công việc nghiệp vụ. Shutdown kết thúc pipeline; phải ngừng nhận việc và drain trước, rồi chỉ shutdown một lần theo vòng đời sở hữu.
4. Không. Handler dùng thư viện chuẩn giữ log trong danh sách và gắn `trace_id`/`span_id` của span hiện hành. Đây là log correlation; hai dòng log của fixture mang ID consumer tương ứng, không phải cấu hình OpenTelemetry Logs SDK.
5. Sampler điều khiển traces, còn counter được meter provider tổng hợp độc lập theo các lần ghi. `trace_id` có số giá trị tăng theo trace, làm số chuỗi metric tăng không giới hạn; fixture chỉ dùng `outcome` với hai giá trị `ok` và `error`.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ WSGI transport trong tiến trình, SQLite `:memory:` và exporter/reader bộ nhớ; không thêm listener, exporter mạng hoặc dữ liệu thật.
- [ ] Xác định một chủ sở hữu provider và một lớp instrumentation cho mỗi app/client/connection; không khởi tạo lại theo request hay message.
- [ ] Đối chiếu hai cặp HTTP client/server, hai query, hai producer và hai consumer; kiểm tra parent ID thay vì chỉ cùng trace ID.
- [ ] Carrier được tạo trong producer hiện hành và extract trên nền `Context()` theo từng message; có kỳ vọng riêng cho carrier rỗng.
- [ ] Nhánh lỗi giữ consumer `ERROR` và exception tổng hợp; hai log mang span ID consumer, không coi HTTP `202` là worker thành công.
- [ ] Counter dự kiến `ok=1`, `error=1`; histogram có tổng `count=2`, đơn vị giây và không cố định số mili giây.
- [ ] Metric labels chỉ dùng tập giá trị hữu hạn; resource, span và log không chứa bí mật, payload/header/body thật hoặc ID làm nhãn metric.
- [ ] Kết thúc span trước snapshot/flush, kiểm tra kết quả flush và shutdown đúng một lần; callback thu hồi cả tài nguyên đã tạo khi startup thất bại, khôi phục propagator cũ.

## Tổng kết

Tích hợp OpenTelemetry không kết thúc ở việc cài một package. Một cấu hình tốt có chủ sở hữu rõ, ranh giới span đúng, propagation tường minh ở chỗ chuyển công việc và teardown sau khi công việc thực sự dừng. HTTP server, HTTP client, worker và database phải cùng tham gia một mô hình có thể kiểm chứng.

Fixture trong bài cung cấp bằng chứng cần tìm: quan hệ parent đúng, một lỗi worker tổng hợp, hai lần xử lý được đếm, duration có đơn vị rõ và log mang đúng span ID. Tất cả được đối chiếu bằng bộ nhớ cục bộ, không cần gửi dữ liệu ra ngoài để chứng minh instrumentation và vòng đời đã được thiết kế đúng.

## Tài liệu tham khảo

1. [OpenTelemetry Python instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/) — Tra cách tạo span, ghi exception/status, tạo metric và cấu hình SDK trong ứng dụng Python.
2. [OpenTelemetry HTTPX instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/httpx/httpx.html) — Tra transport có telemetry, tham số provider và các lựa chọn instrumentation cho HTTP client để tránh bọc trùng.
3. [OpenTelemetry SQLite3 instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlite3/sqlite3.html) — Tra `instrument_connection`, cách dùng cursor và semantic conventions cho query span.
