# Kiểm chứng flush, timeout và dọn tài nguyên OpenTelemetry khi ứng dụng dừng

> **Trọng tâm bài học:** Kiểm chứng riêng việc span đã được chấp nhận, thời gian thực của flush và trạng thái giải phóng tài nguyên trong fixture OpenTelemetry thuộc quyền sở hữu. **Nguyên tắc cốt lõi:** Giá trị `True` hoặc tham số có tên timeout không thay thế bằng chứng giao nhận và cleanup; mọi kết luận phải gắn với phiên bản SDK và phạm vi phép thử.

Một công cụ dòng lệnh có thể kết thúc ngay sau khi tạo span cuối cùng. Một dịch vụ web lại phải đợi request đang xử lý và tác vụ nền hoàn tất trước khi đóng hệ thống quan sát. Trong cả hai trường hợp, việc gọi `shutdown()` không tự chứng minh rằng dữ liệu đã được xuất đủ, thời gian dừng nằm trong ngân sách và mọi tài nguyên đã được giải phóng.

Bài này xây dựng bằng chứng cho ba điều đó bằng một fixture Python do ta sở hữu: vài span tổng hợp, bộ xử lý theo lô và exporter chỉ ghi vào bộ nhớ của chính tiến trình. Không có Collector, HTTP, gRPC, tài khoản quan sát hay dữ liệu người dùng. Các đoạn mã là tài liệu để đưa vào môi trường kiểm thử riêng, không phải báo cáo một lần chạy thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt kết thúc span, flush bộ xử lý, xuất dữ liệu và đóng tài nguyên.
- Viết kiểm thử xác nhận đúng danh tính span thay vì chỉ nhìn một giá trị `True`.
- Đo thời gian thực tế và đối chiếu với semantics của đúng phiên bản SDK.
- Bố trí cleanup khi nghiệp vụ phát sinh ngoại lệ, không để lần thử sau dùng lại provider đã đóng.
- Nêu rõ điều fixture chứng minh được và điều phải kiểm chứng riêng khi tích hợp WSGI, ASGI hoặc worker nền.

Cần biết context manager, `try/finally`, kiểm thử với `pytest` và luồng thực thi cơ bản. Bài chỉ kiểm chứng **tracing**. Logger provider, metric reader và các exporter mạng có vòng đời riêng; không lấy kết quả tracing làm bằng chứng cho toàn bộ OpenTelemetry.

## 1. Trước hết, xác định điều đang được bảo đảm

Hình dung đường đi của một span:

```mermaid
flowchart TD
    work["Công việc tổng hợp"] --> opened["Span đang mở"]
    opened -->|"end()"| ended["Span đã kết thúc"]
    ended --> processor["BatchSpanProcessor"]
    processor --> batch["Lô span trong bộ nhớ"]
    batch --> exporter["Exporter của fixture"]
    exporter -->|"Chấp nhận"| evidence["Danh sách bằng chứng giao nhận"]
    exporter -->|"Từ chối lô"| rejected["Không thêm vào danh sách chấp nhận"]
```

Có ít nhất bốn mốc khác nhau:

| Mốc | Bằng chứng trong bài | Không được suy ra |
| --- | --- | --- |
| Span đã kết thúc | Ra khỏi context của span hoặc gọi `end()` | Exporter đã nhận span |
| Flush đã trả về | Giá trị trả về và thời gian đo quanh lời gọi | Mọi phiên bản đều cưỡng chế timeout |
| Exporter đã chấp nhận span | Danh sách cặp tên và `span_id` khớp chính xác | Một backend bên ngoài đã lưu bền vững |
| Cleanup đã hoàn tất | Exporter đóng buffer, worker của fixture không còn sống | Các pool cơ sở dữ liệu hay worker nghiệp vụ khác cũng đã đóng |

Với mục tiêu của fixture, gọi:

- `E`: tập cặp `(name, span_id)` mà công việc tổng hợp dự kiến tạo ra và kết thúc.
- `A`: các cặp mà exporter ghi nhận là đã chấp nhận.
- `F`: kết quả flush trả về.
- `T`: thời gian thực đo quanh lời gọi flush.
- `C`: bằng chứng giải phóng tài nguyên.

Một ca giao nhận thành công cần so sánh cả danh sách đã sắp xếp, bao gồm số phần tử, để phát hiện thiếu hoặc lặp. Chỉ kiểm tra `len(A) == len(E)` sẽ bỏ sót trường hợp nhận nhầm span. Chỉ kiểm tra `F is True` còn yếu hơn: đó không phải biên nhận lưu trữ đầu cuối.

## 2. Khóa phiên bản trước khi thiết kế assertion về timeout

Ví dụ dùng **CPython 3.11**, `opentelemetry-api==1.38.0`, `opentelemetry-sdk==1.38.0` và `pytest==8.4.2`. Đây là mốc tái lập cho bài học, không phải khuyến nghị rằng đó là phiên bản mới nhất. Khi đổi phiên bản, phải rà lại các assertion mang tính đặc trưng phiên bản.

Đặc tả tracing mô tả ForceFlush như một yêu cầu đẩy dữ liệu còn đệm và kỳ vọng hoàn tất hoặc dừng theo timeout. Flush không có nhiệm vụ kết thúc span còn mở. Cần phân biệt kỳ vọng của đặc tả với hành vi triển khai cụ thể. [Đặc tả Tracing SDK chính thức](https://opentelemetry.io/docs/specs/otel/trace/sdk/)

Những điểm đã đối chiếu ở mã nguồn tag `v1.38.0`:

| Lớp API | Điểm cần nhớ khi viết kiểm thử |
| --- | --- |
| `TracerProvider` | `shutdown()` không nhận `timeout_millis`; provider chuyển flush cho các processor. Cấu hình mặc định dùng processor tổng hợp tuần tự, không phải một cơ chế cưỡng chế ngắt lời gọi con. |
| `BatchSpanProcessor` | Chuyển phần xử lý cho bộ xử lý theo lô dùng chung. Tham số `export_timeout_millis` có mặt nhưng không được dùng để giới hạn lời gọi `export()`. |
| Bộ xử lý theo lô dùng chung | `force_flush(timeout_millis=...)` ở tag này không dùng timeout, gọi export đồng bộ rồi trả `True` nếu chưa shutdown. Nó không biến `SpanExportResult.FAILURE` thành kết quả flush thất bại. |

Nguồn cho từng hàng: [TracerProvider và processor tổng hợp](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py), [BatchSpanProcessor](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/__init__.py), [BatchProcessor dùng chung](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/_shared_internal/__init__.py).

Vì vậy, bài **không** viết assertion sai kiểu “exporter mất 80 ms, truyền timeout 1 ms thì SDK phải trả `False` trong 1 ms”. Thay vào đó, ca đặc trưng phiên bản chứng minh một lời gọi có thể vượt mức đã truyền mà vẫn trả `True`. Đó là phát hiện giới hạn, không phải bằng chứng timeout được thực thi.

Ngoài ra, ở tag này, shutdown của bộ xử lý dùng chung chờ worker với ngân sách mặc định 30.000 ms rồi gọi shutdown của exporter. Export đang chạy vẫn có thể chưa kết thúc; exporter không hợp tác cũng có thể kéo dài lời gọi. Không được quảng cáo đây là deadline cứng cho toàn bộ ứng dụng. [Luồng shutdown trong mã nguồn đã khóa tag](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/_shared_internal/__init__.py#L196-L228)

## 3. Sản phẩm mẫu: fixture nhỏ, độc lập và có chủ sở hữu

**Kịch bản đầu-cuối:** Một CLI tổng hợp chuẩn bị kết thúc và cần chứng minh hai span `fixture.prepare`, `fixture.finish` đã được nhận trước khi giải phóng telemetry. Đầu vào là đúng hai span đã kết thúc, mỗi span có `span_id` lấy từ context của chính nó; không dùng dữ liệu của CLI thật. Sản phẩm bàn giao là tệp `test_owned_telemetry.py` gồm liên tiếp các khối Python ở mục 3 và 4: exporter trong bộ nhớ, lớp sở hữu, fixture `pytest` và sáu ca kiểm chứng độc lập.

Đường thành công đi từ tạo owner mới, kết thúc hai span, flush và so sánh định danh, đến đóng owner rồi kiểm tra buffer và worker. Đầu ra mong đợi của ca 4.1 là `accepted` khớp chính xác hai cặp dự kiến, `exports=1`, buffer còn mở trước cleanup; sau cleanup là `closed=True`, `shutdowns=1`, worker không còn sống. Đây là điều kiện nghiệm thu, không phải kết quả đã chạy. Các nhánh biên được tách thành ca riêng: shutdown không flush trước, exporter chậm hữu hạn, từ chối lô, span còn mở và ngoại lệ nghiệp vụ.

Fixture có các ràng buộc cố ý:

- Mỗi ca tạo provider riêng và gọi `provider.get_tracer()`, không sửa provider toàn cục.
- Không dùng auto-instrumentation. Chạy trong tiến trình kiểm thử riêng, không ghép vào test suite đang tạo telemetry nền.
- Tối đa hai span được tạo trong một ca. Queue và batch đều bằng 8, lớn hơn số span; không thử tràn queue hay tạo tải.
- Exporter chỉ ghi tên tổng hợp vào `BytesIO` và giữ vài cặp định danh trong danh sách. Không mở socket hay ghi tệp nghiệp vụ.
- Chế độ chậm chỉ đợi **80 ms hữu hạn** trong một lần export. Không có retry, vòng lặp vô hạn hoặc chặn vô thời hạn.
- Tắt shutdown tự động lúc thoát để kiểm thử không vô tình “được cứu” bởi `atexit`. Chủ sở hữu fixture phải tự đóng provider.

Ba quyết định thiết kế cần bảo vệ khi sửa sản phẩm:

1. **Provider cục bộ và owner mới cho từng ca:** ngăn một ca đã shutdown hoặc cấu hình toàn cục làm sai bằng chứng của ca sau; lớp tạo provider cũng chịu trách nhiệm đóng nó.
2. **So sánh tên cùng định danh thay vì chỉ đếm:** hai lô có cùng số phần tử vẫn có thể chứa span nhầm hoặc trùng; bộ đếm `exports` không thay cho danh sách đã chấp nhận.
3. **Exporter hữu hạn, không I/O ngoài tiến trình:** giúp cô lập semantics SDK và kiểm tra trực tiếp buffer, nhưng không biến fixture thành bằng chứng về lưu bền vững, deadline mạng hay vòng đời server thật.

SDK có sẵn `InMemorySpanExporter` cho kiểm thử và hỗ trợ đọc lại các span đã nhận. Bài dùng một exporter riêng để bổ sung bộ đếm shutdown, buffer có thể kiểm tra đã đóng và chế độ từ chối lô. [InMemorySpanExporter của SDK 1.38.0](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/in_memory_span_exporter.py)

### 3.1. Exporter chỉ hoạt động trong bộ nhớ

Có thể đặt các khối Python dưới đây liên tiếp vào cùng một tệp kiểm thử, chẳng hạn `test_owned_telemetry.py`, trong dự án thực hành riêng. Không chạy bằng `python -O`, vì chế độ đó loại bỏ `assert` trong mã Python thông thường.

```python
from io import BytesIO
from threading import Lock, enumerate as list_threads
from time import perf_counter, sleep

import pytest
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.sdk.trace.sampling import ALWAYS_ON


class LocalProbeExporter(SpanExporter):
    """Test double: no network, no external storage, finite synthetic input."""

    def __init__(self, *, delayed=False, reject=False):
        self._lock = Lock()
        self._buffer = BytesIO()
        self._accepted = []
        self._export_calls = 0
        self._shutdown_calls = 0
        self._flush_calls = 0
        self.delayed = delayed
        self.reject = reject

    def export(self, spans):
        # Deliberately finite; this does not emulate a blocked network client.
        if self.delayed:
            sleep(0.080)
        with self._lock:
            self._export_calls += 1
            if self._buffer.closed or self.reject:
                return SpanExportResult.FAILURE
            for span in spans:
                self._accepted.append((span.name, span.context.span_id))
                self._buffer.write((span.name + "\n").encode("utf-8"))
        return SpanExportResult.SUCCESS

    def force_flush(self, timeout_millis=30000):
        with self._lock:
            self._flush_calls += 1
        return True

    def shutdown(self):
        with self._lock:
            self._shutdown_calls += 1
            self._buffer.close()

    def snapshot(self):
        with self._lock:
            return {
                "accepted": tuple(self._accepted),
                "exports": self._export_calls,
                "shutdowns": self._shutdown_calls,
                "exporter_flushes": self._flush_calls,
                "closed": self._buffer.closed,
            }
```

`accepted` chỉ được cập nhật khi exporter chấp nhận lô. Chế độ `reject=True` vẫn nhận lời gọi nhưng không ghi nhận giao nhận thành công. Đây là cách phân biệt “đã gọi export” với “đã xuất thành công”, không phải mô phỏng một hệ thống bên ngoài.

Buffer được đóng trong `shutdown()`, còn bản chụp định danh nhỏ được giữ để kiểm tra sau cleanup. Việc giữ vài định danh tổng hợp có chủ đích không phải tuyên bố rằng một exporter thực có thể giữ vô hạn toàn bộ span.

### 3.2. Đối tượng sở hữu provider và worker

```python
class OwnedTelemetry:
    def __init__(self, *, delayed=False, reject=False):
        self.exporter = LocalProbeExporter(delayed=delayed, reject=reject)
        self.provider = TracerProvider(
            sampler=ALWAYS_ON,
            resource=Resource({"service.name": "owned-shutdown-fixture"}),
            shutdown_on_exit=False,
        )
        before = set(list_threads())
        self.processor = BatchSpanProcessor(
            self.exporter,
            max_queue_size=8,
            max_export_batch_size=8,
            schedule_delay_millis=60_000,
            export_timeout_millis=1,
        )
        self.workers = tuple(set(list_threads()) - before)
        self.provider.add_span_processor(self.processor)
        self.tracer = self.provider.get_tracer("lesson.owned_shutdown")
        self.expected = []
        self.closed = False

    def finish_two_spans(self):
        for name in ("fixture.prepare", "fixture.finish"):
            with self.tracer.start_as_current_span(name) as span:
                self.expected.append((name, span.get_span_context().span_id))

    def close(self):
        # Idempotence belongs to this owner, not to an assumption about all SDKs.
        if not self.closed:
            self.provider.shutdown()
            self.closed = True

    def assert_delivered(self):
        actual = self.exporter.snapshot()["accepted"]
        assert sorted(actual) == sorted(self.expected)

    def assert_released(self):
        state = self.exporter.snapshot()
        assert self.closed
        assert state["closed"]
        assert state["shutdowns"] == 1
        # Only valid in the isolated, non-parallel fixture described in the text.
        assert len(self.workers) == 1, "unexpected concurrent thread creation"
        for worker in self.workers:
            worker.join(timeout=0.2)
            assert not worker.is_alive(), "fixture worker still running"


@pytest.fixture
def make_owned():
    owners = []

    def make(**options):
        owner = OwnedTelemetry(**options)
        owners.append(owner)
        return owner

    try:
        yield make
    finally:
        for owner in reversed(owners):
            owner.close()
            owner.assert_released()
```

`ALWAYS_ON` giúp fixture không phụ thuộc cấu hình sampling bên ngoài. Môi trường thực hành vẫn phải bỏ `OTEL_SDK_DISABLED=true`, không dùng bootstrap instrumentation và giữ đúng các phiên bản đã nêu. Nếu SDK bị tắt, việc thiếu span không nói gì về flush.

Thời gian chờ lịch 60 giây chỉ giữ cho ví dụ không chủ động xuất lô trước phép đo trong điều kiện thông thường; đó **không** phải thời gian cần ngủ để kiểm thử. Hai span nhỏ hơn ngưỡng lô, nên flush hoặc shutdown sẽ yêu cầu xuất chúng. Nếu ca bị dừng bởi debugger quá lâu, exporter có thể đã được gọi trước khi đo; cần loại kết quả đó khỏi phép so sánh timing.

Cách chụp tập thread trước/sau chỉ phù hợp với fixture cô lập này. Nó giữ tham chiếu đúng các thread mới thay vì so sánh tổng số thread toàn tiến trình hoặc truy cập `_worker_thread` riêng tư. Nếu plugin khác đồng thời tạo thread, thông báo “unexpected concurrent thread creation” là dấu hiệu môi trường kiểm thử không đạt tiền điều kiện, chưa phải kết luận SDK rò rỉ tài nguyên.

`join(timeout=...)` chỉ giới hạn chờ ở chỗ kiểm tra; nó không dừng thread. Sau join cần đọc `is_alive()` để biết thread đã thực sự kết thúc chưa. [Tài liệu threading của Python 3.11](https://docs.python.org/3.11/library/threading.html#threading.Thread.join)

## 4. Các ca kiểm chứng độc lập

### 4.1. Flush thành công nhưng chưa đóng exporter

```python
def test_flush_delivers_without_closing(make_owned):
    owner = make_owned()
    owner.finish_two_spans()

    started = perf_counter()
    flushed = owner.provider.force_flush(timeout_millis=500)
    elapsed_ms = (perf_counter() - started) * 1000

    assert flushed is True
    owner.assert_delivered()
    state = owner.exporter.snapshot()
    assert state["exports"] == 1
    assert state["closed"] is False
    assert state["shutdowns"] == 0
    assert state["exporter_flushes"] == 0
    print({"case": "flush", "returned": flushed, "elapsed_ms": elapsed_ms})

    owner.close()
    owner.close()
    owner.assert_released()
```

Phần quan trọng không phải “flush nhanh” mà là dữ liệu đúng và tài nguyên chưa bị đóng sớm. Hai lần `owner.close()` xác nhận lớp sở hữu chỉ shutdown một lần. Bộ đếm `exporter_flushes` cũng ngăn nhầm lẫn giữa phương thức cùng tên ở exporter và lời gọi flush của processor trong cấu hình này.

Phép đo dùng `perf_counter()` để lấy khoảng thời gian, không lấy hai dấu thời gian lịch rồi trừ nhau. Không assert chính xác một số mili giây trên máy CI. [Đồng hồ đo khoảng thời gian của Python 3.11](https://docs.python.org/3.11/library/time.html#time.perf_counter)

### 4.2. Chỉ shutdown vẫn phải kiểm tra phần đệm cuối

```python
def test_shutdown_drains_ended_spans(make_owned):
    owner = make_owned()
    owner.finish_two_spans()

    owner.close()  # No explicit force_flush before this call.

    owner.assert_delivered()
    owner.assert_released()
    assert owner.exporter.snapshot()["exports"] == 1
```

Ca này không tái sử dụng owner của ca trước. Nếu luôn flush trước shutdown trong mọi test, một lỗi không đẩy được lô cuối khi shutdown có thể bị che khuất. Giữ ca riêng để biết chính đường dừng của ứng dụng xử lý được span đã kết thúc.

### 4.3. Timeout được truyền không đồng nghĩa với deadline được cưỡng chế

```python
def test_v138_batch_flush_does_not_enforce_requested_timeout(make_owned):
    owner = make_owned(delayed=True)
    owner.finish_two_spans()
    assert owner.exporter.snapshot()["exports"] == 0

    started = perf_counter()
    flushed = owner.processor.force_flush(timeout_millis=1)
    elapsed_ms = (perf_counter() - started) * 1000

    assert flushed is True
    assert elapsed_ms >= 50  # Wide lower bound, not an 80 ms exactness test.
    owner.assert_delivered()
    print({"case": "v1.38-timeout-gap", "requested_ms": 1,
           "returned": flushed, "elapsed_ms": elapsed_ms})
```

Ca này gọi thẳng `processor.force_flush()` để cô lập hành vi batch, không lẫn phần chia ngân sách giữa nhiều processor của provider. `export_timeout_millis=1` trong constructor và `timeout_millis=1` của lời gọi là hai tham số ở hai vị trí khác nhau; ví dụ không coi vị trí nào là cơ chế hủy `sleep(0.080)`.

Không đặt thêm `assert elapsed_ms < 100`: máy bận có thể làm ca chậm hơn mà không thay đổi kết luận. Đây là kiểm thử đặc trưng của tag 1.38.0. Nếu phiên bản sau thực thi timeout khác đi, hãy đọc lại mã nguồn và đổi kỳ vọng có giải thích, không sửa SDK hay kéo dài timeout cho test “xanh”.

### 4.4. Exporter từ chối lô nhưng flush có thể vẫn trả `True`

```python
def test_v138_flush_boolean_is_not_a_delivery_receipt(make_owned):
    owner = make_owned(reject=True)
    owner.finish_two_spans()

    flushed = owner.provider.force_flush(timeout_millis=500)

    state = owner.exporter.snapshot()
    assert flushed is True
    assert state["exports"] == 1
    assert state["accepted"] == ()
```

Đây là ca mong đợi **không giao nhận được** trong test double, không phải ca thành công nghiệp vụ. Assertion phải giữ đồng thời hai sự thật: lời gọi flush trả về và exporter không chấp nhận span nào. Không đổi `accepted` thành “mọi span từng đi qua phương thức export”, vì như vậy sẽ tự tạo bằng chứng thành công giả.

### 4.5. Flush không tự hoàn tất span còn mở

```python
def test_open_span_is_not_part_of_flush(make_owned):
    owner = make_owned()
    span = owner.tracer.start_span("fixture.still_open")
    pair = ("fixture.still_open", span.get_span_context().span_id)
    try:
        assert owner.provider.force_flush(timeout_millis=500) is True
        assert owner.exporter.snapshot()["accepted"] == ()
    finally:
        span.end()

    owner.expected.append(pair)
    owner.close()
    owner.assert_delivered()
    owner.assert_released()
```

Kết quả rỗng ở lần flush đầu là đúng theo tiền điều kiện: span chưa kết thúc. Cách sửa vòng đời không phải flush nhiều lần hơn mà là bảo đảm công việc đang xử lý có cơ hội ra khỏi context trước khi đóng provider.

### 4.6. Ngoại lệ nghiệp vụ không được bỏ qua cleanup

```python
def test_cleanup_even_when_application_work_raises(make_owned):
    owner = make_owned()
    with pytest.raises(ValueError, match="synthetic application failure"):
        try:
            with owner.tracer.start_as_current_span("fixture.error") as span:
                owner.expected.append(
                    ("fixture.error", span.get_span_context().span_id)
                )
                raise ValueError("synthetic application failure")
        finally:
            owner.close()

    owner.assert_delivered()
    owner.assert_released()
```

Context của span kết thúc trước khi `finally` ngoài đóng provider. Ngoại lệ vẫn được kiểm tra, không bị nuốt để giả vờ ứng dụng hoàn tất bình thường. Fixture còn có `finally` dự phòng để dọn tài nguyên nếu một assertion trong test thất bại.

## 5. Đặt giới hạn cho chính phép kiểm thử

Một test timeout không nên tự tạo thao tác treo vô hạn rồi hy vọng SDK giải cứu. Trong fixture trên, mỗi export có tối đa một lần chờ hữu hạn, số span cố định và không có I/O ngoài tiến trình. Không thêm vòng sinh span, thử dừng dịch vụ thật hay thay endpoint Collector để tạo lỗi.

Tuy vậy, không có assertion sau một lời gọi đang bị kẹt nào có thể bảo vệ chính lời gọi đó. Cần một lớp giới hạn bên ngoài nếu đưa bộ test này vào CI:

1. Chạy đúng tệp thực hành trong tiến trình con do bộ chạy test sở hữu; không chạy kèm dịch vụ đang phục vụ người dùng.
2. Đặt timeout bên ngoài, ví dụ 10 giây cho tệp nhỏ này, và giới hạn tài nguyên ở job kiểm thử.
3. Nếu tiến trình không kết thúc, đánh dấu **kiểm thử timeout/không đủ bằng chứng cleanup**, không đánh dấu đã flush thành công.
4. Chỉ bộ chạy test được phép thu hồi tiến trình con của chính nó khi vượt giới hạn; không thao tác tiến trình bên ngoài fixture.

Nếu dùng `subprocess.run(..., timeout=...)` trong một harness riêng, Python sẽ thu hồi và chờ tiến trình con khi timeout hết hạn. Đây là lưới an toàn của bộ kiểm thử, **không** phải graceful shutdown của ứng dụng, cũng không bảo đảm hủy được mọi tiến trình cháu. Việc tạo tiến trình ban đầu còn có giới hạn phụ thuộc nền tảng. [Quản lý timeout tiến trình con trong Python 3.11](https://docs.python.org/3.11/library/subprocess.html#subprocess.run)

Đừng thay lưới an toàn đó bằng một thread rồi gọi `join(0.1)` và bỏ đi: thread vẫn có thể giữ tài nguyên, trong khi test đã báo xong. Tương tự, ngừng chờ một công việc blocking được đưa ra thread từ ASGI không có nghĩa là công việc đó bị hủy. Cần phân biệt **thời gian người gọi chờ**, **thời gian thao tác thực sự kết thúc** và **thời điểm tài nguyên được giải phóng**.

## 6. Áp dụng vào vòng đời ứng dụng Python

### 6.1. Thứ tự dừng có ý nghĩa hơn số lần gọi flush

Với một thành phần do ta sở hữu, thứ tự mong muốn là:

```text
Ngừng nhận công việc mới
    -> chờ công việc đang chạy trong ngân sách
    -> hoàn tất span của các công việc đó
    -> flush nếu cần một mốc kiểm chứng riêng
    -> shutdown provider
    -> kiểm tra/ghi nhận kết quả cleanup
    -> đóng kênh báo lỗi cuối cùng
```

Đây là thiết kế vòng đời, không phải cam kết rằng mọi server hay framework đều tự thực hiện đúng chuỗi trên. Provider chỉ thuộc về thành phần tạo và sở hữu nó. Một thư viện dùng tracer của ứng dụng không được tự shutdown provider toàn cục khi thư viện hết một request.

| Loại ứng dụng | Điểm đặt việc đóng | Lỗi cần tránh |
| --- | --- | --- |
| CLI | `finally` ở cấp entry point, ngoài context của span chính | Đóng provider bên trong span cuối còn mở |
| Worker tác vụ nền | Sau khi ngừng nhận và xử lý xong phần việc đang chạy | Đóng telemetry rồi mới đợi worker nghiệp vụ kết thúc |
| WSGI nhiều process | Hook kết thúc của đúng worker sở hữu provider | Coi một lần đóng ở process quản lý là đã đóng mọi worker |
| ASGI | Vòng đời ứng dụng, sau giai đoạn dừng công việc liên quan | Gọi API blocking trực tiếp trên event loop và tưởng timeout chờ là hủy export |

Không đưa mã gửi tín hiệu dừng tới dịch vụ thật vào bài này. Khi tích hợp một server cụ thể, cần bài kiểm thử tích hợp riêng trong môi trường thuộc quyền quản lý, với hook và ngân sách đúng tài liệu của server đó.

### 6.2. Chia ngân sách dừng

Ví dụ thiết kế giả định một ứng dụng có tổng ngân sách dừng 3.000 ms:

| Phần việc | Ngân sách thiết kế |
| --- | ---: |
| Hoàn tất công việc đang xử lý | 1.500 ms |
| Xuất telemetry và đóng tài nguyên | 1.000 ms |
| Dự phòng điều phối và ghi báo cáo cuối | 500 ms |
| Tổng | 3.000 ms |

Các con số này là ví dụ để tính toán, không phải cấu hình đã được chứng minh bởi fixture. Chúng cũng không ánh xạ thành `TracerProvider.shutdown(timeout_millis=1000)`, vì API đang dùng không có tham số đó. Nếu thành phần không hỗ trợ deadline cần thiết, phải ghi nhận khoảng trống thiết kế và chọn cách tích hợp khác hoặc phiên bản đã được kiểm chứng, thay vì chỉ đổi tên biến thành “timeout”.

Đo thời gian từng pha và cả tổng. Nếu lần flush mất 900 ms rồi shutdown tiếp tục chờ, không thể kết luận pha telemetry đã nằm trong ngân sách 1.000 ms chỉ vì lời gọi đầu tiên trả về trước hạn. Không cộng thời gian của các ca độc lập trong bài để suy ra thời gian dừng một ứng dụng thật.

### 6.3. Kênh báo lỗi cuối cùng

Khi pipeline telemetry đang đóng, dùng một kênh báo trạng thái độc lập, nhỏ và có giới hạn, chẳng hạn stderr trong fixture. Chỉ ghi các trường như:

```text
case=shutdown-drain sdk=1.38.0 expected=2 accepted=2
flush_return=not_called exporter_shutdown_calls=1 worker_alive=false
```

Đây là **mẫu báo cáo kỳ vọng**, không phải đầu ra đã quan sát. Với ca timeout, ghi riêng `requested_ms`, `elapsed_ms` và giá trị trả về. Với ca exporter từ chối, ghi `accepted=0`, không đổi nhãn thành “delivered” chỉ vì flush trả `True`. Không gửi chính thông báo lỗi shutdown vào pipeline đã đóng, không đưa token hay nội dung request thật vào span thực hành.

## 7. Rubric nghiệm thu của bài thực hành

Đánh giá bài làm bằng bằng chứng, không chỉ số test màu xanh. Tổng cộng 10 điểm:

| Tiêu chí | Điểm | Bằng chứng cần có |
| --- | ---: | --- |
| Phạm vi cô lập | 1 | Phiên bản được khóa; không Collector, auto-instrumentation, dữ liệu thật hoặc thay đổi provider toàn cục |
| Span và giao nhận | 2 | So sánh đủ tên, định danh và số phần tử sau flush; phân biệt span còn mở |
| Hai đường dừng | 1 | Có ca flush riêng và ca shutdown không flush trước đó |
| Semantics timeout | 2 | Đo khoảng thời gian; mô tả đúng giới hạn SDK 1.38.0; không suy ra `False` hay hủy export chỉ từ tham số timeout |
| Cleanup | 2 | Buffer đóng, shutdown đúng một lần ở lớp sở hữu, worker fixture đã kết thúc, ngoại lệ vẫn được giữ đúng |
| Trung thực về kết quả | 1 | Ca từ chối lô không bị báo giao nhận thành công; đầu ra dự kiến được gắn nhãn |
| Giới hạn phép thử | 1 | Chờ hữu hạn, đầu vào nhỏ, có chính sách timeout của bộ chạy test và không tác động dịch vụ ngoài fixture |

Điều kiện bắt buộc, bất kể điểm: không chạy trên dịch vụ đang phục vụ; không dùng mất dữ liệu thật để minh họa; không chấp nhận kết quả “đã cleanup” nếu vẫn còn worker của fixture sống. Khi nâng phiên bản, các test đặc trưng phiên bản phải được xem xét lại trước khi dùng làm cổng nghiệm thu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ assert `flushed is True` rồi báo đủ span | Giá trị trả về không phải biên nhận; ở tag 1.38.0 lô bị từ chối vẫn có thể đi kèm kết quả flush `True` | Giữ assertion về kết quả lời gọi nhưng kiểm tra thêm danh sách `(name, span_id)` đã chấp nhận; ca `reject=True` phải ghi nhận `accepted=()` |
| Dùng `len(actual) == len(expected)` làm điều kiện giao nhận duy nhất | Một span bị lặp có thể che một span bị thiếu dù số phần tử đúng | So sánh `sorted(actual) == sorted(expected)` như fixture; không đổi thành so sánh `set` vì sẽ mất thông tin lặp |
| Shutdown provider khi span cuối vẫn đang mở | Flush không gọi `end()` hộ; công việc còn lại không nằm trong lô đã kết thúc cần đẩy | Đưa `owner.close()` ra `finally` ngoài context của span; chỉ đóng sau khi công việc thuộc phạm vi sở hữu đã kết thúc span |
| Coi `timeout_millis=1` hoặc `join(0.1)` là lệnh hủy thao tác | Tham số chờ và thời điểm thao tác kết thúc không đồng nhất; ở tag đang dùng flush batch không cưỡng chế timeout export | Đo `elapsed_ms`, nêu giới hạn phiên bản; sau join kiểm tra `is_alive()`. Chỉ dùng chính sách timeout bên ngoài với tiến trình kiểm thử do harness sở hữu, không tác động dịch vụ thật |
| Dựa vào `atexit` hoặc dùng lại owner đã đóng | Cleanup có thể bị trì hoãn tới cuối tiến trình, còn ca sau không còn provider hợp lệ để thử | Dùng `shutdown_on_exit=False`, owner mới cho mỗi ca và `finally` của fixture; kiểm tra buffer đóng, đúng một lần shutdown và đúng worker đã kết thúc |
| Đếm tổng thread không tăng rồi kết luận đã cleanup | Một thread không liên quan có thể kết thúc đúng lúc worker fixture còn sống, che mất rò rỉ | Giữ tham chiếu worker tạo bởi fixture cô lập và kiểm tra từng đối tượng; nếu tạo thread đồng thời ngoài dự kiến thì đánh dấu tiền điều kiện không đạt, không đổ lỗi ngay cho SDK |

## Bài thực hành

Bốn bài độc lập dưới đây dùng dữ kiện tổng hợp để viết phân tích, assertion hoặc mã giả. Không yêu cầu chạy lesson, tạo tải, kết nối Collector hay gửi tín hiệu tới dịch vụ thật; không cộng dồn các ca thành một lần dừng ứng dụng.

1. **Đối chiếu danh tính span.** Cho `E=[("fixture.prepare", 101), ("fixture.finish", 202)]` và `A=[("fixture.prepare", 101), ("fixture.prepare", 101)]`. Đây là định danh minh họa, không phải kết quả SDK đã chạy. Hãy viết điều kiện kiểm tra bằng Python, chỉ ra phần tử thiếu và phần tử lặp, rồi nêu kết luận khi `F=True` và độ dài hai danh sách bằng nhau. Đầu ra gồm một assertion và ba nhận xét ngắn về bằng chứng.
2. **Nhánh từ chối lô.** Một owner mới dùng `reject=True`, tạo đúng hai span đã kết thúc rồi gọi provider flush trên tag 1.38.0. Dữ kiện giả định sau flush là `returned=True`, `exports=1`, `accepted=()`, buffer chưa đóng. Hãy lập hai mốc “sau flush” và “sau cleanup” với các assertion cần có; phân biệt test đặc trưng đạt với giao nhận nghiệp vụ thành công. Không yêu cầu hay giả định cơ chế retry.
3. **Ngoại lệ và thứ tự dừng.** Trong một owner mới, nghiệp vụ tạo span `fixture.calculate` rồi ném `ValueError("synthetic calculation failure")`. Bản thiết kế sai gọi `owner.close()` ngay bên trong context của span và không có `finally` ngoài. Hãy viết mã giả hoặc đoạn Python thay thế để kết thúc span trước khi đóng provider, vẫn giữ ngoại lệ và bảo đảm cleanup. Đầu ra nêu thứ tự các sự kiện cùng ít nhất ba bằng chứng tài nguyên/giao nhận cần kiểm tra sau khi bắt đúng ngoại lệ.
4. **Thiết kế cổng nghiệm thu khi nâng SDK.** Ba báo cáo giả định của ba ca riêng dùng exporter trong bộ nhớ đều có hai span đã kết thúc: ca A trả `True` sau 82 ms khi yêu cầu 1 ms, nhận đủ hai định danh, buffer đóng và worker đã hết; ca B trả `True`, không nhận span nào, buffer đóng và worker đã hết; ca C trả `False` sau 4 ms khi yêu cầu 1 ms, nhận đủ hai định danh, buffer đóng nhưng worker còn sống sau join. Chưa có thông tin mã nguồn của phiên bản mới. Hãy lập bảng cho từng ca gồm kết luận về giao nhận, giới hạn kết luận timeout, cleanup và quyết định có cho phép thông qua cổng hay không. Nêu những tài liệu/bằng chứng còn cần trước khi sửa assertion đặc trưng phiên bản; không chạy thêm phép thử.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. Assertion là `assert sorted(A) == sorted(E)` và phải thất bại với dữ kiện đã cho. Thiếu `("fixture.finish", 202)`, lặp `("fixture.prepare", 101)`; `F=True` cùng độ dài bằng nhau không chứng minh giao nhận đúng. So sánh danh sách sắp xếp giữ cả danh tính lẫn số lần xuất hiện nên phát hiện được lỗi này.
2. Sau flush cần xác nhận `returned is True`, `exports == 1`, `accepted == ()`, `closed is False`, `shutdowns == 0`; những assertion đó mô tả nhánh từ chối của tag đang khóa, không phải thành công giao nhận. Sau `owner.close()` cần giữ `accepted == ()`, xác nhận buffer đóng, `shutdowns == 1` và worker do fixture sở hữu không còn sống. Cleanup đạt không bù cho việc dữ liệu bị từ chối; không gọi `assert_delivered()` với kỳ vọng đủ hai span trong ca này.
3. Có thể giữ cấu trúc sau, đặt trong ngữ cảnh dùng fixture của sản phẩm mẫu:

   ```python
   owner = make_owned()
   with pytest.raises(ValueError, match="synthetic calculation failure"):
       try:
           with owner.tracer.start_as_current_span("fixture.calculate") as span:
               owner.expected.append(
                   ("fixture.calculate", span.get_span_context().span_id)
               )
               raise ValueError("synthetic calculation failure")
       finally:
           owner.close()

   owner.assert_delivered()
   owner.assert_released()
   ```

   Khi lỗi xuất hiện, context kết thúc span trước, `finally` đóng provider sau, rồi `pytest.raises` xác nhận lỗi đúng loại/nội dung. Bằng chứng cần có là cặp tên/định danh khớp, buffer đóng, shutdown đúng một lần và worker fixture không còn sống. Không bắt rồi bỏ qua mọi ngoại lệ, vì làm vậy có thể che cả lỗi ngoài dự kiến. Fixture vẫn có cleanup dự phòng nếu assertion thất bại.
4. Bảng quyết định gợi ý:

   | Ca | Giao nhận | Timeout | Cleanup | Quyết định cổng |
   | --- | --- | --- | --- | --- |
   | A | Đủ hai định danh theo giả định | Lần gọi này mất 82 ms, vượt yêu cầu 1 ms; không chứng minh deadline được cưỡng chế | Các bằng chứng đã nêu đạt | Chưa thông qua cổng nâng phiên bản; phải xác minh semantics mới và yêu cầu thời gian trước |
   | B | Không đạt giao nhận thành công | Thiếu thời gian đo, không kết luận về timeout | Các bằng chứng đã nêu đạt | Không thông qua nếu đây là ca giao nhận thành công; nếu là ca cố ý từ chối, phải ghi rõ và đánh giá theo kỳ vọng nhánh đó |
   | C | Đủ hai định danh không biến `False` thành `True` | 4 ms lớn hơn yêu cầu 1 ms; chỉ một lần đo và giá trị trả về không xác định được cơ chế deadline/hủy | Không đạt vì worker còn sống | Không thông qua, không gọi là đã cleanup |

   Trước khi sửa assertion cần xác nhận phiên bản API/SDK thực tế, cấu hình processor, trạng thái SDK có bị tắt hay không; đọc đặc tả, mã nguồn theo tag và ghi chú thay đổi chính thức của phiên bản đó. Cần biết hợp đồng trả về và timeout của từng lớp, cùng bằng chứng danh tính span và vòng đời worker. Không ép phiên bản mới giữ hành vi 1.38.0, cũng không thay assertion chỉ để đổi kết quả sang xanh; cổng tích hợp còn phải thỏa ngân sách đã thống nhất, không chỉ test đặc trưng SDK.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

1. Trong ca span còn mở, vì sao flush trả `True` và danh sách nhận rỗng không mâu thuẫn?
2. Một bạn sửa exporter để thêm mọi span vào `accepted` trước khi kiểm tra `reject`. Rubric nào bị mất ý nghĩa?
3. Trong ví dụ ngân sách, công việc đang chạy mất 1.400 ms, flush mất 850 ms, shutdown mất 600 ms, báo cáo cuối mất 200 ms. Tổng là bao nhiêu? Có nằm trong tổng ngân sách và ngân sách telemetry không?
4. Nếu nâng SDK và ca chậm trả `False` trước 50 ms, có nên giữ nguyên assertion `flushed is True` không? Cần thu thập gì trước khi sửa test?
5. Một test chỉ đếm số thread trước và sau, thấy bằng nhau rồi kết luận không rò rỉ. Hãy nêu một trường hợp kết luận đó sai.

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. Span đang mở chưa được chuyển vào luồng xử lý span đã kết thúc. Flush không thay cho `end()`.
2. Mất tiêu chí phân biệt lời gọi export với giao nhận thành công. Ca từ chối lô sẽ tạo biên nhận giả, làm sai mục span/giao nhận và trung thực kết quả.
3. Tổng là `1.400 + 850 + 600 + 200 = 3.050 ms`, vượt tổng 3.000 ms là 50 ms. Pha telemetry là `850 + 600 = 1.450 ms`, vượt phần 1.000 ms là 450 ms. Không được chỉ kiểm tra riêng flush.
4. Không. Trước hết xác nhận phiên bản thực, đọc mã nguồn và ghi chú thay đổi chính thức, kiểm tra dữ liệu nhận và trạng thái cleanup. Đây có thể là thay đổi triển khai hợp lệ; test đặc trưng phải phản ánh phiên bản mới, không duy trì giới hạn cũ như một yêu cầu sản phẩm.
5. Một thread nền khác kết thúc trong lúc worker của fixture bị rò rỉ; tổng vẫn bằng nhau. Cần theo dõi đúng đối tượng/tài nguyên do fixture sở hữu.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đúng phiên bản CPython, API, SDK và pytest của sản phẩm; các assertion đặc trưng đã được đối chiếu theo tag tương ứng.
- [ ] Fixture chỉ tạo provider cục bộ, không đăng ký provider toàn cục và không dùng auto-instrumentation.
- [ ] Đầu vào mỗi ca không quá hai span tổng hợp; queue/batch bằng 8 và không có Collector, socket, dữ liệu thật hay thử nghiệm tải.
- [ ] Mỗi ca có owner mới; span cần giao nhận đã kết thúc trước khi đóng provider, trừ ca cố ý kiểm tra span còn mở.
- [ ] Đối chiếu danh sách tên/định danh có bảo toàn số lần xuất hiện; ca từ chối không bị ghi nhận nhầm là đã giao nhận.
- [ ] Có cả ca flush riêng và ca shutdown không flush trước; không dùng một ca che khuất hành vi của ca kia.
- [ ] Đo khoảng thời gian bằng `perf_counter()`; báo riêng mức timeout yêu cầu và thời gian thực, không coi tham số timeout là deadline cứng.
- [ ] Cleanup ở `finally`; sau khi đóng kiểm tra buffer, số lần shutdown và trạng thái sống của đúng worker fixture.
- [ ] Ca ngoại lệ xác nhận đúng lỗi nghiệp vụ và vẫn có bằng chứng giao nhận/cleanup; không nuốt lỗi để báo thành công.
- [ ] Nếu đưa vào CI, harness có chính sách timeout cho tiến trình kiểm thử do nó sở hữu; vượt hạn được ghi là thiếu bằng chứng, không là graceful shutdown đạt.
- [ ] Báo cáo phân biệt dữ kiện giả định, đầu ra kỳ vọng và kết quả quan sát; không dùng fixture tracing để tuyên bố đã kiểm chứng logs, metrics hay backend thật.

## Kết luận

Một lần dừng đáng tin cậy cần ba loại bằng chứng tách biệt: span đã kết thúc và được chấp nhận đúng, thời gian thực phù hợp với semantics đã kiểm chứng, tài nguyên thuộc quyền sở hữu đã đóng. Giá trị flush `True`, một tham số có tên timeout hay việc tiến trình biến mất không thể thay thế cả ba. Hãy bắt đầu bằng fixture nhỏ trong bộ nhớ, ghi rõ giới hạn phiên bản, rồi mới thiết kế kiểm thử tích hợp riêng cho vòng đời ứng dụng thực.

## Tài liệu tham khảo

- [OpenTelemetry Specification: Tracing SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
  Tra cứu hợp đồng ForceFlush, Shutdown và trách nhiệm của processor; phân biệt yêu cầu đặc tả với hành vi một bản SDK cụ thể.
- [OpenTelemetry Python SDK 1.38.0: TracerProvider và processor tổng hợp](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py)
  Đối chiếu đường gọi flush/shutdown ở cấp provider và cách chuyển tiếp tới processor trong phiên bản của bài.
- [OpenTelemetry Python SDK 1.38.0: BatchSpanProcessor](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/__init__.py)
  Tra chữ ký API của processor, exporter và cách BatchSpanProcessor ủy quyền cho bộ xử lý dùng chung.
- [OpenTelemetry Python SDK 1.38.0: bộ xử lý theo lô dùng chung](https://github.com/open-telemetry/opentelemetry-python/blob/v1.38.0/opentelemetry-sdk/src/opentelemetry/sdk/_shared_internal/__init__.py)
  Kiểm tra trực tiếp semantics timeout, kết quả flush và thứ tự dừng worker/exporter được dùng trong các test đặc trưng.
- [Python 3.11: threading.Thread.join](https://docs.python.org/3.11/library/threading.html#threading.Thread.join)
  Phân biệt hết thời gian chờ với thread đã kết thúc, và cách kiểm tra `is_alive()` sau join.
- [Python 3.11: subprocess.run](https://docs.python.org/3.11/library/subprocess.html#subprocess.run)
  Tra cứu timeout và việc thu hồi tiến trình con trong harness, không nhầm lưới an toàn của kiểm thử với graceful shutdown.
