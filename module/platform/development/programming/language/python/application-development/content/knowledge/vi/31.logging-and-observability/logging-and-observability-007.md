# Tạo span nghiệp vụ tại ranh giới xử lý, đặt tên ổn định và bổ sung thuộc tính, sự kiện lỗi cùng liên kết log với trace

> **Trọng tâm bài học:** Thiết kế span theo ranh giới nghiệp vụ có kết quả rõ ràng, rồi liên kết log với đúng span đang xử lý. **Nguyên tắc cốt lõi:** Giữ tên span ổn định, chỉ phát thuộc tính và sự kiện thuộc danh sách cho phép, đồng thời ghi chi tiết lỗi một lần ở nơi sở hữu lỗi thay vì sao chép dữ liệu đầu vào hay ngoại lệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn ranh giới span theo đơn vị xử lý có ý nghĩa và xác định quan hệ cha–con.
- Giữ tên span ổn định, đưa biến thể hữu hạn vào thuộc tính thay vì ghép dữ liệu vào tên.
- Phân biệt thuộc tính, sự kiện, trạng thái lỗi và log có ngữ cảnh trace.
- Ghi lỗi bằng mã đã duyệt mà không chép thông báo ngoại lệ hoặc stack trace ngoài ý muốn.
- Đối chiếu cấu trúc span và log bằng một fixture cô lập hoàn toàn trong bộ nhớ.

## Bối cảnh và giới hạn

Một trace chỉ có span HTTP hay truy vấn cơ sở dữ liệu thường chưa trả lời được câu hỏi của người vận hành: bước nghiệp vụ nào đang chậm, yêu cầu bị từ chối đúng quy tắc hay xử lý thực sự thất bại? Span nghiệp vụ bổ sung lớp nghĩa đó. Nó mô tả một thao tác có điểm bắt đầu, điểm kết thúc và kết quả rõ ràng, không phải bản sao của từng dòng mã.

Trong phạm vi xây dựng và phát hành ứng dụng Python, cùng một lớp nghiệp vụ có thể được gọi từ CLI, API phục vụ bởi WSGI/ASGI hoặc tác vụ nền. Đặt span ở lớp này giúp cách quan sát không phụ thuộc hoàn toàn vào bộ điều hợp đầu vào. Bài học tập trung vào quyết định thiết kế span, dữ liệu an toàn và liên kết log, không triển khai hệ thống thu thập telemetry.

Ví dụ sử dụng dữ liệu báo giá **tổng hợp** do người học sở hữu. Không có khách hàng, đơn hàng, token hay thông tin cá nhân thật. Không kết nối API, cơ sở dữ liệu, collector hoặc dịch vụ ngoài; không gửi email, đặt hàng, ghi tệp hoặc thay đổi hệ thống đang chạy. Mã và các kiểm tra bên dưới là tài liệu để đọc, duyệt và sử dụng trong fixture được cho phép, không phải báo cáo rằng bài học đã được chạy.

## Ranh giới nghiệp vụ cần đo điều gì?

Một thao tác giả lập `quote.evaluate` nhận số lượng sản phẩm và quyết định có thể tính báo giá hay không. Hai giai đoạn con là kiểm tra đầu vào và tính kết quả:

```text
quote.evaluate                       một lần xử lý nghiệp vụ
├── quote.validate                   kiểm tra dữ liệu tổng hợp
└── quote.compute                    chỉ có khi dữ liệu hợp lệ
```

Span cha bắt đầu trước kiểm tra và kết thúc sau khi có kết quả hoặc ngoại lệ đã được phân loại. Span con bao đúng giai đoạn nó đo. Nhánh đầu vào không hợp lệ kết thúc sau `quote.validate`, không tạo một `quote.compute` rỗng để làm đẹp cây trace.

```mermaid
flowchart TD
    A["Bắt đầu span quote.evaluate"] --> B["Span con quote.validate"]
    B --> C{"Đầu vào hợp lệ?"}
    C -->|Không| D["Ghi sự kiện từ chối và log trên span cha"]
    C -->|Có| E["Span con quote.compute"]
    E --> F{"Tính toán hoàn tất?"}
    F -->|Có| G["Đóng span con rồi ghi log accepted trên span cha"]
    F -->|Không| H["Ghi mã lỗi, sự kiện và log khi span con còn hiện tại"]
    H --> I["Đóng span con, đặt ERROR cho span cha rồi ném lại lỗi"]
    D --> J["Kết thúc span quote.evaluate"]
    G --> J
    I --> J
```

Các hộp sự kiện và log là mốc trong vòng đời span, không phải các span bổ sung. Hai câu hỏi rẽ nhánh quyết định có tạo span tính toán và có đặt trạng thái lỗi hay không; mọi nhánh đều kết thúc span cha.

Các câu hỏi hữu ích trước khi thêm span:

1. Thao tác này có kết quả độc lập mà người vận hành quan tâm không?
2. Nếu thời gian của nó tăng, nhóm có biết phần mã nào cần xem không?
3. Có cần đo thời lượng riêng, hay chỉ cần đánh dấu một mốc bằng sự kiện?
4. Đã có instrumentation khác đo cùng ranh giới chưa?

Không tạo span cho phép cộng, thao tác gán biến hay mọi vòng lặp. Một span cho từng phần tử của lô lớn có thể làm dữ liệu phình lên nhanh hơn giá trị chẩn đoán. Với một mốc như “đã chọn nhánh dự phòng”, sự kiện trên span đang sở hữu thao tác thường đủ. Khi cần thời lượng của cả bước dự phòng, hãy cân nhắc span con.

Các span nghiệp vụ trong ví dụ dùng `SpanKind.INTERNAL`: chúng không đại diện cho một lần nhận HTTP hay gửi thông điệp. Không đổi thành `SERVER` chỉ vì lớp nghiệp vụ được một web server gọi. Span vận chuyển và span nghiệp vụ trả lời các câu hỏi khác nhau.

Theo [Tracing API của OpenTelemetry](https://opentelemetry.io/docs/specs/otel/trace/api/), tên span nên mô tả một lớp thao tác có ý nghĩa thống kê, không định danh từng lần xử lý. Cùng tài liệu này quy định span có ngữ cảnh định danh, thời điểm bắt đầu/kết thúc, thuộc tính, sự kiện và trạng thái.

## Tên ổn định và hợp đồng dữ liệu nhỏ

Tên span là một phần giao diện quan sát của ứng dụng. Đổi tên tùy tiện làm truy vấn, biểu đồ và so sánh giữa các phiên bản khó tin cậy. Hãy chọn tên theo hành động nghiệp vụ và giữ nguyên qua các lần xử lý.

| Thiết kế | Đánh giá | Cách thay thế |
|---|---|---|
| `quote.evaluate` | Mô tả đúng một loại thao tác | Giữ nguyên |
| `quote.evaluate.2026-05-18` | Tên biến đổi theo dữ liệu thời gian | Không đưa ngày vào tên |
| `quote.compute.<mã-lần-xử-lý>` | Tạo vô số tên khác nhau | Tên cố định; không cần mã đó trong bài này |
| `process` | Quá chung, khó biết đang xử lý gì | Chọn động từ gắn với miền nghiệp vụ |
| `quote.failed` làm tên span mới | Tách thành công/thất bại thành hai thao tác giả | Giữ tên span, biểu diễn kết quả bằng thuộc tính và status |

**Cardinality** là số giá trị khác nhau của một trường. Tên có cardinality thấp giúp nhóm các lần xử lý cùng loại. Nhưng đưa dữ liệu ra khỏi tên chưa đủ để an toàn: một thuộc tính chứa mã người dùng hay toàn bộ nội dung yêu cầu vẫn có thể nhạy cảm và có cardinality rất cao.

Bài học dùng danh sách cho phép sau. Các khóa `app.*` là **quy ước riêng của ví dụ**, không phải tuyên bố rằng chúng là semantic convention chuẩn của OpenTelemetry.

| Trường | Nơi dùng | Tập giá trị được phép |
|---|---|---|
| `app.channel` | Span cha | `cli`, `web`, `worker`, `other` |
| `app.quantity.bucket` | Span cha | `1_5`, `6_20`, `out_of_range` |
| `app.outcome` | Span cha | `accepted`, `rejected`, `failed` |
| `app.validation.result` | Span kiểm tra | `accepted`, `rejected` |
| `app.error.code` | Span tính toán và sự kiện lỗi | `compute_unavailable`, `internal_failure` |
| `app.reason` | Sự kiện từ chối | `invalid_input` |

Không ghi số lượng thô, số tiền hay mã lần xử lý vào telemetry của fixture. Đây là lựa chọn tối giản của bài học, không phải quy định rằng mọi trường số đều bị cấm. Quy tắc quan trọng là mỗi trường cần có lý do tồn tại, kiểu dữ liệu và tập giá trị được duyệt.

Không dùng `span.set_attributes(vars(request))`. Một lần thêm trường vào đối tượng nghiệp vụ không được âm thầm mở rộng dữ liệu quan sát. Danh sách cho phép phải kiểm soát **cả khóa lẫn giá trị**, không chỉ đổi tên khóa hoặc cắt ngắn chuỗi. Băm định danh cũng không tự biến định danh đó thành dữ liệu không nhạy cảm.

## Thuộc tính, sự kiện, lỗi và log không thay thế nhau

| Thành phần | Câu hỏi nó trả lời | Ví dụ trong bài |
|---|---|---|
| Thuộc tính span | Lần xử lý thuộc nhóm nào, kết quả cuối là gì? | `app.outcome=failed` |
| Sự kiện trên span | Mốc nào đã xảy ra trong thời gian sống của thao tác? | `app.operation.failed` |
| Trạng thái span | Thao tác có lỗi theo hợp đồng của nó không? | `StatusCode.ERROR` |
| Log | Bản ghi nào cần đọc hoặc truy vấn, và thuộc thao tác nào? | `quote.failed` kèm `trace_id`, `span_id` |

Một sự kiện không tự đặt trạng thái span. Gọi `logger.error` cũng không tự biến span thành lỗi. Ngược lại, đặt `ERROR` không tự tạo một log có đủ thông tin nghiệp vụ. Quyết định ghi gì thuộc hợp đồng quan sát của ứng dụng.

Trong fixture:

- `accepted`: kiểm tra và tính toán hoàn tất. Giữ status mặc định `UNSET` và đặt kết quả nghiệp vụ là `accepted`.
- `rejected`: số lượng không nằm trong miền 1–20 hoặc kênh không hợp lệ. Đây là kết quả dự kiến của thao tác đánh giá, không phải hỏng hóc. Span cha và span kiểm tra giữ `UNSET`.
- `failed`: bước tính toán không thực hiện được. Span `quote.compute` và span `quote.evaluate` đều mang `ERROR`, vì cả hai thao tác đều thất bại theo hợp đồng đã chọn.

`UNSET` không có nghĩa “chưa kết thúc”. Nó là giá trị trạng thái mặc định. Không bắt buộc đặt `OK` cho mọi thành công; đặc biệt không đặt `OK` trong `finally` vì có thể che trạng thái lỗi. Các giá trị status được mô tả trong [API trace Python](https://opentelemetry-python.readthedocs.io/en/stable/api/trace.html#opentelemetry.trace.StatusCode).

Việc một kết quả từ chối là lỗi hay không phụ thuộc thao tác được đo. Trong bài này thao tác là **đánh giá khả năng báo giá**, nên từ chối dữ liệu không hợp lệ là kết quả hợp lệ. Không suy rộng rằng mọi từ chối ở mọi hệ thống đều phải giữ `UNSET`.

## Lỗi có thông tin nhưng không mang dữ liệu ngoài ý muốn

Thông báo ngoại lệ có thể chứa dữ liệu đầu vào. Stack trace có thể lộ đường dẫn, tên tài nguyên hoặc thông tin không cần thiết. Vì thế, `record_exception(exc)`, lời gọi `logger.exception` và `exc_info=True` không phải các thao tác “miễn phí về riêng tư”.

[Đặc tả exception của OpenTelemetry](https://opentelemetry.io/docs/specs/otel/trace/exceptions/) mô tả sự kiện chuẩn tên `exception` và các trường như kiểu, thông báo, stack trace. Ví dụ này chủ ý **không phát sự kiện exception chuẩn**. Nó phát sự kiện nghiệp vụ riêng `app.operation.failed` với một mã hữu hạn; không giả rằng sự kiện đó là bản ghi ngoại lệ chuẩn đầy đủ.

Tại nơi sở hữu bước tính toán:

1. Phân loại ngoại lệ thành `compute_unavailable` hoặc `internal_failure` bằng nhánh mã cố định.
2. Gắn mã vào span và thêm đúng một sự kiện lỗi ở bước nguồn.
3. Đặt `ERROR`, không truyền `str(exc)` làm mô tả status.
4. Ghi một log lỗi khi span tính toán vẫn là span hiện tại.
5. Ném lại ngoại lệ để giữ nguyên hành vi nghiệp vụ.

Span cha chỉ tóm tắt kết quả thất bại và đặt `ERROR`. Nó không ghi lại cùng sự kiện và log một lần nữa. Như vậy cây trace vẫn cho thấy ảnh hưởng lên thao tác cha mà không nhân bản chi tiết lỗi ở mọi tầng.

`start_as_current_span` có các tùy chọn tự ghi ngoại lệ và tự đặt status. Ví dụ tắt cả hai ở những span mình tạo để chính sách dữ liệu được thực hiện thủ công, nhất quán. Đây không phải cấu hình toàn cục vô hiệu hóa lỗi trong hệ thống thật. Nếu dùng cơ chế tự động hoặc `record_exception`, phải duyệt dữ liệu được phát ra, vị trí ghi và nguy cơ trùng lặp trước. Hành vi các tùy chọn được mô tả trong [SDK trace Python](https://opentelemetry-python.readthedocs.io/en/stable/sdk/trace.html#opentelemetry.sdk.trace.Tracer.start_as_current_span).

## Sản phẩm mẫu: Fixture chỉ lưu span và log trong bộ nhớ

**Kịch bản đầu-cuối:** Một bộ đánh giá báo giá tổng hợp nhận `QuoteInput(channel, quantity, simulate_failure)`. Kênh hợp lệ là `cli`, `web`, `worker`; số lượng hợp lệ là 1–20; giá quy ước là 100 đơn vị mỗi sản phẩm. Sản phẩm gồm bộ thu span, handler log có danh sách cho phép, hàm nghiệp vụ và hàm `inspect_fixture` đối chiếu ba ca độc lập: nhận báo giá, từ chối đầu vào và lỗi tính toán giả lập.

Các khối Python trong mục này ghép theo thứ tự thành một mẫu hoàn chỉnh: import và bộ thu → instrumentation nghiệp vụ → định nghĩa hàm đối chiếu. Không có lệnh gọi hàm đối chiếu, cấu hình hệ thống toàn cục hay kết nối dịch vụ ngoài. Đầu ra mong đợi được mô tả bằng giá trị trả về, cấu trúc span và hàng log trong bộ nhớ, không phải kết quả đã chạy.

Ba quyết định thiết kế cần giữ khi đọc mẫu:

1. **Đo đúng ranh giới:** `quote.evaluate` sở hữu kết quả cuối; `quote.validate` và `quote.compute` chỉ xuất hiện khi bước tương ứng thực sự diễn ra. Nhờ vậy nhánh từ chối không làm sai số lần tính toán.
2. **Tách nghiệp vụ khỏi dữ liệu quan sát:** Hàm vẫn trả số tiền quy ước cho bên gọi, nhưng telemetry chỉ có nhóm số lượng và kết quả hữu hạn. Đổi dữ kiện đầu vào không được tự mở rộng tên span hoặc dữ liệu ghi nhận.
3. **Giữ quyền sở hữu lỗi và context:** Span tính toán ghi một sự kiện và một log trước khi kết thúc; span cha chỉ tóm tắt thất bại. Log vì thế chỉ đúng bước nguồn, còn ngoại lệ vẫn được ném lại để không đổi hành vi nghiệp vụ.

**Nhánh biên/ngoại lệ:** Số lượng 0 trả `None` sau kiểm tra và không tạo span tính toán. `simulate_failure=True` với đầu vào hợp lệ ném `CalculationUnavailable`, đặt `ERROR` ở hai span liên quan nhưng không ghi thông báo ngoại lệ. Hai nhánh này có hợp đồng quan sát khác nhau dù đều không trả một báo giá.

Mẫu bên dưới dành cho một tiến trình Python cô lập của người học, với hai gói `opentelemetry-api` và `opentelemetry-sdk` có phiên bản tương thích, được khóa trong môi trường học tập. Không cần gói xuất OTLP hay instrumentation framework. Không sử dụng runner tự động gắn exporter hoặc instrumentation có sẵn.

Thiết kế cô lập gồm:

- `TracerProvider` cục bộ, không gọi `trace.set_tracer_provider` và không ghi đè provider toàn cục.
- `Resource.get_empty()` để fixture không cần thu thập thuộc tính tài nguyên của máy. Đây không phải hướng dẫn nhận diện dịch vụ khi triển khai thật. API tài nguyên được mô tả trong [tài liệu Resource](https://opentelemetry-python.readthedocs.io/en/stable/sdk/resources.html).
- Exporter riêng chỉ thêm span đã kết thúc vào danh sách. `SimpleSpanProcessor` chuyển span kết thúc trực tiếp tới exporter, nên không cần ngủ chờ một bộ xuất theo lô.
- Logger có tên riêng, không truyền lên root, một handler chỉ tạo các dòng dữ liệu được cho phép trong danh sách. Không có handler tệp, console hoặc mạng.
- Sampler `ALWAYS_ON` để cấu trúc dự kiến của fixture xác định được. Đây không phải đề xuất bật lấy mẫu toàn bộ cho ứng dụng thật.

Giao diện exporter, `SimpleSpanProcessor` và `shutdown` có trong [SDK export Python](https://opentelemetry-python.readthedocs.io/en/stable/sdk/trace.export.html). Cài đặt exporter dưới đây là đồ dùng học tập đơn luồng, không phải hàng đợi sản xuất có giới hạn dung lượng và cơ chế chịu lỗi.

### Bộ thu trong bộ nhớ và log có ngữ cảnh

```python
import logging
from dataclasses import dataclass

from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import SpanKind, Status, StatusCode


class MemorySpans(SpanExporter):
    def __init__(self):
        self.spans = []

    def export(self, spans):
        self.spans.extend(spans)
        return SpanExportResult.SUCCESS

    def force_flush(self, timeout_millis=30000):
        return True

    def shutdown(self):
        pass


class SafeMemoryLogs(logging.Handler):
    EVENTS = {
        "quote.accepted": "accepted",
        "quote.rejected": "rejected",
        "quote.failed": "failed",
        "fixture.outside": "outside",
    }
    LEVELS = {logging.INFO: "INFO", logging.ERROR: "ERROR"}

    def __init__(self, rows):
        super().__init__()
        self.rows = rows

    def emit(self, record):
        # Không định dạng message tùy ý, không serialize LogRecord.__dict__.
        if not isinstance(record.msg, str) or record.args:
            return
        if record.msg not in self.EVENTS:
            return
        if record.levelno not in self.LEVELS:
            return
        outcome = self.EVENTS[record.msg]
        if getattr(record, "outcome", None) != outcome:
            return
        row = {
            "event": record.msg,
            "level": self.LEVELS[record.levelno],
            "outcome": outcome,
        }
        context = trace.get_current_span().get_span_context()
        if context.is_valid:
            row["trace_id"] = f"{context.trace_id:032x}"
            row["span_id"] = f"{context.span_id:016x}"
            row["trace_flags"] = f"{int(context.trace_flags):02x}"
        # Bỏ qua hoàn toàn exc_info, stack_info và mọi extra chưa duyệt.
        self.rows.append(row)
```

Handler tự tạo này minh họa đường dữ liệu nhỏ và kiểm soát được. Nó chỉ phục vụ logger thuộc fixture, không phải bộ lọc bảo mật thay thế cho toàn bộ hệ thống logging. Các logger hoặc handler khác vẫn có chính sách riêng. Cơ chế handler, `extra`, level và `propagate` được mô tả trong [logging của Python](https://docs.python.org/3.12/library/logging.html).

### Instrumentation ở ranh giới nghiệp vụ

```python
CHANNELS = {"cli", "web", "worker"}
SPAN_POLICY = {
    "kind": SpanKind.INTERNAL,
    "record_exception": False,
    "set_status_on_exception": False,
}


@dataclass(frozen=True)
class QuoteInput:
    channel: str
    quantity: int
    simulate_failure: bool = False


class CalculationUnavailable(Exception):
    pass


def quantity_bucket(quantity):
    if 1 <= quantity <= 5:
        return "1_5"
    if 6 <= quantity <= 20:
        return "6_20"
    return "out_of_range"


def evaluate_quote(request, tracer, logger):
    # Chỉ fixture tạo một root mới cho mỗi ca độc lập.
    with tracer.start_as_current_span(
        "quote.evaluate",
        context=Context(),
        attributes={
            "app.channel": (
                request.channel if request.channel in CHANNELS else "other"
            ),
            "app.quantity.bucket": quantity_bucket(request.quantity),
        },
        **SPAN_POLICY,
    ) as operation:
        try:
            with tracer.start_as_current_span(
                "quote.validate", **SPAN_POLICY
            ) as validation:
                accepted = (
                    request.channel in CHANNELS
                    and 1 <= request.quantity <= 20
                )
                validation.set_attribute(
                    "app.validation.result",
                    "accepted" if accepted else "rejected",
                )

            if not accepted:
                operation.set_attribute("app.outcome", "rejected")
                operation.add_event(
                    "app.quote.rejected",
                    {"app.reason": "invalid_input"},
                )
                logger.info("quote.rejected", extra={"outcome": "rejected"})
                return None

            with tracer.start_as_current_span(
                "quote.compute", **SPAN_POLICY
            ) as computation:
                try:
                    if request.simulate_failure:
                        raise CalculationUnavailable("fixture_only")
                    # Giá quy ước tổng hợp: 100 đơn vị cho mỗi sản phẩm.
                    total = request.quantity * 100
                except Exception as exc:
                    code = (
                        "compute_unavailable"
                        if isinstance(exc, CalculationUnavailable)
                        else "internal_failure"
                    )
                    computation.set_attribute("app.error.code", code)
                    computation.add_event(
                        "app.operation.failed", {"app.error.code": code}
                    )
                    computation.set_status(Status(StatusCode.ERROR))
                    logger.error("quote.failed", extra={"outcome": "failed"})
                    raise

            operation.set_attribute("app.outcome", "accepted")
            logger.info("quote.accepted", extra={"outcome": "accepted"})
            return total
        except Exception:
            operation.set_attribute("app.outcome", "failed")
            operation.set_status(Status(StatusCode.ERROR))
            raise
```

`QuoteInput` chỉ nhận những đối tượng tổng hợp đúng kiểu trong bài. `dataclass` không tự kiểm tra kiểu lúc chạy; mã này không thay thế bộ kiểm tra dữ liệu ở biên API. `simulate_failure` là công tắc fixture do người học kiểm soát, không phải trường được đưa lên API công khai.

Hai chi tiết về context cần đọc kỹ:

- `start_as_current_span` vừa tạo span vừa làm nó thành span hiện tại trong khối `with`; khi thoát khối, span kết thúc và context trước đó được khôi phục. Vì vậy span tính toán tự nhận span đánh giá làm cha và log trong khối đó nhận ID của span tính toán.
- `context=Context()` trên span ngoài cùng cố ý tách từng ca fixture khỏi context xung quanh. **Không sao chép lựa chọn này vào lớp nghiệp vụ của web app**: nó sẽ cắt quan hệ với span đầu vào. Khi tích hợp ứng dụng, lớp nghiệp vụ thường tiếp tục context hiện tại do adapter hợp lệ cung cấp.

Không truyền đối tượng span qua biến toàn cục và không dùng trace ID làm khóa phân quyền, khóa nghiệp vụ hoặc bằng chứng ai đã thực hiện yêu cầu. Correlation chỉ là quan hệ quan sát, không phải xác thực.

### Đọc liên kết log–trace đúng cách

Một log nằm trong span con có cùng `trace_id` với cả cây nhưng có `span_id` của **span con hiện tại**, không phải span cha. Lọc theo `trace_id` tìm toàn bộ lần xử lý; lọc thêm `span_id` khoanh đúng giai đoạn.

Trong định dạng log không phải OTLP, OpenTelemetry khuyến nghị các trường `trace_id`, `span_id`, `trace_flags`. ID được biểu diễn dạng hex chữ thường; trace ID dài 32 ký tự và span ID dài 16 ký tự. Fixture chỉ thêm chúng khi context hợp lệ và không bịa một ID khác khi thiếu context. Xem [quy ước trace context trong log](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/) và [quy tắc định danh trace](https://opentelemetry.io/docs/specs/otel/trace/api/#retrieving-the-traceid-and-spanid).

Không cần chép hai ID này thành thuộc tính trên mọi span: ngữ cảnh span đã có chúng. Một log có ID hợp lệ cũng không đảm bảo trace có mặt tại nơi lưu trữ. Lấy mẫu, giới hạn bộ đệm, lỗi exporter hoặc thời gian lưu có thể làm trace không truy xuất được. Correlation không phải bảo đảm giao nhận.

Ở đây handler lấy context đồng bộ ngay khi phát log. Nếu sau này đưa log qua hàng đợi, phải chụp context **trước khi enqueue**, không tra span hiện tại ở luồng tiêu thụ. Context của luồng đó không nhất thiết thuộc thao tác đã tạo log.

OpenTelemetry cũng cung cấp [logging instrumentation cho Python](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) với các trường như `otelTraceID` và `otelSpanID`. Đó là tên trường được chèn vào `LogRecord`, không phải lý do tự đổi tên trường JSON chuẩn tùy ý. Fixture không cài hoặc kích hoạt cơ chế này; không trộn thêm một cấu hình tự động rồi giả định nó không gây ghi log hai lần.

### Đối chiếu bằng các ca xác định, không bằng ID cố định

Ba ca độc lập có dữ kiện như sau. Mỗi ca tạo trace riêng, không cộng dồn số lượng hoặc kết quả báo giá giữa các ca.

| Ca | Đầu vào tổng hợp | Kết quả nghiệp vụ | Span dự kiến |
|---|---|---|---|
| A | Kênh `web`, số lượng 2, không lỗi giả lập | 200 đơn vị quy ước | Đánh giá, kiểm tra, tính toán |
| B | Kênh `cli`, số lượng 0, không lỗi giả lập | `None`, bị từ chối | Đánh giá, kiểm tra |
| C | Kênh `worker`, số lượng 2, có lỗi giả lập | Ném `CalculationUnavailable` | Đánh giá, kiểm tra, tính toán |

Đoạn dưới định nghĩa một hàm kiểm tra cho fixture, **không gọi hàm**. Các assertion mô tả tiêu chí mong đợi từ thiết kế, không khẳng định kết quả đã đo. Chỉ sử dụng trong tiến trình học tập cô lập, không có cấu hình logging/instrumentation bên ngoài. Nếu logger cùng tên đã có handler hoặc filter, fixture dừng thay vì tháo cấu hình không thuộc quyền sở hữu của nó.

```python
def inspect_fixture():
    logger = logging.getLogger("lesson_owned.quote_fixture")
    if logger.handlers or logger.filters or logger.disabled:
        raise RuntimeError("fixture_logger_not_isolated")

    old_level, old_propagate = logger.level, logger.propagate
    rows = []
    handler = SafeMemoryLogs(rows)
    exporter = MemorySpans()
    provider = TracerProvider(
        sampler=ALWAYS_ON,
        resource=Resource.get_empty(),
        shutdown_on_exit=False,
    )
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("lesson_owned.quote_instrumentation")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(handler)

    try:
        assert evaluate_quote(QuoteInput("web", 2), tracer, logger) == 200
        assert evaluate_quote(QuoteInput("cli", 0), tracer, logger) is None
        try:
            evaluate_quote(QuoteInput("worker", 2, True), tracer, logger)
        except CalculationUnavailable:
            pass
        else:
            raise AssertionError("expected_fixture_failure")

        # Ép context trống riêng cho kiểm tra log ngoài span.
        token = trace.set_span_in_context(trace.INVALID_SPAN)
        from opentelemetry.context import attach, detach
        handle = attach(token)
        try:
            logger.info("fixture.outside", extra={"outcome": "outside"})
        finally:
            detach(handle)

        spans = exporter.spans
        assert len(spans) == 8
        assert {s.name for s in spans} == {
            "quote.evaluate", "quote.validate", "quote.compute"
        }
        roots = [s for s in spans if s.name == "quote.evaluate"]
        assert len(roots) == 3
        assert all(s.parent is None for s in roots)
        assert len({s.context.trace_id for s in roots}) == 3

        root_by_outcome = {s.attributes["app.outcome"]: s for s in roots}
        for outcome, count in (("accepted", 3), ("rejected", 2), ("failed", 3)):
            root = root_by_outcome[outcome]
            group = [s for s in spans if s.context.trace_id == root.context.trace_id]
            assert len(group) == count
            for child in group:
                if child is not root:
                    assert child.parent.span_id == root.context.span_id
                    assert child.parent.trace_id == root.context.trace_id

        failed_compute = next(
            s for s in spans
            if s.name == "quote.compute" and s.status.status_code == StatusCode.ERROR
        )
        assert len(failed_compute.events) == 1
        event = failed_compute.events[0]
        assert event.name == "app.operation.failed"
        assert dict(event.attributes) == {"app.error.code": "compute_unavailable"}
        assert root_by_outcome["failed"].status.status_code == StatusCode.ERROR
        assert root_by_outcome["accepted"].status.status_code == StatusCode.UNSET
        assert root_by_outcome["rejected"].status.status_code == StatusCode.UNSET
        assert all(e.name != "exception" for s in spans for e in s.events)

        assert len(rows) == 4
        failed_log = next(r for r in rows if r["event"] == "quote.failed")
        assert failed_log["trace_id"] == f"{failed_compute.context.trace_id:032x}"
        assert failed_log["span_id"] == f"{failed_compute.context.span_id:016x}"
        outside = next(r for r in rows if r["event"] == "fixture.outside")
        assert "trace_id" not in outside and "span_id" not in outside

        allowed_span_keys = {
            "app.channel", "app.quantity.bucket", "app.outcome",
            "app.validation.result", "app.error.code",
        }
        allowed_log_keys = {
            "event", "level", "outcome", "trace_id", "span_id", "trace_flags",
        }
        assert all(set(s.attributes) <= allowed_span_keys for s in spans)
        assert all(set(r) <= allowed_log_keys for r in rows)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)
        logger.propagate = old_propagate
        handler.close()
        provider.shutdown()
```

Không kiểm tra ID bằng một chuỗi chép từ ví dụ: SDK tạo ID cho từng span. Kiểm tra **quan hệ** giữa các ID. Cũng không suy ra cha–con từ thứ tự trong `exporter.spans`; span con thường kết thúc trước span cha.

Cấu trúc chẩn đoán mong đợi cho ca C:

```text
trace T
  quote.evaluate   status=ERROR, app.outcome=failed
    quote.validate status=UNSET, app.validation.result=accepted
    quote.compute  status=ERROR, app.error.code=compute_unavailable
      event app.operation.failed {app.error.code=compute_unavailable}

log quote.failed: trace_id=T, span_id=ID của quote.compute, outcome=failed
```

`T` và phần mô tả ID là ký hiệu giải thích, không phải ID hợp lệ để đưa vào một log thật. Log từ chối của ca B gắn với span đánh giá vì khối kiểm tra đã kết thúc. Log ngoài span không có trường ID. Những khác biệt này kiểm chứng vị trí phát log, không phải chỉ kiểm chứng chuỗi định dạng.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Cách sửa trong fixture |
|---|---|---|
| Tên span thay đổi liên tục | Ghép số lượng, thời gian hoặc định danh vào tên | Giữ ba tên cố định; dùng thuộc tính hữu hạn |
| Log lỗi trỏ vào span cha | Ghi log sau khi thoát khối tính toán | Ghi ở nơi lỗi xảy ra khi span con còn hiện tại |
| Có log ERROR nhưng span vẫn `UNSET` | Nhầm level log với trạng thái span | Đặt status rõ tại ranh giới sở hữu thao tác |
| Có hai sự kiện cho cùng ngoại lệ | Vừa ghi thủ công vừa dùng tự ghi ngoại lệ | Chọn một cơ chế theo chính sách đã duyệt |
| Trace có dữ liệu ngoài bảng cho phép | Chép đối tượng hoặc thông báo lỗi vào telemetry | Chỉ chọn trường và ánh xạ giá trị ở nhánh mã cố định |
| Ca từ chối vẫn có span tính toán | Đặt span trước khi biết có thực hiện bước đó hay không | Chỉ tạo span khi bước thực sự bắt đầu |
| Cây trace bị cắt ở lớp nghiệp vụ | Mang `Context()` của fixture vào tích hợp thật | Giữ context hiện tại ở biên ứng dụng thích hợp |
| Log không hiện trong bộ thu | Logger bị tắt, level chặn hoặc cấu hình ngoài can thiệp | Duyệt điều kiện cô lập; không sửa root logger để thử |

Một bảng điều khiển trống không tự chứng minh mã không chạy. Cần tách các câu hỏi: span có được tạo không, có được ghi không, có kết thúc không, exporter nào nhận nó và log có chụp đúng context không. Trong bài này chỉ xem bộ thu trong bộ nhớ; không thử bằng cách trỏ mã sang dịch vụ đang chạy.

## Bài thực hành

Năm bài độc lập dưới đây đi từ đọc luồng xử lý đến duyệt chính sách và thiết kế biến thể. Chỉ phân tích trên giấy với fixture và dữ liệu tổng hợp đã cho; không yêu cầu sửa mã, gọi hàm, cài gói hay kết nối hệ thống.

1. **Đọc nhánh kiểm tra đầu vào.** Với `QuoteInput("partner_fixture", 3)`, span cha nhận `app.channel` nào, có span tính toán không và kết quả nghiệp vụ là gì? Đầu ra cần nộp: tên các span xuất hiện, giá trị nhóm số lượng, outcome và status của span cha; xác định log gắn với span nào. Không coi ánh xạ kênh telemetry là bước làm hợp lệ đầu vào.
2. **Đối chiếu correlation khi có lỗi.** Xét riêng ca C: `QuoteInput("worker", 2, True)`. Nếu di chuyển `logger.error("quote.failed", extra={"outcome": "failed"})` ra ngoài khối `quote.compute` nhưng vẫn trong khối `quote.evaluate`, hai trường ID của log thay đổi thế nào? Giả sử log được phát ở nhánh bắt lỗi của span cha sau khi span tính toán đã đóng. Đầu ra cần nộp: bảng trước/sau cho nguồn `trace_id`, nguồn `span_id` và một câu mô tả phần chẩn đoán bị mất độ chính xác; không điền ID cụ thể.
3. **Thiết kế một mốc nghiệp vụ.** Trong một biến thể độc lập chỉ dùng quy tắc giá tổng hợp, muốn biết có chọn quy tắc giá dự phòng hay không nhưng chưa cần thời lượng riêng. Nên thêm span hay sự kiện? Đầu ra cần nộp: một tên ổn định, vị trí phát, tập khóa/giá trị hữu hạn và điều kiện để sau này cần span con. Không thêm biến thể này vào mã fixture gốc.
4. **Rà soát hợp đồng dữ liệu.** Một đề xuất thay đổi muốn thêm `str(exc)` vào status và `vars(request)` vào log. Nêu hai vi phạm hợp đồng dữ liệu, không dùng dữ liệu thật để minh họa. Đầu ra cần nộp: bảng hai dòng gồm cách làm sai, hệ quả và cách thay thế cụ thể bằng các trường đã được duyệt trong bài.
5. **Tổng hợp hợp đồng cho nhánh dự phòng.** Thiết kế trên giấy một biến thể độc lập: đầu vào hợp lệ, lần tính chính ném `CalculationUnavailable`, nhưng hợp đồng cho phép tính lại bằng quy tắc dự phòng tổng hợp và báo giá cuối cùng hợp lệ. Có bắt buộc đặt span đánh giá thành `ERROR` không? Đầu ra cần nộp: outcome của span cha, status của span cha và span lần thử chính, mốc ghi nhận dự phòng, cùng giải thích theo kết quả từng thao tác thay vì số lần bắt ngoại lệ. Không thay đổi kỳ vọng của ca C trong fixture gốc, nơi lỗi vẫn được ném ra ngoài.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Kênh được ánh xạ thành `other`; nhóm số lượng là `1_5`. Kiểm tra từ chối vì kênh không thuộc danh sách, chỉ có `quote.evaluate` và `quote.validate`, không tạo `quote.compute`. Kết quả là `None`, `app.outcome=rejected`, status span cha là `UNSET`; log `quote.rejected` gắn với span đánh giá sau khi span kiểm tra kết thúc. Việc ánh xạ telemetry không sửa đầu vào thành hợp lệ.
2. Trước khi chuyển, `trace_id` thuộc trace của ca C và `span_id` thuộc `quote.compute`. Sau khi chuyển vào nhánh bắt lỗi ở cha, `trace_id` vẫn thuộc cùng trace nhưng `span_id` thuộc `quote.evaluate`, vì đó là span hiện tại. Liên kết tới bước nguồn lỗi bị kém chính xác hơn dù vẫn tìm được cả lần xử lý bằng trace ID.
3. Một sự kiện riêng như `app.pricing.fallback_selected` trên span đánh giá còn hiện tại, chỉ cho phép `app.fallback.reason=fixture_rule_unavailable`, là đủ cho mốc lựa chọn. Hợp đồng mới phải duyệt cả tên, khóa và giá trị này trước khi dùng; không tự truyền nội dung lỗi vào trường reason. Nếu sau đó cần đo thời lượng cả bước tính giá dự phòng, mới cân nhắc span con. Tên và khóa này vẫn là quy ước ứng dụng.
4. Bảng đối chiếu:

   | Cách làm sai | Hệ quả | Thay thế được duyệt |
   |---|---|---|
   | Đưa `str(exc)` vào mô tả status | Bỏ qua phân loại giá trị, có thể mang dữ liệu tùy ý | Đặt `Status(StatusCode.ERROR)` không kèm mô tả; ánh xạ lỗi thành `app.error.code=compute_unavailable` hoặc `internal_failure` tại bước tính toán |
   | Đưa `vars(request)` vào log | Xuất toàn bộ trường hiện tại và tương lai, phá danh sách cho phép | Với lỗi tính toán, chỉ phát `quote.failed` với `outcome=failed`; handler giữ các trường đã duyệt và thêm context hợp lệ |

   Giới hạn độ dài không giải quyết hai vấn đề này vì dữ liệu ngắn vẫn có thể nhạy cảm hoặc ngoài hợp đồng.
5. Không tự động đặt lỗi cho cha. Với hợp đồng biến thể đã cho, span cha có `app.outcome=accepted` và có thể giữ `UNSET`, vì báo giá cuối cùng hợp lệ; span của lần thử chính vẫn có thể mang `ERROR` vì thao tác riêng đó thất bại. Ghi sự kiện lựa chọn dự phòng với dữ liệu hữu hạn như bài 3. Không đặt `OK` để xóa lỗi đã gắn cho cùng span: phải xác định ngay từ thiết kế thao tác nào thất bại và thao tác nào vẫn hoàn thành. Ca C gốc vẫn có outcome `failed`, status cha `ERROR` và ném lại ngoại lệ vì không có nhánh dự phòng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không tạo một span cho từng phép gán hoặc từng dòng mã? Khi nào một span con có ý nghĩa hơn một sự kiện?
2. Một hàm nghiệp vụ được gọi từ HTTP handler có nhất thiết dùng `SpanKind.SERVER` không? Phân biệt trách nhiệm của span vận chuyển và span nghiệp vụ.
3. Một span đã kết thúc với `UNSET` có phải chưa hoàn thành không? Tại sao đặt `OK` trong `finally` là cách xử lý không phù hợp?
4. Hai tùy chọn `record_exception=False` và `set_status_on_exception=False` trong mẫu tách hai trách nhiệm nào? Nếu tắt chúng mà quên xử lý thủ công thì điều gì bị thiếu?
5. Log có trace ID hợp lệ có bảo đảm truy xuất được trace không? Nêu hai nguyên nhân làm correlation có ID nhưng thiếu trace tại nơi lưu trữ.
6. Khi đưa log qua hàng đợi, vì sao phải chụp context trước khi enqueue thay vì tra span hiện tại ở luồng tiêu thụ? Nếu thực sự không có context hợp lệ, có nên tự sinh ID để điền đủ trường không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Span đo một thao tác có ranh giới, thời lượng và kết quả hữu ích; tạo theo từng dòng làm số span tăng mà không tạo đơn vị chẩn đoán có ý nghĩa. Dùng span con khi cần đo thời lượng và kết quả riêng của một bước; dùng sự kiện cho một mốc tức thời trong thao tác đang có.
2. Không. Span vận chuyển mô tả tiếp nhận yêu cầu HTTP; span nghiệp vụ mô tả đánh giá báo giá bên trong nên dùng `INTERNAL` trong mẫu. Chúng có thể cùng trace nhưng không nên biến lớp nghiệp vụ thành một HTTP server giả hoặc đo trùng ranh giới đã được instrumentation đo.
3. Không. Kết thúc và status là hai khái niệm độc lập, `UNSET` là status mặc định. `finally` chạy cả khi thất bại; đặt `OK` ở đó có thể che lỗi. Hãy đặt status theo hợp đồng kết quả thay vì theo việc đã thoát khối mã.
4. Tùy chọn đầu ngăn context manager tự ghi sự kiện ngoại lệ, tùy chọn sau ngăn tự đặt status lỗi khi ngoại lệ thoát khỏi khối. Mẫu tự phân loại mã, phát sự kiện an toàn và đặt `ERROR`; nếu quên các bước đó, lỗi có thể thoát ra mà span vẫn `UNSET` và thiếu dấu vết đã duyệt.
5. Không. Lấy mẫu có thể không giữ trace; lỗi exporter, giới hạn bộ đệm hoặc thời gian lưu cũng có thể làm trace không còn ở nơi truy vấn. ID chỉ biểu thị quan hệ, không xác nhận việc ghi nhận hay giao nhận thành công.
6. Luồng tiêu thụ có context riêng, có thể không có span hoặc đang làm việc khác, nên tra ở đó sẽ mất hoặc gắn sai quan hệ của log gốc. Chụp các ID hợp lệ tại nơi tạo log; khi không có context hợp lệ thì bỏ các trường ID, không tự sinh liên kết không có thật.

</details>

## Mang nguyên tắc vào ứng dụng Python mà không mang theo fixture

Trong ứng dụng thật, giữ phần quyết định nghiệp vụ và tên span ổn định khi lớp gọi chuyển từ CLI sang web hoặc worker. Provider, resource nhận diện dịch vụ, exporter, giới hạn và chính sách lấy mẫu thuộc cấu hình khởi động của ứng dụng, không nằm trong mỗi lần gọi hàm. Tái sử dụng instrumentation framework đúng phạm vi, không tạo một HTTP span thứ hai để bao lại span đã có.

Không mang `ALWAYS_ON`, exporter danh sách không giới hạn, `Resource.get_empty()` hay thao tác ép root của fixture thành cấu hình phát hành. Với API và tác vụ nền, context phải được truyền qua ranh giới phù hợp; bài này không mô phỏng truyền context qua mạng, hàng đợi hoặc tiến trình. Một span chỉ đo phần việc thực sự nằm trong vòng đời của nó, không tự đo thời gian công việc tách rời tiếp tục chạy sau khi span đã đóng.

Khi đóng gói ứng dụng, khóa các phiên bản OpenTelemetry tương thích và xem lại tài liệu chính thức cho phiên bản đó. Các liên kết trong bài đối chiếu giao diện API/SDK được dùng, không hứa rằng mọi phiên bản cũ hay mọi gói instrumentation đều có hành vi giống nhau. Không cần phụ thuộc các API thử nghiệm để có span nghiệp vụ hữu ích.

Điểm cốt lõi là một hợp đồng quan sát nhỏ nhưng rõ: **đo đúng ranh giới, đặt tên không biến động theo dữ liệu, chỉ ghi trường được duyệt, mô tả lỗi một lần ở nơi sở hữu và chụp context ngay lúc tạo log**.

## Checklist trước khi xuất bản

- [ ] Mỗi span tương ứng một thao tác có điểm bắt đầu/kết thúc rõ; nhánh từ chối không tạo `quote.compute`.
- [ ] Ba tên `quote.evaluate`, `quote.validate`, `quote.compute` không chứa số lượng, thời gian hay định danh của từng lần xử lý.
- [ ] Thuộc tính span được duyệt cả khóa lẫn giá trị; kênh ngoài danh sách ánh xạ thành `other`, không tự trở thành đầu vào hợp lệ.
- [ ] Các nhánh accepted/rejected/failed có outcome và status theo hợp đồng; từ chối dự kiến không bị đồng nhất với hỏng tính toán.
- [ ] Lỗi tính toán chỉ tạo một sự kiện nghiệp vụ tại bước nguồn và một log lỗi trong span con; span cha chỉ tóm tắt thất bại.
- [ ] Chính sách tự ghi ngoại lệ và tự đặt status được kiểm tra cùng phần xử lý thủ công; không có đường phát thông báo lỗi hay stack trace ngoài danh sách cho phép.
- [ ] Log lỗi lấy context khi `quote.compute` còn hiện tại; log từ chối/accepted liên kết span cha; log ngoài span không có ID giả.
- [ ] Tiêu chí đối chiếu dùng quan hệ trace ID/span ID, không dùng chuỗi ID cố định hoặc thứ tự kết thúc span để suy ra cha–con.
- [ ] Đặc tả ba ca độc lập dự kiến tổng cộng 8 span và 4 hàng log, gồm log ngoài span; các con thuộc đúng cha và ca từ chối chỉ có 2 span.
- [ ] Fixture chỉ dùng provider, exporter trong bộ nhớ và logger thuộc quyền sở hữu; có cleanup, không thay root logger hay provider toàn cục, không có đầu ra tệp/mạng.
- [ ] Ranh giới an toàn được giữ: chỉ dữ liệu tổng hợp đúng kiểu, không bí mật, không hệ thống thật và không có tuyên bố đã chạy khi chỉ đọc/duyệt tài liệu.
- [ ] Khi xem xét tích hợp, không sao chép thao tác ép root `Context()`, sampler `ALWAYS_ON`, resource rỗng hoặc bộ thu danh sách không giới hạn thành cấu hình phát hành.

## Tài liệu tham khảo

- [OpenTelemetry Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/) — Tra cứu tên span có ý nghĩa thống kê, quan hệ context, thuộc tính, sự kiện, trạng thái và kiểu span.
- [OpenTelemetry Python SDK: Trace](https://opentelemetry-python.readthedocs.io/en/stable/sdk/trace.html) — Tra cứu `TracerProvider`, `start_as_current_span` và các tùy chọn xử lý ngoại lệ trong context manager.
- [OpenTelemetry Python SDK: Trace Export](https://opentelemetry-python.readthedocs.io/en/stable/sdk/trace.export.html) — Tra cứu hợp đồng `SpanExporter`, `SimpleSpanProcessor` và vòng đời shutdown của bộ thu dùng trong mẫu.
- [OpenTelemetry: Exceptions in Spans](https://opentelemetry.io/docs/specs/otel/trace/exceptions/) — Phân biệt sự kiện exception chuẩn với sự kiện nghiệp vụ riêng và rà soát rủi ro của thông báo/stack trace.
- [OpenTelemetry: Trace Context in Non-OTLP Log Formats](https://opentelemetry.io/docs/specs/otel/compatibility/logging_trace_context/) — Tra cứu các trường correlation `trace_id`, `span_id`, `trace_flags` và biểu diễn ID trong log.
- [Python 3.12: logging](https://docs.python.org/3.12/library/logging.html) — Tra cứu handler, `LogRecord`, level, `extra` và `propagate` để hiểu đường đi của log trong fixture.
