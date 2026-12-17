# Thực hành trace xuyên HTTP đến producer, hàng đợi, worker và truy vấn cơ sở dữ liệu bằng truyền, trích xuất và khôi phục trace context

> **Trọng tâm bài học:** nối đúng quan hệ nhân quả từ client HTTP giả lập qua producer, message, worker đến truy vấn SQLite của cùng một fixture. **Nguyên tắc cốt lõi:** inject khi span gửi đang hiện hành, extract trên nền sạch rồi attach ở phía nhận, và luôn detach đúng token trong `finally` để không mượn hoặc rò context giữa các công việc.

## Mục tiêu học tập

- Phân biệt trace ID, span ID, parent span ID, context đang hoạt động và carrier truyền qua ranh giới.
- Chọn đúng thời điểm `inject`: bên trong span đại diện cho thao tác gửi HTTP hoặc publish message.
- Trích xuất bằng `extract` vào một context nền rỗng, kích hoạt context ở phía nhận và khôi phục chính xác bằng token trong `finally`.
- Kiểm tra quan hệ cha–con chứ không chỉ đếm span hoặc so trace ID bằng mắt.
- Chứng minh trường hợp thiếu context sinh root mới, kể cả khi trong tiến trình đang tồn tại span không liên quan.
- Đặt span bao quanh truy vấn có tham số, liên kết bản ghi log với span hiện hành và không đưa payload hay bí mật vào telemetry.

Một API Python có thể trả về “đã tiếp nhận” trước khi tác vụ nền truy vấn cơ sở dữ liệu. Nếu chỉ nhìn log theo thời gian, rất dễ ghép truy vấn của công việc này vào request khác. Mục tiêu của bài thuộc chương **Log và quan sát**, module **PYTHON_APPLICATION_DEVELOPMENT**, là giữ đúng quan hệ nhân quả qua từng ranh giới, đồng thời không để context của request hoặc công việc trước rò sang công việc sau.

Bài học gắn việc xây dựng ứng dụng Python với API, tác vụ nền, tích hợp lưu trữ và kiểm thử. Đây là một fixture tự chứa để hiểu cơ chế trước khi đưa nó vào middleware WSGI/ASGI hay thư viện hàng đợi. Không triển khai dịch vụ web, broker hoặc hệ thống giám sát thật trong bài này.

> **Phạm vi thực hành:** mọi thành phần thuộc cùng một fixture do người học kiểm soát, nằm trong một tiến trình và chỉ sử dụng dữ liệu tổng hợp. “HTTP” là lời gọi hàm với header dạng từ điển; hàng đợi là bộ nhớ; SQLite dùng `:memory:`; span được giữ trong bộ nhớ. Không gửi request mạng, không mở cổng, không kết nối dịch vụ đang hoạt động, không dùng exporter mạng, không dò hệ thống và không lấy hay sửa trace ID của bên khác. Các kết quả dưới đây là kỳ vọng để tự đối chiếu, không phải báo cáo đã thực thi mã.

## 1. Bối cảnh và kiến thức chuẩn bị

Cần biết context manager `with`, `try/finally`, JSON, hàm Python và truy vấn SQLite có placeholder. Mẫu mã chọn **CPython 3.12** và hai gói **`opentelemetry-api==1.38.0`, `opentelemetry-sdk==1.38.0`** làm mốc đọc API. Đây là mốc tái lập cho bài, không phải khẳng định đó là phiên bản mới nhất. Bản phát hành được công bố trong [release chính thức OpenTelemetry Python v1.38.0](https://github.com/open-telemetry/opentelemetry-python/releases/tag/v1.38.0).

Nếu chuẩn bị môi trường học, dùng môi trường ảo riêng và bộ phụ thuộc đã khóa của bài; không gắn auto-instrumentation hoặc cấu hình giám sát từ ứng dụng thật vào fixture. Không cần Flask, FastAPI, Celery, Redis, HTTP client, Collector hay tài khoản dịch vụ nào. Bài không yêu cầu thực hiện lệnh cài đặt hoặc chạy chương trình để hiểu và hoàn thành phần phân tích.

## 2. Mô hình: context ở đâu, quan hệ nào phải được giữ?

### 2.1 Bốn thứ không được đánh đồng

| Thành phần | Ý nghĩa trong bài | Không phải là |
|---|---|---|
| Trace ID | Định danh một cây thao tác có liên quan | Mã công việc nghiệp vụ, danh tính người dùng hoặc bằng chứng phân quyền |
| Span ID | Định danh một thao tác riêng trong trace | ID dùng chung cho mọi thao tác |
| Span context | Các định danh và thông tin phục vụ nối trace | Toàn bộ span đang ghi, đối tượng kết nối DB hay session đăng nhập |
| Carrier | Nơi mã hóa context để qua ranh giới, ở đây là header/properties dạng chuỗi | Bản sao đối tượng context Python |

Trong một tiến trình, `start_as_current_span` làm span mới trở thành span hiện hành trong phạm vi `with`. Nhưng message JSON không mang theo trạng thái thực thi của Python. Producer phải đưa một biểu diễn chuẩn vào properties; worker phải đọc biểu diễn đó trước khi tạo span xử lý. [Hướng dẫn propagation của OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/propagation/) trình bày hai thao tác `inject` và `extract` ở các đầu giao tiếp.

### 2.2 Cây nhân quả dự kiến

```text
fixture.http.send                 CLIENT, root của client fixture
└── fixture.http.handle           SERVER, nhận context từ header
    └── fixture.queue.publish     PRODUCER, context được chụp khi publish
        └── fixture.job.process   CONSUMER, nhận context từ properties
            └── fixture.storage.select  CLIENT, bao quanh truy vấn SQLite

fixture.unrelated                 INTERNAL, root độc lập dùng làm đối chứng
```

Sơ đồ Mermaid dưới đây chỉ nối năm span nghiệp vụ của ca `normal`; mỗi mũi tên biểu diễn quan hệ parent → child, không biểu diễn thời lượng chồng lấp. Root đối chứng `fixture.unrelated` ở cây trên không có cạnh parent đến các span này.

```mermaid
flowchart TD
    C["fixture.http.send — CLIENT"] -->|"headers: inject rồi extract"| H["fixture.http.handle — SERVER"]
    H -->|"context cục bộ"| P["fixture.queue.publish — PRODUCER"]
    P -->|"properties qua JSON: inject rồi extract"| W["fixture.job.process — CONSUMER"]
    W -->|"scope execute và fetchone"| D["fixture.storage.select — CLIENT"]
```

Worker được gọi **sau khi** scope HTTP và producer đã kết thúc. Điều này không làm quan hệ cha–con mất hiệu lực: trong mô hình một message của bài, worker là hệ quả của lần publish đó, không phải một lời gọi đồng bộ phải kết thúc cùng producer. Không giữ span HTTP mở để chờ worker.

`fixture.unrelated` cố ý đang hoạt động khi worker nhận message. Nếu worker vô tình dùng context hiện hành thay vì context của message hoặc nền sạch, cây có thể sai mà vẫn có đủ số span. Vì vậy đây là một đối chứng quan trọng.

Bài chỉ có một message mỗi lần, một lần xử lý và không fan-out, batch, retry hay xác nhận giao nhận thật. Mô hình parent trực tiếp được chọn cho phạm vi đó; không coi nó là sơ đồ bắt buộc của mọi broker hay mọi quy ước messaging.

### 2.3 Hợp đồng ở từng ranh giới

| Ranh giới | Nơi ghi context | Phía nhận làm gì? | Bằng chứng cần quan sát |
|---|---|---|---|
| Client fixture → HTTP handler | `headers` được tạo mới trong span CLIENT | Trích xuất trên nền rỗng, attach, tạo SERVER | Parent của SERVER bằng span ID của CLIENT |
| Handler → producer | Context hiện hành trong cùng scope Python | Tạo PRODUCER bên trong SERVER | PRODUCER là con của SERVER |
| Producer → message | `properties` mới, inject trong PRODUCER, rồi JSON hóa | Worker lấy properties từ message mới giải mã | Parent của CONSUMER bằng span ID của PRODUCER |
| Worker → storage | Context hiện hành trong scope CONSUMER | Tạo CLIENT bao quanh `execute` và `fetchone` | Span truy vấn là con của CONSUMER |
| Kết thúc xử lý | Token do lần attach tương ứng trả về | Đóng span rồi detach trong `finally` | Context trước lời gọi được khôi phục cả khi có lỗi |

## 3. Chuẩn truyền và chính sách dữ liệu của fixture

### 3.1 Dùng propagator, không tự chế header

Bài chỉ dùng `TraceContextTextMapPropagator`, tức định dạng W3C Trace Context. `traceparent` mang định danh trace, định danh parent và cờ; `tracestate` là phần mở rộng tùy chọn. Không tự ghép chuỗi header, không đặt trước ID và không thay cờ để ép tham gia một trace khác. Hình dạng và cách xử lý header được quy định trong [W3C Trace Context Recommendation](https://www.w3.org/TR/2021/REC-trace-context-1-20211123/).

Trong mã nguồn [propagator ở tag v1.38.0](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-api/src/opentelemetry/trace/propagation/tracecontext.py), hai field này được xử lý bởi thư viện. Bài dùng đúng API đó, không viết parser thay thế. Parent thu được qua carrier có dấu `is_remote`, dù đường truyền ở đây được mô phỏng trong tiến trình.

Hai phép đối chứng âm chỉ **không inject** context của chính fixture tại một ranh giới. Chúng không gửi header hỏng, không giả mạo header của dịch vụ thật và không thử khả năng chấp nhận header của một endpoint bên ngoài.

### 3.2 Không baggage, không bí mật

Baggage là một kênh dữ liệu khác với Trace Context. Fixture không dùng propagator tổng hợp mặc định, không inject/extract baggage và không sao chép toàn bộ header. Carrier chỉ được có `traceparent` và `tracestate`; dữ liệu tổng hợp của bài không tạo `tracestate` riêng.

Danh sách dữ liệu được dùng rất nhỏ:

- Payload nghiệp vụ: `{"item_key": "fixture-001"}`.
- Hàng SQLite: khóa tổng hợp `fixture-001`, số lượng `7`.
- Log: tên sự kiện cố định, trace ID và span ID của span hiện hành.
- Span attribute: các nhãn `lab.*` cố định hoặc số dòng kết quả.

Không đưa token, cookie, thông tin tài khoản, email, nội dung request, nguyên message, chuỗi kết nối hoặc tham số SQL vào log hay span. Các khóa `lab.*` là quy ước riêng của bài, **không** phải tuyên bố về Semantic Conventions HTTP/messaging/DB của một phiên bản OpenTelemetry nào.

### 3.3 Nền sạch và khôi phục là hai việc khác nhau

Mẫu phía nhận là:

```python
parent_context = propagator.extract(carrier=carrier, context=otel_context.Context())
token = otel_context.attach(parent_context)
try:
    with tracer.start_as_current_span("operation"):
        trace.get_current_span().set_attribute("lab.receiver.active", True)
finally:
    otel_context.detach(token)
```

- `Context()` xác định rõ nền dùng khi trích xuất. Khi carrier không có context, không lấy span của tác vụ khác làm cha.
- `attach` làm context đã trích xuất trở thành hiện hành trong đơn vị thực thi này.
- Thoát `with` kết thúc span con và trả về context đã attach.
- `detach(token)` trả lại context **trước attach**, không phải một context rỗng tùy ý.

Đây là vòng đời token theo [API context của OpenTelemetry Python](https://opentelemetry-python.readthedocs.io/en/stable/api/context.html). Token phải được ghép với đúng lần attach trong cùng luồng thực thi; không lưu token trong message hoặc dùng lại cho công việc khác. Khi chuyển sang async/thread về sau, phải thiết kế lại ranh giới thực thi và việc khôi phục tại đó, không mang token từ thread này sang thread khác.

## 4. Sản phẩm mẫu: fixture đầy đủ để đọc và phân tích

Đoạn mã dưới đây độc lập với dịch vụ bên ngoài. Các hàm kiểm tra thể hiện đặc tả kỳ vọng; tài liệu này không khẳng định đã chạy chúng. Toàn bộ đoạn Python thuộc cùng một ví dụ.

**Kịch bản đầu-cuối:** client fixture gửi body tổng hợp `{"item_key": "fixture-001"}`; handler trả `{"accepted": True}` sau khi đưa một envelope JSON vào hàng đợi bộ nhớ. Sau khi HTTP đã đóng scope, worker lấy envelope, đọc dòng SQLite `fixture-001` có `quantity = 7`, rồi khôi phục context của `fixture.unrelated` đang bao quanh lời gọi. Sản phẩm là toàn bộ mã fixture dưới đây cùng hợp đồng đầu ra ở mục 6: ca thành công trả `7`, có sáu span và sáu log đúng chủ sở hữu, không có tác động mạng.

**Nhánh biên/ngoại lệ:** lần lượt không truyền context tại HTTP hoặc queue thì bên nhận phải tạo root sạch; ca `worker-error` ném lỗi tổng hợp sau truy vấn, chỉ worker mang ERROR và vẫn khôi phục ambient. Bốn ca được tách riêng, không gộp span hay ID của các ca thành một trace. Các đầu ra này là dự kiến từ phân tích tĩnh, không phải kết quả đã chạy.

Thiết kế có chủ ý:

1. Mỗi ca tạo provider riêng, lấy tracer trực tiếp, không thay global provider.
2. Resource khai báo trực tiếp chỉ chứa tên fixture, không chạy resource detector.
3. `SimpleSpanProcessor` chuyển span đã đóng cho exporter trong bộ nhớ. Không có OTLP, console exporter, batch thread hay endpoint xuất dữ liệu.
4. Các đối tượng message được JSON hóa trước khi vào `deque`, ngăn việc vô tình dựa vào một tham chiếu context Python còn sống.
5. Cơ sở dữ liệu tạo bằng `sqlite3.connect(":memory:")`; Python mô tả cơ chế này trong [tài liệu sqlite3 của Python 3.12](https://docs.python.org/3.12/library/sqlite3.html). Scope `execute` và `fetchone` cùng nằm trong span truy vấn; kết nối được đóng rõ ràng.

```python
from collections import deque
import json
import sqlite3

from opentelemetry import baggage
from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator,
)


PROPAGATOR = TraceContextTextMapPropagator()
ALLOWED_FIELDS = {"traceparent", "tracestate"}


class FixtureFailure(RuntimeError):
    pass


class Fixture:
    def __init__(self):
        self.queue = deque()
        self.logs = []
        self.exporter = InMemorySpanExporter()
        self.provider = TracerProvider(
            sampler=ALWAYS_ON,
            resource=Resource({"service.name": "trace-context-fixture"}),
            shutdown_on_exit=False,
        )
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.provider.get_tracer("lesson.trace-context", "1.0")
        self.db = sqlite3.connect(":memory:")
        self.db.execute(
            "CREATE TABLE items (item_key TEXT PRIMARY KEY, quantity INTEGER)"
        )
        self.db.execute("INSERT INTO items VALUES (?, ?)", ("fixture-001", 7))
        self.db.commit()

    def emit(self, event):
        # Chỉ giữ log tổng hợp trong list, không ghi file hoặc gửi ra ngoài.
        span_context = trace.get_current_span().get_span_context()
        self.logs.append({
            "event": event,
            "trace_id": f"{span_context.trace_id:032x}" if span_context.is_valid else None,
            "span_id": f"{span_context.span_id:016x}" if span_context.is_valid else None,
        })

    def post(self, include_http_context=True, include_queue_context=True):
        with self.tracer.start_as_current_span(
            "fixture.http.send", kind=SpanKind.CLIENT
        ):
            headers = {}
            if include_http_context:
                PROPAGATOR.inject(carrier=headers)
            assert set(headers) <= ALLOWED_FIELDS
            before = otel_context.get_current()
            # JSON ở đây chỉ mô phỏng body HTTP, không mở socket.
            body = json.loads(json.dumps({"item_key": "fixture-001"}))
            result = self.handle_http(dict(headers), body, include_queue_context)
            assert otel_context.get_current() is before
            return result

    def handle_http(self, headers, body, include_queue_context):
        parent = PROPAGATOR.extract(
            carrier=headers, context=otel_context.Context()
        )
        token = otel_context.attach(parent)
        try:
            assert not baggage.get_all()
            with self.tracer.start_as_current_span(
                "fixture.http.handle", kind=SpanKind.SERVER
            ):
                self.emit("http.accepted")
                self.publish(body, include_queue_context)
                return {"accepted": True}
        finally:
            otel_context.detach(token)

    def publish(self, body, include_context):
        with self.tracer.start_as_current_span(
            "fixture.queue.publish",
            kind=SpanKind.PRODUCER,
            attributes={"lab.queue.name": "fixture-jobs"},
        ):
            properties = {}
            if include_context:
                PROPAGATOR.inject(carrier=properties)
            assert set(properties) <= ALLOWED_FIELDS
            envelope = {"properties": properties, "body": body}
            self.queue.append(json.dumps(envelope))
            self.emit("queue.enqueued")

    def storage_read(self, item_key):
        with self.tracer.start_as_current_span(
            "fixture.storage.select",
            kind=SpanKind.CLIENT,
            attributes={"lab.storage.system": "sqlite", "lab.storage.operation": "SELECT"},
        ) as span:
            row = self.db.execute(
                "SELECT quantity FROM items WHERE item_key = ?", (item_key,)
            ).fetchone()
            span.set_attribute("lab.db.rows", int(row is not None))
            self.emit("storage.read")
            return None if row is None else row[0]

    def consume(self, fail_after_query=False):
        envelope = json.loads(self.queue.popleft())
        properties = envelope["properties"]
        assert set(properties) <= ALLOWED_FIELDS
        parent = PROPAGATOR.extract(
            carrier=properties, context=otel_context.Context()
        )
        token = otel_context.attach(parent)
        try:
            assert not baggage.get_all()
            with self.tracer.start_as_current_span(
                "fixture.job.process", kind=SpanKind.CONSUMER
            ):
                self.emit("job.started")
                quantity = self.storage_read(envelope["body"]["item_key"])
                if fail_after_query:
                    # Thông điệp cố định, không dùng dữ liệu ngoài fixture.
                    raise FixtureFailure("synthetic worker failure")
                self.emit("job.finished")
                return quantity
        finally:
            otel_context.detach(token)

    def close(self):
        try:
            self.db.close()
        finally:
            self.provider.shutdown()


def assert_child(child, parent, remote=False):
    assert child.parent is not None
    assert child.parent.span_id == parent.context.span_id
    assert child.context.trace_id == parent.context.trace_id
    assert child.parent.is_remote == remote


def assert_evidence(spans, logs, http_context, queue_context, failed):
    expected_names = {
        "fixture.http.send", "fixture.http.handle", "fixture.queue.publish",
        "fixture.job.process", "fixture.storage.select", "fixture.unrelated",
    }
    by_name = {span.name: span for span in spans}
    assert set(by_name) == expected_names
    assert len(spans) == len(expected_names)
    assert len({span.context.span_id for span in spans}) == len(spans)
    assert all(span.end_time is not None for span in spans)

    client = by_name["fixture.http.send"]
    server = by_name["fixture.http.handle"]
    producer = by_name["fixture.queue.publish"]
    worker = by_name["fixture.job.process"]
    storage = by_name["fixture.storage.select"]
    ambient = by_name["fixture.unrelated"]
    assert client.parent is None
    assert ambient.parent is None

    if http_context:
        assert_child(server, client, remote=True)
    else:
        assert server.parent is None
        assert server.context.trace_id != client.context.trace_id
    assert_child(producer, server)

    if queue_context:
        assert_child(worker, producer, remote=True)
    else:
        assert worker.parent is None
        assert worker.context.trace_id != producer.context.trace_id
    assert_child(storage, worker)
    assert ambient.context.trace_id not in {
        client.context.trace_id, server.context.trace_id, worker.context.trace_id
    }
    assert storage.attributes["lab.db.rows"] == 1
    assert storage.status.status_code != StatusCode.ERROR
    assert (worker.status.status_code == StatusCode.ERROR) == failed

    event_owners = {
        "http.accepted": server,
        "queue.enqueued": producer,
        "job.started": worker,
        "storage.read": storage,
        "ambient.restored": ambient,
    }
    if not failed:
        event_owners["job.finished"] = worker
    assert len(logs) == len(event_owners)
    assert {record["event"] for record in logs} == set(event_owners)
    for record in logs:
        owner = event_owners[record["event"]]
        assert record["trace_id"] == f"{owner.context.trace_id:032x}"
        assert record["span_id"] == f"{owner.context.span_id:016x}"


def run_case(http_context=True, queue_context=True, fail_worker=False):
    outside = otel_context.get_current()
    root_token = otel_context.attach(otel_context.Context())
    fixture = None
    try:
        fixture = Fixture()
        assert fixture.post(http_context, queue_context) == {"accepted": True}
        assert len(fixture.queue) == 1
        # HTTP/producer đã kết thúc. Tạo một context không liên quan.
        with fixture.tracer.start_as_current_span("fixture.unrelated"):
            saved = otel_context.get_current()
            caught = False
            quantity = None
            try:
                quantity = fixture.consume(fail_after_query=fail_worker)
            except FixtureFailure:
                caught = True
            finally:
                assert otel_context.get_current() is saved
            assert caught == fail_worker
            if not fail_worker:
                assert quantity == 7
            fixture.emit("ambient.restored")
        assert not trace.get_current_span().get_span_context().is_valid
        assert not fixture.queue
        # Chỉ đọc sau khi tất cả scope span đã đóng.
        spans = fixture.exporter.get_finished_spans()
        logs = list(fixture.logs)
        assert_evidence(spans, logs, http_context, queue_context, fail_worker)
        return spans, logs
    finally:
        try:
            if fixture is not None:
                fixture.close()
        finally:
            otel_context.detach(root_token)
            assert otel_context.get_current() is outside


if __name__ == "__main__":
    cases = [
        ("normal", {}),
        ("without-http-context", {"http_context": False}),
        ("without-queue-context", {"queue_context": False}),
        ("worker-error", {"fail_worker": True}),
    ]
    for name, options in cases:
        spans, logs = run_case(**options)
        print(f"{name}: invariants-ok spans={len(spans)} logs={len(logs)}")
```

API `InMemorySpanExporter.get_finished_spans()` và hành vi chỉ giữ span trong bộ nhớ được xác định trong [mã nguồn exporter v1.38.0](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py). `SimpleSpanProcessor` chuyển trực tiếp span đã kết thúc tới exporter theo [tài liệu SDK export](https://opentelemetry-python.readthedocs.io/en/stable/sdk/trace.export.html). Vì thế fixture không cần `sleep` để đợi batch; điều này không có nghĩa mọi exporter đều đồng bộ như vậy.

Mã dùng API SDK của [tag v1.38.0](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py), gồm local `TracerProvider`, sampler `ALWAYS_ON`, `shutdown_on_exit=False` và context manager span. Nếu dùng phiên bản khác, cần đối chiếu API và khóa phụ thuộc lại. Không đổi sang một gói exporter mạng để làm cho ví dụ “giống production”.

## 5. Đọc đường đi của context trong mẫu

### Bước A: client sinh context, handler tiếp nhận

CLIENT là root vì `run_case` bắt đầu trong context rỗng. Header chỉ được inject sau khi CLIENT đã trở thành span hiện hành. `handle_http` không mặc nhiên dùng CLIENT đang hoạt động trên call stack; nó xây nền riêng qua `extract(carrier=headers, context=otel_context.Context())`, rồi attach.

Nhờ đó, một lời gọi hàm đồng bộ vẫn kiểm tra được hợp đồng truyền context của hai đầu giao tiếp. Nếu bỏ header, SERVER phải trở thành root mới dù CLIENT vẫn đang hoạt động ở phía gọi. Khi handler kết thúc, token khôi phục lại CLIENT để phần còn lại của scope client không bị thay cha.

### Bước B: producer chụp đúng context tại lúc publish

Properties được tạo và inject bên trong PRODUCER. Nếu inject trước khi mở PRODUCER, worker có thể làm con của SERVER và bỏ qua publish trong cây nhân quả. Hai span vẫn cùng trace nhưng quan hệ sai. Đây là lý do phép kiểm tra phải so parent span ID.

Message chỉ chứa chuỗi JSON và các field của envelope. Không đưa `Span`, `Context`, token attach, tracer hoặc kết nối DB vào message. Cách này cũng giúp phát hiện một lỗi thường bị che khuất khi dùng mock: hai bên đang vô tình dùng chung đối tượng trong RAM thay vì thực sự truyền carrier.

### Bước C: worker tách công việc khỏi ambient context

Worker giải mã message và trích xuất properties vào nền sạch trước khi tạo CONSUMER. Việc attach nằm ngoài `with` của span xử lý; detach nằm ngoài và sau scope đó. Cùng một cấu trúc được giữ cho đường thành công và đường ném `FixtureFailure`.

`fixture.unrelated` không phải parent dự phòng. Nó chỉ kiểm tra rằng:

1. Context message thắng context tình cờ đang hoạt động.
2. Khi message không có context, worker bắt đầu trace riêng, không làm con của `fixture.unrelated`.
3. Sau xử lý, context hiện hành trở lại đúng `saved`, không còn là worker hoặc remote parent của message.

Không thay `finally` bằng một lệnh detach chỉ ở cuối nhánh thành công. Cũng không “dọn” bằng cách attach thêm `Context()` mà không trả token, vì như vậy không khôi phục trạng thái trước lời gọi.

### Bước D: storage span nối công việc với truy vấn

`storage_read` được gọi trong scope CONSUMER nên CLIENT truy vấn nhận worker làm parent. Span bao gồm cả thực thi và lấy dòng kết quả; nhãn số dòng được ghi trước khi đóng span. Lệnh SQL dùng placeholder `?` và tuple tham số, không nội suy chuỗi.

Ở đây ta instrument thủ công quanh thao tác DB. Không có trace header được gửi vào SQL, không thêm trace ID vào comment SQL và không coi SQLite là một dịch vụ trace riêng. Một resource duy nhất mô tả tiến trình fixture; các vai trò khác nhau được biểu diễn bằng tên và kind của span. Khi dùng DB instrumentation tự động trong một ứng dụng khác, cần tránh tạo thêm một span thủ công trùng cùng thao tác.

### Bước E: lỗi worker không biến thành lỗi HTTP trong quá khứ

Ca lỗi ném exception sau khi truy vấn đã thành công. Worker span là ERROR; truy vấn không thành ERROR; các span HTTP/producer đã kết thúc trước lỗi này. Không sửa ngược trạng thái HTTP thành lỗi chỉ để mọi span cùng màu.

Việc exception thoát khỏi context manager span khiến SDK ghi nhận lỗi theo API được chọn. Nội dung exception của ví dụ là chuỗi cố định, không lấy từ payload. Trong ứng dụng có dữ liệu thật, exception và stack trace cũng cần chính sách lọc dữ liệu; không mặc nhiên cho rằng chỉ bỏ payload khỏi log là đủ an toàn.

## 6. Kỳ vọng quan sát và bằng chứng nghiệm thu

### 6.1 Không chấm bằng giá trị ID cố định

ID do SDK sinh thay đổi giữa các lần. Không chụp một ID từ tài liệu rồi yêu cầu bản thực hành trùng ID đó. Chỉ so các bất biến giữa các span của cùng một ca.

| Ca | Quan hệ tại HTTP | Quan hệ tại queue | Worker/DB | Kết quả context |
|---|---|---|---|---|
| `normal` | SERVER là con remote của CLIENT | CONSUMER là con remote của PRODUCER | Chung trace với upstream; DB là con worker | Trả đúng ambient rồi về nền sạch của ca |
| `without-http-context` | SERVER là root mới | Queue vẫn nối PRODUCER → CONSUMER | Theo trace của SERVER mới, không theo CLIENT | Handler không mượn CLIENT trên call stack |
| `without-queue-context` | HTTP nối bình thường | Worker là root mới | DB theo worker; khác trace producer và ambient | Worker không mượn context của công việc ngoài |
| `worker-error` | HTTP nối bình thường | Queue nối bình thường | Worker ERROR, DB đã thành công | `finally` vẫn khôi phục đúng ambient |

Các ca dùng sampler luôn ghi để phép kiểm tra không bị sampling làm mất span. Đây là lựa chọn cho fixture nhỏ, không phải khuyến nghị ghi mọi trace của ứng dụng thật. Bài không kiểm tra việc thay đổi cờ sampled hay khả năng điều khiển sampling của hệ thống bên ngoài.

Nếu các bất biến của mẫu được thỏa mãn, bốn dòng tóm tắt **dự kiến** là:

```text
normal: invariants-ok spans=6 logs=6
without-http-context: invariants-ok spans=6 logs=6
without-queue-context: invariants-ok spans=6 logs=6
worker-error: invariants-ok spans=6 logs=5
```

Số span giống nhau ở cả bốn ca. Do đó `spans=6` riêng lẻ không chứng minh truyền context đúng. Ca lỗi thiếu `job.finished`, nhưng vẫn có `ambient.restored`. Thứ tự span trong exporter là thứ tự hoàn thành, không phải một cây đã được sắp xếp; luôn tra theo tên trong fixture một message này.

### 6.2 Gói bằng chứng tối thiểu

Khi tự trình bày lời giải, nộp một bản phân tích với:

- Sơ đồ cây cho ca bình thường và hai sơ đồ bị tách trace khi thiếu context.
- Bảng `span name`, `trace_id`, `span_id`, `parent_span_id`, `kind`, `status` được mô tả hoặc thu từ chính fixture, không từ telemetry bên ngoài.
- Lập luận hoặc kết quả assert cho parent remote ở hai điểm extract, parent local tại producer/DB và tính độc lập của ambient.
- Chỉ rõ hai `finally` ở handler và worker, thêm bằng chứng khôi phục sau lỗi.
- Một log trong scope worker, một log trong scope storage và một log sau khi khôi phục ambient. Giải thích vì sao trace ID có thể giống nhau nhưng span ID khác nhau.
- Xác nhận không có baggage, payload, bí mật, URL đích hoặc exporter mạng trong dữ liệu quan sát.

Nếu chỉ phân tích mà không chạy fixture, ghi rõ “phân tích tĩnh, chưa thực thi”. Không biến các dòng kỳ vọng thành biên bản thực nghiệm.

## Lỗi thường gặp và cách sửa

Chẩn đoán bằng hợp đồng, không bằng suy đoán: chỉ đọc cấu trúc fixture và đối chiếu các bất biến, không dò dịch vụ bên ngoài.

| Hiện tượng trong chính fixture | Giả thuyết nguyên nhân | Hệ quả thực tế | Vị trí đọc trước | Cách sửa trong phạm vi bài |
|---|---|---|---|---|
| HTTP span nối, worker lại là root ở ca `normal` | Không inject hoặc properties bị bỏ khỏi envelope | Mất quan hệ nhân quả qua hàng đợi dù xử lý nghiệp vụ thành công | Trong scope `fixture.queue.publish` và lúc JSON hóa | Giữ properties do propagator tạo trong message |
| Worker cùng trace nhưng parent là SERVER | Inject quá sớm | Cây bỏ qua thao tác publish; chỉ so trace ID sẽ chấm sai | Vị trí inject so với lúc mở PRODUCER | Inject khi PRODUCER đang hiện hành |
| Worker là con của ambient khi message không có context | Không kích hoạt context nền sạch ở phía nhận | Công việc không liên quan bị ghép nhầm vào trace của ambient | `extract`, `attach`, lúc bắt đầu CONSUMER | Trích xuất trên `Context()`, attach trước tạo span |
| Log `ambient.restored` mang span ID của worker/remote parent | Thiếu detach hoặc scope đảo thứ tự | Log sau xử lý bị quy sai chủ sở hữu, ảnh hưởng công việc tiếp theo | `finally` và token được dùng | Đóng scope span, detach đúng token trong cùng lời gọi |
| Ca lỗi mất khả năng khôi phục context | Chỉ dọn ở nhánh thành công | Đường thành công có vẻ đúng nhưng exception làm rò context | Nhánh exception của worker | Dùng `finally`, không nuốt lỗi để làm xanh kiểm thử |
| DB span đứng riêng hoặc là con ambient | Truy vấn nằm ngoài scope xử lý | Không gắn được truy vấn với công việc đã yêu cầu nó | Lời gọi `storage_read` | Giữ truy vấn trong CONSUMER và đo đúng scope DB |
| Không có span được giữ | SDK bị tắt trong môi trường hoặc dùng tracer khác | Không có bằng chứng để kết luận các quan hệ đã đúng | Local provider, sampler, processor và scope đã đóng chưa | Dùng môi trường fixture sạch; không dò endpoint xuất dữ liệu |
| Nhiều span hơn dự kiến | Đã ghép auto-instrumentation hoặc lặp lời gọi | Phép nhóm theo tên có thể ghi đè span và che lần xử lý thừa | Cấu hình bài và số message | Trở về fixture thủ công một message, không sửa phép đếm để che lỗi |

Không “sửa” trace đứt bằng cách đổi nhãn log cho cùng trace ID hoặc ghép các trace khác nhau trong báo cáo. Sửa tại nơi inject/extract bị thiếu và kiểm tra lại quan hệ. ID trong log phải được đọc từ span hiện hành ở thời điểm phát log, không được cache từ request đầu tiên.

## Bài thực hành

Các bài dưới đây độc lập, dùng chính dữ kiện đã nêu và nộp sản phẩm phân tích tĩnh; không yêu cầu chạy mã. Chỉ xét fixture do mình kiểm soát với dữ liệu tổng hợp. Không thay endpoint hoặc broker của một ứng dụng đang chạy vào ví dụ.

### Bài tập 1: dự đoán trước khi xem đáp án

Vẽ cây của từng ca ở mục 6. Với ca thiếu HTTP context, ghi rõ có bao nhiêu root và worker thuộc root nào. Với ca thiếu queue context, giải thích tại sao ambient không được trở thành parent mặc dù đang hoạt động lúc nhận message.

### Bài tập 2: sửa lập luận sai

Một bạn nói: “Tất cả log có cùng trace ID và đủ sáu span, vậy bài đã đúng.” Hãy đưa ra hai lỗi trong fixture vẫn có thể qua được cách chấm thô đó, rồi chỉ ra assert nào trong mẫu phát hiện chúng. Đầu vào là ca `normal` và hai thay đổi độc lập: inject trước PRODUCER; bỏ detach của worker. Đầu ra là bảng hai hàng gồm lỗi, quan hệ hoặc log bị sai và phép kiểm tra bắt lỗi; đồng thời nhận xét phát biểu “tất cả log” có đúng với ambient không.

### Bài tập 3: kiểm tra phạm vi khôi phục

Viết phần giải thích theo thứ tự sau cho ca lỗi:

1. Context đang hoạt động ngay trước `consume`.
2. Context sau `attach(parent)`.
3. Context bên trong scope CONSUMER.
4. Context khi đã thoát `with` vì exception nhưng trước detach.
5. Context sau `finally` của worker.

Không chỉ trả lời “đã xóa context”. Cần phân biệt khôi phục về remote parent tạm thời với khôi phục về ambient ban đầu.

### Bài tập 4: hai công việc liên tiếp không lẫn trace

Thiết kế mở rộng **trên giấy hoặc trên bản sao offline** cho hai message A và B do fixture tự tạo. A có context từ producer của nó; B không có properties trace. A cố ý lỗi sau truy vấn; B vẫn được xử lý tiếp theo.

Nêu tối thiểu bốn assert cần bổ sung để chứng minh B là root sạch và log B không mang trace/span ID của A. Không dùng ID hard-code. Nếu giữ nhiều span có cùng tên, không dùng từ điển `by_name` của mẫu để đại diện tất cả: nhóm bằng mối liên hệ của chính các message tổng hợp hoặc kết quả từng lần xử lý.

## Câu hỏi tự kiểm tra

1. `SpanContext` có thay thế được đối tượng span đang ghi sự kiện không? Vì sao chỉ truyền carrier chuỗi qua message?
2. Vì sao parent sau khi extract ở HTTP và queue mang `is_remote=True`, dù fixture chỉ dùng lời gọi hàm và bộ nhớ?
3. Chỉ chọn `TraceContextTextMapPropagator` đã đủ để khẳng định mọi telemetry không chứa bí mật chưa? Còn phải kiểm soát những nơi nào?
4. Vì sao không dùng thứ tự `get_finished_spans()` làm thứ tự cha–con của cây trace?
5. `SimpleSpanProcessor` cùng bộ thu trong bộ nhớ giải quyết việc chờ batch trong fixture như thế nào, và có suy rộng được sang exporter khác không?
6. Trace ID có thể thay thế xác thực hoặc idempotency key để chống xử lý trùng không? Nêu sự khác nhau về mục đích.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1:** ca bình thường có root CLIENT và root ambient; chuỗi nghiệp vụ là CLIENT → SERVER → PRODUCER → CONSUMER → DB. Thiếu HTTP context tạo thêm root SERVER; PRODUCER, CONSUMER và DB nối theo SERVER đó, CLIENT thành trace riêng. Thiếu queue context có root CLIENT, root worker và root ambient; DB theo worker. Ca worker lỗi giữ cây như ca bình thường nhưng worker mang ERROR, DB không mang ERROR. Việc worker dùng nền sạch khi extract và thực sự attach nền đó là phần ngăn ambient nhận nhầm công việc.

**Bài 2:** ngay cả ca đúng cũng không có “tất cả log cùng trace ID”, vì `ambient.restored` thuộc trace độc lập. Nếu người chấm chỉ nhìn số span và ID chung của log nghiệp vụ thì vẫn bỏ sót hai lỗi sau:

| Lỗi độc lập | Bằng chứng bị sai | Phép kiểm tra phát hiện |
|---|---|---|
| Inject ở SERVER trước PRODUCER | Worker vẫn cùng trace nghiệp vụ nhưng parent trỏ SERVER thay vì PRODUCER | `assert_child(worker, producer, remote=True)` so cả parent span ID, không chỉ trace ID |
| Bỏ detach của worker | Sau `with` còn remote parent của message thay vì ambient; `ambient.restored` có ID sai nếu vẫn phát log | `otel_context.get_current() is saved` thất bại; đối chiếu `event_owners` cũng phát hiện log khôi phục không thuộc ambient |

So parent span ID, kiểm tra `is_remote`, so context trước/sau và so chủ sở hữu từng log phát hiện được những lỗi mà phép đếm hoặc trace ID chung không phát hiện. Đây là hai phân tích tĩnh riêng, không phải yêu cầu thực thi fixture bị sửa.

**Bài 3:** trước consume là ambient; sau attach là parent nhận từ message; trong scope là CONSUMER; khi thoát scope do exception thì về parent nhận từ message; detach trả về ambient. Ở ca không có queue context, vị trí parent nhận từ message được thay bằng nền không có span hợp lệ. Sau khi thoát scope ambient, ca thử trở lại nền sạch; cuối `run_case`, token ngoài cùng trả context của người gọi. Hai lần khôi phục khác nhau vì scope span và scope attach có hai trạng thái trước đó khác nhau.

**Bài 4:** các bằng chứng hợp lý gồm: worker B không có parent; trace B khác trace A và khác ambient; DB B có parent bằng worker B; log B dùng ID của span B tương ứng; context sau cả A lỗi và B thành công bằng context trước từng lần gọi. Không suy luận tính sạch chỉ từ việc B xử lý được giá trị `7`. Nộp bảng các bất biến đó và nhóm span/log theo từng message tổng hợp hoặc kết quả từng lần xử lý, thay vì từ điển chỉ có tên span: cả A và B đều tạo `fixture.job.process` nên tên không phân biệt được hai lần.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Không. `SpanContext` chứa định danh và metadata để nối trace, không phải đối tượng span ghi attribute hay sự kiện. Carrier chuỗi đi qua JSON mô phỏng ranh giới truyền dữ liệu và tránh chia sẻ ngầm trạng thái Python sống.
2. `is_remote` biểu thị parent được nhận qua propagator ở ranh giới logic, không phải phép đo khoảng cách mạng. Hai lần extract tạo remote parent; các span tạo trực tiếp trong scope Python như PRODUCER và DB có parent local.
3. Chưa đủ. Không dùng baggage chỉ bỏ một kênh truyền; vẫn phải giới hạn header/properties, attribute, log, exception và stack trace. Vì vậy bài dùng allowlist carrier, sự kiện cố định và lỗi tổng hợp, không ghi body hay tham số SQL.
4. Bộ thu nhận span khi chúng kết thúc; một span con có thể kết thúc trước span cha. Muốn dựng cây phải dùng cặp span ID và parent span ID cùng trace ID, không dựa trên vị trí trong danh sách.
5. Processor chuyển span vừa đóng trực tiếp vào bộ thu trong bộ nhớ, nên sau khi đóng các scope không cần `sleep` đợi luồng batch. Đây là cấu hình cụ thể của fixture; không kết luận exporter hoặc processor khác cũng đồng bộ.
6. Không. Trace ID liên kết telemetry để quan sát, không xác minh ai được phép làm gì và không lưu quyết định chống lặp của nghiệp vụ. Xác thực/phân quyền và cơ chế idempotency vẫn là các hợp đồng riêng, ngoài phạm vi fixture này.

</details>

## 7. Thang đánh giá riêng của bài: 10 điểm

| Tiêu chí | Điểm | Bằng chứng đạt |
|---|---:|---|
| Mô hình nhân quả đúng | 2 | Đủ năm thao tác nghiệp vụ, parent chính xác, hiểu ambient độc lập |
| Carrier và thời điểm inject | 2 | Header/properties mới, chuẩn W3C, inject trong đúng CLIENT/PRODUCER, message JSON |
| Tiếp nhận trên nền sạch | 2 | Hai phía nhận extract trên nền rỗng; cả hai ca thiếu context tạo root phù hợp |
| Khôi phục và lỗi | 2 | Token theo đúng scope, `finally`, ca lỗi không rò context, không đổi lỗi đã xảy ra thành thành công |
| Bằng chứng và giới hạn dữ liệu | 2 | So parent/trace/log đúng ca; chỉ fixture tổng hợp, không baggage/bí mật/mạng; phân biệt kỳ vọng và kết quả chạy |

Một lời giải có quan hệ trace đẹp nhưng gửi dữ liệu thật ra ngoài hoặc dùng trace ID của người khác không đáp ứng phạm vi bài. Một lời giải không chứng minh khôi phục sau lỗi cũng chưa chứng minh worker có thể xử lý an toàn công việc kế tiếp.

## Checklist trước khi xuất bản

- [ ] Bản phân tích ghi rõ dữ liệu tổng hợp, một tiến trình, không mạng và chưa thực thi nếu chỉ đọc mã.
- [ ] Ca `normal` có đủ năm span nghiệp vụ với bốn cạnh parent đúng và một root ambient độc lập.
- [ ] `headers` và `properties` được tạo mới; inject diễn ra bên trong CLIENT và PRODUCER tương ứng.
- [ ] Carrier chỉ chứa `traceparent` hoặc `tracestate`; không có baggage, token attach hay đối tượng Python sống trong envelope.
- [ ] Cả handler và worker đều extract trên `Context()` rồi attach trước khi tạo span nhận.
- [ ] Hai ca bỏ context tạo root mới đúng ranh giới; worker không nhận ambient làm parent dự phòng.
- [ ] Mỗi token attach được detach đúng trong `finally`, sau khi đóng scope span; đường lỗi cũng khôi phục đúng context đã lưu.
- [ ] Span DB bao quanh cả `execute` và `fetchone`, là con worker; truy vấn dùng placeholder và không ghi tham số vào telemetry.
- [ ] Các log được đối chiếu với span hiện hành theo sự kiện; `ambient.restored` trở về span ambient, không chỉ trùng trace ID nghiệp vụ.
- [ ] Ca lỗi chỉ đặt worker ERROR sau truy vấn thành công; không sửa ngược kết quả HTTP hoặc trạng thái DB.
- [ ] Kết luận dựa vào parent ID, trace ID và trạng thái; không hard-code ID, không chỉ chấm số span hoặc thứ tự hoàn thành.
- [ ] Phần trình bày không thêm exporter mạng, endpoint, thông tin bí mật hoặc kết quả chạy chưa có bằng chứng.

## 8. Giới hạn của kết luận và bước áp dụng về sau

Fixture chứng minh cơ chế tuần tự cho hai lần truyền carrier và scope truy vấn trong ứng dụng Python. Nó không chứng minh middleware WSGI/ASGI thật, thư viện HTTP thật, serializer của broker, retry, ack, timeout, pool DB, concurrency hoặc exporter production đã được cấu hình đúng.

Các điểm cần giữ khi thiết kế một tích hợp khác:

- Xác định rõ ai instrument HTTP/queue/DB để tránh span trùng. Chỉ một lớp chịu trách nhiệm cho mỗi ranh giới đã chọn.
- Chỉ tạo context hiện hành trong phạm vi request hoặc lần xử lý; không đặt context công việc vào biến toàn cục dùng chung.
- Không dùng trace ID thay xác thực, phân quyền, idempotency key hoặc message ID. Trace cũng không bảo đảm giao nhận đúng một lần.
- Không dùng thời lượng PRODUCER thay thời gian chờ hàng đợi, hoặc cộng mọi span để kết luận độ trễ đầu-cuối. Mẫu không đo queue latency và không thêm độ trễ giả.
- Việc context được truyền và việc span được lưu là hai vấn đề khác nhau. Trong hệ thống có sampling, thiếu span quan sát được không tự động chứng minh carrier bị mất.
- Nếu đổi phiên bản Python/SDK hoặc thêm instrumentation, đối chiếu tài liệu chính thức rồi thiết kế kiểm thử adapter riêng bằng fixture được phép; không tự mở rộng bài thành thử nghiệm trên hệ thống bên ngoài.

Điểm cốt lõi không nằm ở một dashboard: **inject đúng span gửi, extract trên nền sạch, kích hoạt chỉ trong scope nhận, và khôi phục đúng context trước đó ngay cả khi xử lý thất bại**.

## Tài liệu tham khảo

- [OpenTelemetry Python: propagation](https://opentelemetry.io/docs/languages/python/propagation/): cơ chế đưa context qua carrier ở hai đầu giao tiếp.
- [W3C Trace Context, Recommendation 2021](https://www.w3.org/TR/2021/REC-trace-context-1-20211123/): định dạng và ý nghĩa của `traceparent`, `tracestate`.
- [OpenTelemetry Python context API](https://opentelemetry-python.readthedocs.io/en/stable/api/context.html): `Context`, `attach`, `detach`, `get_current`.
- [Propagator v1.38.0](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-api/src/opentelemetry/trace/propagation/tracecontext.py): nguồn cố định phiên bản cho phép truyền trong bài.
- [Tracing SDK v1.38.0](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py) và [in-memory exporter v1.38.0](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py): vòng đời span/provider và thu span không qua mạng.
- [Python 3.12 sqlite3](https://docs.python.org/3.12/library/sqlite3.html): kết nối trong bộ nhớ, tham số truy vấn và vòng đời kết nối.
