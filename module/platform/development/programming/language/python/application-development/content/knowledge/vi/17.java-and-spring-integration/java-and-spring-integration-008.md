# Truyền trace context và request ID giữa Python với Spring để đối chiếu log, độ trễ và lỗi tích hợp

> **Trọng tâm bài học:** Ghép log Python và Spring bằng request ID đã kiểm tra, đồng thời dùng trace context để dựng đúng quan hệ giữa từng thao tác và giải thích độ trễ. **Nguyên tắc cốt lõi:** Extract context ở đầu vào, tạo span riêng rồi inject từ context đang hoạt động ở đầu ra; mọi ID quan sát đều không thay thế xác thực hay quyền truy cập.

## Mục tiêu học tập

- Phân biệt trace ID, span ID, parent ID và request ID bằng vai trò và phạm vi sống của chúng.
- Thiết kế hợp đồng truyền `traceparent`, `tracestate` và `X-Request-ID` giữa FastAPI/HTTPX với Spring MVC.
- Áp dụng `ContextVar` và MDC có dọn scope để không trộn dữ liệu giữa các yêu cầu.
- Kiểm chứng cùng trace ID, span ID riêng và quan hệ cha-con bằng fixture cục bộ có kiểm soát.
- Phân tích thời lượng span lồng nhau, phân loại timeout, lỗi HTTP và lỗi xuất dữ liệu tracing.

Một yêu cầu tới ứng dụng Python có thể gọi dịch vụ Spring, chờ truy vấn cơ sở dữ liệu rồi nhận lỗi từ một hệ thống phía sau. Log ở từng tiến trình đều đúng nhưng vẫn khó ghép lại nếu không biết những bản ghi nào thuộc cùng một luồng xử lý. Gắn cùng một chuỗi vào mọi log giúp tìm kiếm, nhưng chưa đủ để biết lần gọi nào là cha, lần gọi nào là con và phần chờ nào gây ra độ trễ.

Bài học này xây dựng quy ước tương quan cho ứng dụng Python tích hợp Java/Spring: dùng W3C Trace Context để giữ quan hệ giữa các span, dùng request ID cho tra cứu vận hành, và ghi log có cấu trúc để đối chiếu lỗi. Ví dụ chỉ dùng hai dịch vụ thử nghiệm trên máy cục bộ, không chứa thông tin xác thực hay dữ liệu thật. Mục đích là quan sát và chẩn đoán phòng vệ, không thay đổi quyền truy cập của bất kỳ yêu cầu nào.

## 1. Phân biệt trace ID, span ID và request ID

| Thành phần | Đại diện cho điều gì? | Thay đổi khi nào? | Công dụng chính |
| --- | --- | --- | --- |
| Trace ID | Toàn bộ một luồng xử lý phân tán | Khi bắt đầu trace mới | Tìm các span liên quan trên nhiều dịch vụ |
| Span ID | Một thao tác cụ thể trong trace | Mỗi span mới có ID riêng | Phân biệt xử lý phía máy chủ, lần gọi HTTP, truy vấn hoặc thao tác nền |
| Parent span ID | Span cha trực tiếp | Theo quan hệ tạo span | Dựng cây phụ thuộc và xác định đường đi của yêu cầu |
| Request ID | Nhãn tra cứu do ứng dụng hoặc cổng vào quản lý | Theo hợp đồng của hệ thống | Hỗ trợ tra cứu log, trao đổi mã tham chiếu với người vận hành |

Trace ID của W3C Trace Context là 16 byte, thường biểu diễn bằng 32 ký tự hex. Span ID là 8 byte, biểu diễn bằng 16 ký tự hex. Các giá trị toàn số không không phải ID hợp lệ. Không lấy một UUID tùy ý rồi đặt vào vị trí span ID hay tự ghép trace ID từ request ID.

Trong bài này, `X-Request-ID` là tên header theo quy ước nội bộ, không phải thành phần của W3C Trace Context. Quy ước được chọn là:

- Ở đầu vào, nhận đúng một request ID hợp lệ hoặc tạo ID mới.
- Giữ request ID đó qua các lời gọi đồng bộ phục vụ cùng yêu cầu đầu vào.
- Trả request ID về trong response để người gọi có mã tra cứu.
- Tạo span mới cho từng thao tác; không dùng request ID để thay thế trace ID hay span ID.

Một hệ thống khác có thể tạo request ID riêng cho mỗi chặng. Khi đó cần thêm trường phân biệt ID đầu vào và ID cục bộ. Điều quan trọng là định nghĩa rõ hợp đồng, không trộn hai cách hiểu trong cùng một tên trường.

> Request ID, trace ID và cờ lấy mẫu đều là dữ liệu quan sát. Chúng không chứng minh danh tính, quyền hạn hoặc độ tin cậy của người gọi. Hai yêu cầu có thể mang cùng request ID do người gọi tự gửi; không dùng ID này làm khóa nghiệp vụ hoặc khóa chống xử lý trùng.

## 2. Hợp đồng truyền context trên HTTP

### 2.1. `traceparent` và `tracestate`

Một `traceparent` phiên bản `00` trong dữ liệu thử nghiệm có dạng:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Bốn phần lần lượt là phiên bản, trace ID, parent ID và trace flags. Bit thấp nhất của flags cho biết quyết định sampled được truyền từ phía trước. Không diễn giải toàn bộ trường flags như một giá trị Boolean tùy ý.

Parent ID trong header là ID của span đang truyền context ra ngoài, không phải ID mà máy chủ nhận bắt buộc phải dùng cho span mới. Khi instrumentation HTTP tạo client span, header tới dịch vụ phía sau phải mang ID của client span đó. Máy chủ nhận tạo server span mới có parent tương ứng.

`tracestate` mang trạng thái phục vụ tương tác giữa các nhà cung cấp tracing. Để bộ truyền chuẩn xử lý tính hợp lệ và thứ tự của trường này. Không dùng nó để nhét email, mã đơn hàng, token hay thông báo lỗi. `baggage` là một cơ chế khác, không tự nhiên trở thành log field, và không cần bật chỉ để có trace ID. Bài học không truyền baggage.

### 2.2. Luồng kỳ vọng

```mermaid
flowchart LR
    U["Người gọi: context tùy chọn"] --> P["Python: extract context và kiểm tra request ID"]
    P --> A["Python: server span A"]
    A --> B["Python: client span B, inject context"]
    B --> C["Spring: extract context, server span C"]
    C --> D["Span con: DB hoặc HTTP nếu có"]
    A --> LP["Log Python: trace ID, span ID, request ID"]
    C --> LS["Log Spring: trace ID, span ID, request ID"]
    LP --> Q["Đối chiếu log và cây span"]
    LS --> Q
```

A, B và C có cùng trace ID nhưng có span ID khác nhau. Trong backend tracing, C có parent là B. Nếu chỉ copy nguyên header nhận từ người gọi rồi chuyển tiếp, hệ thống có thể làm mất chặng Python trong cây trace. Nếu tạo trace ID mới tại mỗi dịch vụ, việc tìm kiếm theo trace ID cũng bị đứt.

Quy tắc quan trọng nhất là **extract ở đầu vào, tạo span phù hợp, inject từ context đang hoạt động ở đầu ra**. HTTP instrumentation của OpenTelemetry hoặc Micrometer thực hiện các bước này; mã nghiệp vụ không cần tự phân tích và dựng lại `traceparent`.

| Dữ liệu | Đầu vào Python/Spring | Đầu ra HTTP nội bộ |
| --- | --- | --- |
| `traceparent` | Bộ truyền chuẩn kiểm tra và trích xuất | Instrumentation chèn từ span hiện tại hoặc client span |
| `tracestate` | Xử lý cùng trace context hợp lệ | Truyền theo bộ truyền và chính sách biên tin cậy |
| `X-Request-ID` | Kiểm tra số lượng, độ dài và ký tự | Chỉ chèn giá trị đã chuẩn hóa |
| Token, cookie, dữ liệu nghiệp vụ | Tuân theo hợp đồng xác thực riêng | Không tự sao chép toàn bộ header |

Không cần trả `traceparent` trong response để truy vết hoạt động. Trong ví dụ, response chỉ trả `X-Request-ID`. Nếu giao diện web ở origin khác cần đọc header này, phải cấu hình CORS cho phép đọc đúng header, không mở rộng CORS vô điều kiện.

## 3. Thiết kế log và chính sách tại biên tin cậy

### 3.1. Các trường tối thiểu

Mỗi bản ghi liên quan đến yêu cầu nên có:

```text
service.name, event, trace_id, span_id, request_id,
http.request.method, http.route, http.response.status_code,
peer.service, duration_ms, error.type
```

Không phải sự kiện nào cũng có mọi trường. Ví dụ, một log nền không thuộc request có thể để các ID là `-`. `http.route` nên là mẫu route như `/orders/{order_id}`, không phải đường dẫn chứa từng mã đơn. `duration_ms` phải ghi rõ đơn vị; không trộn giây và mili giây giữa hai dịch vụ.

Ngoài các trường trên, hệ thống log tập trung cần thời gian có múi giờ hoặc UTC, tên môi trường và phiên bản triển khai. Đồng bộ thời gian giữa các máy giúp đọc timeline. Khi đo thời lượng trong một tiến trình, dùng đồng hồ đơn điệu, không lấy chênh lệch giữa hai đồng hồ treo tường ở hai máy khác nhau.

Không dùng trace ID hoặc request ID làm nhãn metric. Chúng có số lượng giá trị rất lớn, phù hợp với log và trace nhưng không phù hợp với tập nhãn metric thông thường. Dùng nhãn hữu hạn như tên dịch vụ, route mẫu, mã trạng thái và loại lỗi.

### 3.2. Giới hạn dữ liệu từ người gọi

Ví dụ chấp nhận request ID có 1–64 ký tự trong tập chữ ASCII, chữ số, dấu chấm, gạch dưới và gạch ngang; ký tự đầu là chữ hoặc số. Header thiếu, lặp hoặc không hợp lệ sẽ được thay bằng một UUID dạng hex mới. Không ghi nguyên giá trị bị loại vào log. Cùng một quy tắc phải được áp dụng ở cả Python và Spring.

Ở ranh giới Internet hoặc giữa các tenant, quyết định có tiếp nối trace do bên ngoài gửi hay không thuộc chính sách kiến trúc:

- Trong mạng nội bộ đã xác định nguồn gọi, thường có thể tiếp nối context hợp lệ.
- Ở cổng vào công khai, có thể tạo trace gốc mới để tránh bị ghép vào trace do bên ngoài tùy ý chọn và tránh tin cậy quyết định lấy mẫu của họ.
- Nếu cần giữ quan hệ với một context không được tiếp nối, cân nhắc span link bằng API tracing thay vì sửa các ID bằng tay.

Chính sách này phải được triển khai thống nhất ở gateway hoặc lớp observability. Các ví dụ dưới đây giả định lưu lượng nội bộ cục bộ, cho phép tiếp nối context hợp lệ. Không thêm mã cho phép một header tùy ý quyết định bỏ qua xác thực hoặc mở quyền xem log.

## 4. Phía Python: OpenTelemetry, context riêng theo request và HTTP client

### 4.1. Phạm vi ví dụ

Ví dụ dùng FastAPI, HTTPX bất đồng bộ và các thành phần OpenTelemetry cho SDK, instrumentation FastAPI, instrumentation HTTPX và OTLP/HTTP exporter. Khóa các phiên bản tương thích trong tệp phụ thuộc của dự án; không trộn các phiên bản instrumentation beta tùy ý với nhau.

Các đoạn dưới là nội dung của một ứng dụng minh họa, không phải yêu cầu cài đặt hay chạy trong môi trường sản xuất. Dịch vụ Spring cục bộ nghe ở `127.0.0.1:8080`. Collector cục bộ, nếu được cấu hình để xem span, nhận OTLP/HTTP ở `127.0.0.1:4318/v1/traces`.

Chỉ chọn **một** cách instrumentation: tự cấu hình như ví dụ, hoặc dùng cơ chế tự động của nền tảng triển khai. Không đồng thời bọc lại cùng FastAPI/HTTPX bằng nhiều lớp instrumentation.

### 4.2. Khởi tạo tracing và log

```python
import logging
import re
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.propagate import set_global_textmap
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

# Chỉ cấu hình một lần cho mỗi tiến trình ứng dụng.
set_global_textmap(TraceContextTextMapPropagator())
provider = TracerProvider(
    resource=Resource.create({"service.name": "python-gateway"}),
    # Chỉ dùng tỷ lệ 1.0 để quan sát fixture trong môi trường học tập.
    sampler=ParentBased(TraceIdRatioBased(1.0)),
)
provider.add_span_processor(
    BatchSpanProcessor(
        OTLPSpanExporter(endpoint="http://127.0.0.1:4318/v1/traces")
    )
)
trace.set_tracer_provider(provider)
HTTPXClientInstrumentor().instrument()

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
request_id_pattern = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", re.ASCII)

class CorrelationFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        context = trace.get_current_span().get_span_context()
        record.trace_id = f"{context.trace_id:032x}" if context.is_valid else "-"
        record.span_id = f"{context.span_id:016x}" if context.is_valid else "-"
        record.request_id = request_id_var.get()
        return True

handler = logging.StreamHandler()
handler.addFilter(CorrelationFilter())
handler.setFormatter(logging.Formatter(
    "service.name=python-gateway level=%(levelname)s "
    "trace_id=%(trace_id)s span_id=%(span_id)s "
    "request_id=%(request_id)s %(message)s"
))
log = logging.getLogger("integration")
log.setLevel(logging.INFO)
log.addHandler(handler)
log.propagate = False
```

Filter được gắn vào handler để bổ sung các trường trước khi formatter sử dụng chúng. Nó đọc span hiện đang hoạt động, không tạo span mới cho từng dòng log. Các trường tracing không xuất hiện đúng chỉ vì cài thư viện: ứng dụng phải tạo server/client span và phải giữ context hiện tại đúng phạm vi.

Log minh họa dùng định dạng `key=value` để dễ đọc. Khi đưa vào hệ thống tập trung, nên dùng JSON formatter thực sự có cơ chế escape, không ghép JSON bằng chuỗi. Cấu hình thời gian và các trường cố định ở lớp logging chung của ứng dụng.

### 4.3. Middleware và lời gọi sang Spring

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8080",
            timeout=httpx.Timeout(3.0, connect=1.0),
        ) as client:
            app.state.spring_client = client
            yield
    finally:
        # Chỉ shutdown ở cuối vòng đời tiến trình, không sau mỗi request.
        provider.shutdown()

app = FastAPI(lifespan=lifespan)

@app.middleware("http")
async def correlate_request(request: Request, call_next):
    values = request.headers.getlist("x-request-id")
    if len(values) == 1 and request_id_pattern.fullmatch(values[0]):
        request_id = values[0]
    else:
        request_id = uuid4().hex

    token = request_id_var.set(request_id)
    started = time.perf_counter()
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        route = request.scope.get("route")
        route_template = getattr(route, "path", "unmatched")
        log.info(
            "event=request_headers_ready method=%s route=%s status=%s "
            "duration_ms=%.2f",
            request.method,
            route_template,
            response.status_code,
            (time.perf_counter() - started) * 1000,
        )
        return response
    except Exception as exc:
        # Không đưa body, query string hoặc thông điệp lỗi bên ngoài vào log.
        log.error(
            "event=request_failed error.type=%s duration_ms=%.2f",
            type(exc).__name__,
            (time.perf_counter() - started) * 1000,
        )
        raise
    finally:
        request_id_var.reset(token)

@app.get("/quote")
async def quote():
    started = time.perf_counter()
    try:
        response = await app.state.spring_client.get(
            "/internal/quote",
            headers={"X-Request-ID": request_id_var.get()},
        )
        response.raise_for_status()
        log.info(
            "event=downstream_ok peer.service=pricing-spring status=%s "
            "duration_ms=%.2f",
            response.status_code,
            (time.perf_counter() - started) * 1000,
        )
        return response.json()
    except httpx.TimeoutException:
        log.warning(
            "event=downstream_failed peer.service=pricing-spring "
            "error.type=timeout duration_ms=%.2f",
            (time.perf_counter() - started) * 1000,
        )
        raise HTTPException(status_code=504, detail="Upstream timeout")
    except httpx.HTTPStatusError as exc:
        log.warning(
            "event=downstream_failed peer.service=pricing-spring "
            "error.type=http_status upstream_status=%s duration_ms=%.2f",
            exc.response.status_code,
            (time.perf_counter() - started) * 1000,
        )
        raise HTTPException(status_code=502, detail="Upstream response error")
    except httpx.RequestError:
        log.warning(
            "event=downstream_failed peer.service=pricing-spring "
            "error.type=transport duration_ms=%.2f",
            (time.perf_counter() - started) * 1000,
        )
        raise HTTPException(status_code=502, detail="Upstream unavailable")

@app.get("/health")
async def health():
    return {"ok": True}

FastAPIInstrumentor.instrument_app(app)
```

HTTPX instrumentation tự inject trace context. Mã ứng dụng chỉ chèn `X-Request-ID`; không chèn thêm `traceparent` theo cách thủ công. HTTPX client dùng lại connection pool thay vì tạo kết nối mới cho mỗi yêu cầu. Response từ Spring trong fixture phải là JSON theo hợp đồng; mã này không thay thế bước kiểm tra schema hoặc xử lý response quá lớn trong ứng dụng thật.

`ContextVar` tránh dùng một biến toàn cục chứa request ID của “yêu cầu cuối cùng”. Phải reset bằng token trong `finally`, kể cả khi xảy ra timeout hoặc exception. Giá trị nằm trong context thực thi, không tự động đi qua mọi thread, process hoặc hệ thống hàng đợi. Nó cũng không tự trở thành header đầu ra; đoạn gọi HTTP vẫn phải chủ động truyền request ID.

Hai giới hạn cần đọc đúng:

1. `request_headers_ready.duration_ms` đo thời gian tới lúc middleware nhận response để gửi header, không khẳng định đã gửi xong toàn bộ streaming body. Dùng server span hoặc metric máy chủ thích hợp để đo toàn vòng đời response.
2. Timeout của HTTPX được tách theo các giai đoạn như connect, read, write và pool; cấu hình trên không phải deadline tổng cứng 3 giây cho mọi chuỗi retry. Bài này không tự retry.

Các lỗi HTTP dự kiến được đổi thành 502/504 bởi endpoint nên đi qua nhánh response và có request ID. Lỗi không được xử lý có thể được middleware xử lý lỗi phía ngoài tạo response 500; nếu cần bảo đảm header trên mọi response 500, phải thiết kế exception handler hoặc lớp ASGI ngoài cùng tương ứng, không chỉ dựa vào middleware minh họa này.

## 5. Phía Spring: tracing tự động và request ID trong MDC

### 5.1. Nền tảng và cấu hình

Ví dụ Java dưới đây dành cho Spring Boot 3.2 trở lên theo mô hình Spring MVC/Servlet, dùng `jakarta.servlet` và `RestClient`. Không áp dụng nguyên xi cho Spring Boot 2, ứng dụng WebFlux hoặc dự án dùng Java agent đã tạo toàn bộ span HTTP.

Các thành phần cần có trong cấu hình phụ thuộc do Spring Boot quản lý phiên bản:

- `spring-boot-starter-web` cho ứng dụng MVC.
- `spring-boot-starter-actuator` cho hạ tầng observability.
- `micrometer-tracing-bridge-otel` để nối Micrometer Tracing với OpenTelemetry.
- `opentelemetry-exporter-otlp` nếu xuất span tới collector OTLP.

Ví dụ `application.properties` của dịch vụ thử nghiệm:

```properties
spring.application.name=pricing-spring
server.port=8080
management.tracing.propagation.type=w3c
management.tracing.sampling.probability=1.0
management.otlp.tracing.endpoint=http://127.0.0.1:4318/v1/traces
logging.pattern.level=%5p [traceId=%X{traceId:-} spanId=%X{spanId:-} requestId=%X{requestId:-}]
```

Cấu hình lấy mẫu toàn bộ ở đây chỉ phục vụ fixture cục bộ. Kiểm tra tên thuộc tính và phụ thuộc với dòng Spring Boot đang dùng trước khi đưa vào dự án khác; không suy rằng chỉ thêm một thuộc tính là mọi HTTP client đều được instrument. Nếu collector chưa chạy, việc xuất span có thể báo lỗi hoặc mất dữ liệu; điều đó khác với việc không có context trong log. Không chặn request nghiệp vụ chỉ để đợi collector sẵn sàng.

Micrometer đưa `traceId` và `spanId` vào MDC khi scope tracing đang hoạt động. Tên MDC phía Java là camelCase; tên trường log phía Python là snake_case trong ví dụ. Khi nhập log vào cùng kho, chuẩn hóa chúng thành cùng bộ trường truy vấn thay vì giả định hai formatter đã tạo một schema giống nhau.

### 5.2. Kiểm tra request ID và dọn MDC

Hai đoạn Java sau nằm cùng package của ứng dụng. Các lớp chỉ quản lý request ID, không tự tạo hoặc thay thế trace/span ID.

```java
import java.util.UUID;
import java.util.regex.Pattern;

final class RequestIds {
    private static final Pattern VALID =
        Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

    private RequestIds() {}

    static boolean isValid(String value) {
        return value != null && VALID.matcher(value).matches();
    }

    static String newId() {
        return UUID.randomUUID().toString().replace("-", "");
    }
}
```

```java
import java.io.IOException;
import java.util.Collections;
import java.util.List;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Request-ID";
    private static final String MDC_KEY = "requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {
        List<String> values = Collections.list(request.getHeaders(HEADER));
        String requestId = values.size() == 1
                && RequestIds.isValid(values.get(0))
            ? values.get(0)
            : RequestIds.newId();

        String previous = MDC.get(MDC_KEY);
        try {
            MDC.put(MDC_KEY, requestId);
            response.setHeader(HEADER, requestId);
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove(MDC_KEY);
            } else {
                MDC.put(MDC_KEY, previous);
            }
        }
    }
}
```

Thread xử lý Servlet thường được dùng lại. Không dọn MDC có thể làm yêu cầu B xuất hiện với request ID của yêu cầu A. Khôi phục giá trị trước đó còn tránh phá scope bên ngoài đang quản lý cùng khóa. Không gọi `MDC.clear()` tùy tiện vì nó có thể xóa cả trace ID, span ID hoặc trường do thành phần khác đặt.

Phạm vi ví dụ là xử lý Servlet đồng bộ. Log của filter chạy trước khi scope tracing mở hoặc sau khi scope đóng có thể không có trace ID. Async dispatch, xử lý lỗi qua dispatch riêng và log hoàn tất response cần được thiết kế theo vòng đời thực tế của ứng dụng; một `OncePerRequestFilter` không tự giải quyết mọi trường hợp đó.

### 5.3. Endpoint fixture và lời gọi ngược từ Spring sang Python

Endpoint đơn giản để Python gọi:

```java
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class QuoteController {
    private static final Logger log = LoggerFactory.getLogger(QuoteController.class);

    @GetMapping("/internal/quote")
    public Map<String, Object> quote() {
        log.info("event=quote_ready currency=VND");
        return Map.of("amount", 120000, "currency", "VND");
    }
}
```

Khi Spring cần gọi Python, inject `RestClient.Builder` do Spring Boot tự cấu hình. Không thay bằng `RestClient.create()` rồi mặc định rằng observability vẫn được gắn như cũ.

```java
import org.slf4j.MDC;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class PythonClientConfiguration {
    @Bean
    RestClient pythonClient(RestClient.Builder builder) {
        return builder
            .baseUrl("http://127.0.0.1:8000")
            .requestInterceptor((request, body, execution) -> {
                String requestId = MDC.get("requestId");
                if (RequestIds.isValid(requestId)) {
                    request.getHeaders().set("X-Request-ID", requestId);
                }
                return execution.execute(request, body);
            })
            .build();
    }
}
```

Trong scope của một request MVC, có thể dùng bean này gọi `GET /health` của Python. Client instrumentation tạo client span và truyền trace context; interceptor trên chỉ xử lý request ID. Nếu đây là tác vụ độc lập không có request ID trong MDC, phía nhận sẽ tạo ID mới. Cần cấu hình timeout của HTTP request factory phù hợp khi dùng client này trong ứng dụng thật; đoạn cấu hình chỉ minh họa tương quan, không phải cấu hình resilience hoàn chỉnh.

Với `WebClient`, cũng ưu tiên builder được framework cấu hình observability. Với WebFlux, không xem MDC hoặc biến ThreadLocal là nơi lưu context duy nhất: một luồng Reactor có thể đổi thread trong khi nhiều request chia sẻ thread. Dùng Reactor Context và cơ chế context propagation tương thích của Micrometer; kiểm tra log tại các điểm đổi scheduler, không chỉ tại controller.

## 6. Đọc trace để giải thích độ trễ và lỗi

### 6.1. Đối chiếu log thành công

Ba dòng sau là dữ liệu giả định. Các span ID được rút thành nhãn A/B/C để giải thích quan hệ, không phải header hợp lệ để gửi lên mạng.

```text
python-gateway event=request_received trace_id=T span_id=A request_id=demo-request-001
pricing-spring event=quote_ready trace_id=T span_id=C request_id=demo-request-001
python-gateway event=downstream_ok trace_id=T span_id=A request_id=demo-request-001 status=200 duration_ms=82.00
```

Log `downstream_ok` được ghi sau khi HTTP client span đã kết thúc nên thường trở về server span A. Không đòi nó phải mang span ID của client span B. Quan hệ B → C được xác nhận bằng dữ liệu span và parent ID trong hệ thống tracing, không chỉ bằng ba dòng log.

Trình tự tra cứu hợp lý:

1. Từ request ID trong response, tìm log của dịch vụ đầu vào và lấy trace ID đã chuẩn hóa.
2. Tìm tất cả log theo trace ID, nhóm theo dịch vụ và span ID.
3. Mở trace tương ứng, xác nhận span HTTP client và server có quan hệ cha-con đúng.
4. Xem route mẫu, mã trạng thái, thời lượng và loại lỗi; chỉ mở dữ liệu chi tiết được phép khi cần.

Không tìm thấy trace trong backend nhưng có trace ID trong log chưa chứng minh propagation hỏng. Có thể trace không được lấy mẫu, exporter lỗi, backend đang trễ dữ liệu hoặc hết thời hạn lưu.

### 6.2. Ví dụ phân tích độ trễ

Giả sử một lần chạy fixture cho kết quả:

| Thao tác | Thời lượng quan sát |
| --- | ---: |
| Python server span | 240 ms |
| Python client span gọi Spring | 180 ms |
| Spring server span | 150 ms |
| Span truy vấn nằm trong Spring | 110 ms |

Không cộng `240 + 180 + 150 + 110` để ra thời gian của người dùng: các span đang lồng nhau. Với giả định đây là một đường gọi tuần tự, cùng một lần thử và không có span thiếu, có thể nhận xét:

- Khoảng 60 ms của Python nằm ngoài lời gọi Spring.
- Khoảng 40 ms của server span Spring nằm ngoài span truy vấn.
- Chênh 30 ms giữa client và server span là dấu hiệu cần xem thêm, không phải kết luận “mạng mất đúng 30 ms”. Nó có thể bao gồm thời gian chờ kết nối, truyền dữ liệu và khác biệt ranh giới đo.

Nếu có các lời gọi song song, cần xem đường găng, không cộng mọi span con. Nếu có retry, phân biệt từng attempt bằng các client span tương ứng. Request ID có thể giữ nguyên qua retry nhưng mỗi attempt vẫn phải có span riêng. Trace không thay thế deadline, timeout hoặc chính sách retry an toàn.

### 6.3. Phân loại lỗi thay vì gom thành một chữ “lỗi tích hợp”

| Quan sát | Ý nghĩa cần kiểm tra |
| --- | --- |
| Python ghi 504, Spring vẫn hoàn tất 200 sau đó | Phía gọi đã timeout; phía được gọi có thể vẫn tiếp tục công việc |
| Python nhận HTTP 500 từ Spring rồi trả 502 | Có response HTTP lỗi, khác với việc không thiết lập được kết nối |
| Python có client span lỗi, không có Spring server span | Kiểm tra địa chỉ, kết nối, proxy, lấy mẫu và xuất span; chưa đủ bằng chứng nói Spring không nhận request |
| Cùng request ID nhưng khác trace ID giữa hai dịch vụ | Propagation không thống nhất, bị loại tại biên hoặc dịch vụ đã bắt đầu trace mới |
| Cùng trace ID nhưng quan hệ parent sai | Có thể đang chèn header thủ công, giữ context cũ hoặc tạo span trùng |

Tránh ghi cùng một stack trace đầy đủ ở mọi tầng chỉ vì các tầng cùng nhìn thấy lỗi. Ghi lỗi gốc ở nơi có khả năng giải thích nó và log phân loại tại biên tích hợp. Chỉ ghi dữ liệu đã được lọc; exception message có thể chứa URL, tham số hoặc nội dung response.

Cũng không đồng nhất HTTP status với span status theo suy đoán. Instrumentation và semantic conventions có quy tắc riêng cho server span và client span; chẳng hạn một mã 4xx không nhất thiết làm cả hai span mang cùng trạng thái lỗi. Khi cần đánh dấu lỗi nghiệp vụ, dùng sự kiện hoặc thuộc tính hữu hạn được thống nhất, không sửa tùy tiện mọi span thành error.

## 7. Điểm đứt context khi ứng dụng phát triển

### Thread, coroutine và tác vụ nền

Trong Python, `ContextVar` phù hợp với xử lý bất đồng bộ trong cùng cơ chế context, nhưng không phải cơ chế truyền liên tiến trình. Không giả định executor, thư viện thread hoặc worker hàng đợi tự sao chép toàn bộ context. Nếu chuyển việc sang thread có quản lý, dùng cơ chế copy/attach context phù hợp và luôn detach trong `finally`.

Một task được tạo có thể chụp context tại thời điểm tạo và sống lâu hơn request. Khi đó request ID cũ có thể tiếp tục tồn tại trong task dù middleware đã reset context của request. Quyết định task là công việc con của request hay một công việc độc lập phải được thể hiện trong thiết kế tracing, không chỉ dựa vào việc nó tình cờ thừa kế context.

Trong Spring, `@Async`, executor tùy chỉnh và CompletableFuture không tự bảo đảm MDC cùng trace context luôn đi theo. Dùng context propagation hoặc task decorator tương thích với cấu hình thực tế; khôi phục cả scope tracing lẫn các khóa MDC cần thiết. Chỉ copy một map MDC không đủ để tạo context tracing hợp lệ cho các HTTP client phía sau.

### Hàng đợi và tiến trình khác

Với tác vụ nền liên tiến trình, inject context vào phần metadata dành riêng của thông điệp theo hợp đồng hàng đợi; worker extract rồi mở span consumer phù hợp. Không giữ một đối tượng span trong payload hoặc dùng lại span đã kết thúc. Với xử lý batch, nhiều nguyên nhân hoặc công việc tách rời lâu dài, span link có thể thể hiện quan hệ tốt hơn việc ép tất cả thành một cây cha-con dài.

Request ID hoặc correlation ID nghiệp vụ truyền qua hàng đợi phải có chính sách riêng về thời hạn và số lượng công việc liên quan. Không ghi toàn bộ message, baggage hoặc metadata vào log để “chắc chắn tìm được”.

### Proxy, gateway và nhiều worker

Proxy cần chuyển tiếp đúng các header tracing được phép. Không cấu hình ứng dụng tin mọi header từ Internet chỉ để hết hiện tượng mất context. Nếu proxy hợp nhất các header request ID lặp thành một chuỗi có dấu phẩy, quy tắc kiểm tra của ví dụ sẽ loại chuỗi đó và tạo ID mới.

Mỗi worker ứng dụng cần khởi tạo SDK đúng vòng đời tiến trình của nó. Khi đóng gói Python bằng máy chủ nhiều worker hoặc triển khai Spring nhiều instance, giữ `service.name` nhất quán và dùng thuộc tính instance/triển khai riêng để phân biệt. Kiểm tra cơ chế preload/fork với SDK và exporter, không chia sẻ một exporter nền đã khởi tạo từ tiến trình cha theo phỏng đoán.

## 8. Tự kiểm chứng bằng fixture cục bộ

Các bước dưới dành cho hai dịch vụ mẫu do người học kiểm soát. Không gửi dữ liệu thử tới hệ thống bên thứ ba. Nếu muốn xem cây span, chuẩn bị collector và backend cục bộ có pipeline nhận OTLP/HTTP; collector chỉ nhận dữ liệu mà chưa có nơi lưu thì chưa phải một giao diện truy vấn trace.

### 8.1. Yêu cầu bình thường

```bash
curl --include \
  --header 'X-Request-ID: demo-request-001' \
  http://127.0.0.1:8000/quote
```

Kỳ vọng:

- Response có `X-Request-ID: demo-request-001` và JSON fixture từ Spring.
- Log Python và Spring có cùng request ID và trace ID.
- Hai server span có span ID khác nhau; giữa chúng có client span Python.
- Không có token, cookie, body tùy ý hoặc query string trong log tương quan.

Nếu không gửi trace context, Python tạo trace mới. Không kiểm thử bằng cách chỉ kiểm tra “trace ID có 32 ký tự”: cần kiểm tra cả giá trị chung và quan hệ parent của các span.

### 8.2. Tiếp nối trace đã biết

```bash
curl --include \
  --header 'X-Request-ID: demo-parent-001' \
  --header 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  http://127.0.0.1:8000/quote
```

Trong chính sách nội bộ của ví dụ, trace ID ở hai dịch vụ phải bằng `4bf92f3577b34da6a3ce929d0e0e4736`. Span cha từ fixture có thể không tồn tại trong backend vì chỉ có header được tạo sẵn, không có tiến trình phía trước thật sự xuất span. Đây không phải lỗi nếu Python server span vẫn mang parent ID nhận vào và các chặng nội bộ nối đúng.

Không dùng cùng trace fixture cố định cho hàng loạt thử nghiệm đồng thời rồi mong mỗi lần xuất hiện thành một trace tách biệt. Trong thử nghiệm tính cô lập, bỏ header hoặc tạo context gốc riêng cho từng yêu cầu.

### 8.3. Ma trận kiểm tra cần có

| Ca thử trên fixture | Điều cần xác nhận |
| --- | --- |
| Không có request ID | Tạo ID hợp lệ, trả về response và dùng cùng ID khi gọi Spring |
| Request ID quá 64 ký tự hoặc có dấu cách | Thay bằng ID mới, không phản chiếu nguyên giá trị bị loại vào log |
| Hai header request ID | Không tùy tiện nhận giá trị đầu hoặc giá trị cuối |
| `traceparent` sai định dạng | Bộ truyền chuẩn bỏ context không hợp lệ; request không thất bại chỉ vì header quan sát lỗi |
| Hai request đồng thời có ID khác nhau | Không lẫn request ID giữa hai luồng hoặc hai tác vụ |
| Fixture Spring chậm hơn timeout đã cấu hình | Python phân loại timeout, trả mã theo hợp đồng, không tự suy rằng công việc Spring đã bị hủy |
| Fixture Spring trả lỗi HTTP có kiểm soát | Ghép được log lỗi bằng trace ID và phân biệt lỗi HTTP với lỗi kết nối |
| Tắt pipeline nhận span cục bộ | Phân biệt mất dữ liệu xuất span với mất context; không treo request vì tracing |
| Không có sampled bit trong context hợp lệ | Với bộ lấy mẫu theo cha, trace có thể không được xuất dù log vẫn có ID |

Với ca lấy mẫu cuối, dùng một `traceparent` hợp lệ có flags `00`, không phải xóa toàn bộ header. `ParentBased(TraceIdRatioBased(1.0))` không có nghĩa ép mọi trace con được xuất: tỷ lệ 1.0 áp dụng cho quyết định gốc theo bộ lấy mẫu cấu hình, còn trace tiếp nối chịu quyết định theo cha. Đặt tỷ lệ phù hợp trong sản xuất và xác định rõ chính sách xử lý quyết định lấy mẫu từ bên ngoài.

Không cần chạy tải lớn để kiểm chứng logic tương quan. Hai yêu cầu đồng thời có ID riêng và độ trễ fixture khác nhau đã giúp phát hiện nhiều lỗi dùng biến toàn cục hoặc không dọn MDC.

## 9. Sản phẩm mẫu: nghiệm thu tương quan bằng dữ liệu fixture

### Bối cảnh, đầu vào và luồng đầu-cuối

Nhóm phát triển cần nghiệm thu đường gọi `GET /quote` ở Python → `GET /internal/quote` ở Spring → response báo giá `120000 VND`. Dùng các thành phần ở mục 4–5 để tạo server span Python A, client span Python B và server span Spring C. Một bản ghi truy vấn giả định D được thêm vào bộ dữ liệu để luyện cách đọc thời lượng lồng nhau, không khẳng định controller fixture ở mục 5 đã thực hiện truy vấn thật.

Sau bước gửi yêu cầu cục bộ ở mục 8, người kiểm thử chuẩn hóa log và span về bộ trường chung rồi chạy bộ kiểm tra bên dưới trên dữ liệu được phép. Sản phẩm của ví dụ là chương trình `verify_correlation_fixture.py` hoàn chỉnh, chỉ dùng thư viện chuẩn Python và dữ liệu cài sẵn: nó kiểm tra response → request ID → log hai dịch vụ → cây span → báo cáo thời lượng. Có thể lưu nguyên khối và chạy `python verify_correlation_fixture.py` trong môi trường học tập; bài học không yêu cầu gọi hệ thống bên ngoài.

Mọi ID và thời lượng trong chương trình là dữ liệu giả định, không phải kết quả đo đã chạy. Dữ liệu span giả định được xuất đầy đủ và không mất mẫu; chương trình kiểm tra hợp đồng tương quan, **không** tự chứng minh instrumentation thực tế đã inject đúng header. Để nghiệm thu hai dịch vụ thật trong fixture, vẫn phải đối chiếu header đầu ra và parent ID như mục 8.

### Chương trình và đầu ra hoàn chỉnh

```python
import copy
import json

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
REQUEST_ID = "demo-case-001"

fixture = {
    "response": {
        "status": 200,
        "request_id": REQUEST_ID,
        "body": {"amount": 120000, "currency": "VND"},
    },
    "spans": [
        {"name": "A", "service": "python-gateway", "trace_id": TRACE_ID,
         "span_id": "1111111111111111", "parent_id": None, "duration_ms": 240},
        {"name": "B", "service": "python-gateway", "trace_id": TRACE_ID,
         "span_id": "2222222222222222", "parent_id": "1111111111111111",
         "duration_ms": 180},
        {"name": "C", "service": "pricing-spring", "trace_id": TRACE_ID,
         "span_id": "3333333333333333", "parent_id": "2222222222222222",
         "duration_ms": 150},
        {"name": "D", "service": "pricing-spring", "trace_id": TRACE_ID,
         "span_id": "4444444444444444", "parent_id": "3333333333333333",
         "duration_ms": 110},
    ],
    "logs": [
        {"service": "python-gateway", "event": "downstream_ok",
         "trace_id": TRACE_ID, "span_id": "1111111111111111",
         "request_id": REQUEST_ID},
        {"service": "pricing-spring", "event": "quote_ready",
         "trace_id": TRACE_ID, "span_id": "3333333333333333",
         "request_id": REQUEST_ID},
    ],
}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def verify(case):
    spans = {span["name"]: span for span in case["spans"]}
    require(set(spans) == {"A", "B", "C", "D"}, "missing_named_span")
    ids = {span["span_id"] for span in case["spans"]}
    require(len(ids) == len(case["spans"]) == 4, "duplicate_span_id")
    require(all(s["trace_id"] == TRACE_ID for s in spans.values()), "split_trace")
    for child, parent in (("B", "A"), ("C", "B"), ("D", "C")):
        require(spans[child]["parent_id"] == spans[parent]["span_id"],
                "parent_mismatch")
    response = case["response"]
    require(response["request_id"] == REQUEST_ID, "wrong_response_request_id")
    require(response["status"] == 200, "unexpected_http_status")
    require(response["body"] == {"amount": 120000, "currency": "VND"},
            "unexpected_body")
    by_id = {span["span_id"]: span for span in spans.values()}
    services = set()
    for record in case["logs"]:
        require(record["request_id"] == REQUEST_ID, "mixed_request_id")
        require(record["trace_id"] == TRACE_ID, "wrong_log_trace")
        require(record["span_id"] in by_id, "unknown_log_span")
        require(by_id[record["span_id"]]["service"] == record["service"],
                "wrong_log_service")
        services.add(record["service"])
    require(services == {"python-gateway", "pricing-spring"}, "missing_service_log")
    return {
        "request_id": response["request_id"],
        "http_status": response["status"],
        "services": sorted(services),
        "trace_links": "A -> B -> C -> D",
        "python_outside_client_ms": spans["A"]["duration_ms"] - spans["B"]["duration_ms"],
        "spring_outside_db_ms": spans["C"]["duration_ms"] - spans["D"]["duration_ms"],
    }

print(json.dumps(verify(fixture), ensure_ascii=False))
wrong_parent = copy.deepcopy(fixture)
wrong_parent["spans"][2]["parent_id"] = "1111111111111111"
try:
    verify(wrong_parent)
except ValueError as exc:
    require(str(exc) == "parent_mismatch", "unexpected_boundary_failure")
    print(json.dumps({"boundary": "parent_mismatch_detected"}))
else:
    raise AssertionError("invalid_fixture_was_accepted")
```

Đầu ra kỳ vọng, không phải báo cáo đã thực thi:

```jsonl
{"request_id": "demo-case-001", "http_status": 200, "services": ["pricing-spring", "python-gateway"], "trace_links": "A -> B -> C -> D", "python_outside_client_ms": 60, "spring_outside_db_ms": 40}
{"boundary": "parent_mismatch_detected"}
```

### Phân tích thiết kế và nhánh ngoại lệ

1. **Chuẩn hóa trước khi so:** Python dùng `trace_id`, Java MDC dùng `traceId`; bộ chuyển log ánh xạ về cùng schema. Không đổi thuật toán tạo ID chỉ vì tên trường khác nhau.
2. **Đối chiếu cả cây span:** Điều kiện C có parent B bắt được lỗi copy nguyên header đầu vào, trong khi kiểm tra cùng trace ID vẫn có thể qua. Log Python trỏ A sau khi client span đóng là hợp lệ, không cần ép log đó trỏ B.
3. **Tách ranh giới thời lượng:** Hai hiệu `240 − 180` và `150 − 110` chỉ áp dụng cho dữ liệu tuần tự, lồng nhau đã khai báo. Không cộng các span và không đặt tên chênh lệch client/server là độ trễ mạng đã được chứng minh.
4. **Kiểm tra response lẫn log:** Mã tham chiếu trả cho người gọi phải tìm được bản ghi của cả hai dịch vụ. Chương trình không in body hay header tùy ý của một yêu cầu thật; body báo giá ở đây là fixture cố định.

Nhánh biên tạo bản sao với C trỏ nhầm A. Dù trace ID, request ID và HTTP 200 vẫn giữ nguyên, bộ kiểm tra phải từ chối với `parent_mismatch`; dòng thứ hai chứng minh nhánh từ chối được dự kiến. Không “sửa” bằng cách ghi đè span ID trong log; sửa đường extract/inject hoặc client instrumentation rồi thu lại fixture. Nếu dữ liệu thực thiếu span vì sampling/exporter, phân loại là thiếu bằng chứng trước, không áp nguyên kết luận lỗi parent của bộ fixture đầy đủ này.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Hai dịch vụ có cùng request ID nhưng trace ID khác nhau | Chỉ truyền `X-Request-ID`, thiếu HTTP instrumentation hoặc định dạng propagation không thống nhất; không ghép được cây trace | Dùng W3C ở cả hai phía, instrument HTTPX một lần và dùng client builder được Spring Boot cấu hình; kiểm tra header tại chặng cục bộ |
| Trace ID khớp nhưng Spring C trỏ thẳng vào Python A thay vì client B | Copy `traceparent` đầu vào ra ngoài làm mất chặng client | Sai: sao chép header nhận vào. Đúng: để client instrumentation inject từ span B đang hoạt động; kiểm tra `C.parent_id == B.span_id` |
| Một request đôi lúc mang request ID của request trước | Biến Python toàn cục hoặc MDC không được dọn khi lỗi xảy ra; thread/task tái sử dụng làm lẫn log | Dùng `ContextVar.set()` với token/reset trong `finally`; Spring khôi phục đúng khóa MDC trước đó, không xóa toàn bộ MDC |
| ID chứa dấu cách, quá dài hoặc nhiều giá trị bị phản chiếu vào log | Tin dữ liệu đầu vào mà chưa giới hạn, làm log khó tìm hoặc mang dữ liệu không mong muốn | Chỉ nhận một giá trị khớp regex 1–64 ký tự; thiếu/lặp/sai thì tạo ID mới, không log nguyên giá trị bị loại |
| Có ID trong log nhưng không thấy trace nên tự tạo trace mới ở Spring | Nhầm thiếu span được xuất với mất propagation; có thể do sampled flags hoặc collector chưa nhận | Giữ propagation, kiểm tra sampled bit, bộ lấy mẫu theo cha, exporter và pipeline trước; thử fixture cục bộ lấy mẫu đầy đủ |
| Báo người dùng chờ 680 ms khi span lồng nhau là 240/180/150/110 ms | Cộng chồng cùng khoảng thời gian, xác định nhầm nút thắt | Lấy server span đầu vào làm mốc; tính khoảng ngoài span con theo giả định tuần tự hoặc xem đường găng khi song song |
| Python trả 504 nên ghi rằng Spring đã hủy công việc | Timeout chỉ giới hạn việc chờ của client; upstream có thể tiếp tục chạy | Phân loại `error.type=timeout`, đối chiếu log Spring bằng context, không retry thao tác có tác dụng phụ nếu chưa có chính sách an toàn |

## Bài thực hành

### Bài 1. Chuẩn hóa request ID

Đầu vào là bốn request độc lập trong môi trường cục bộ: (a) không có header; (b) một giá trị `lab-001`; (c) một giá trị `lab 001`; (d) hai giá trị `lab-a` và `lab-b`. Không có trace context đầu vào. Lập bảng nêu nhận hay tạo mới, điều kiện của ID trả về và ID gửi sang Spring. Nêu cách kiểm tra mà không cần đoán UUID sẽ được sinh.

### Bài 2. Kiểm tra tính cô lập và dọn scope

Hai request cục bộ chạy đồng thời: R1 mang `run-A`, R2 mang `run-B`; cả hai không gửi `traceparent`. R1 hoàn tất báo giá 200, R2 gặp timeout được endpoint đổi thành 504. Sau đó R3 không có request ID chạy trên worker đã dùng. Viết ít nhất bốn điều kiện pass/fail cho log, response và context sau request; chỉ ra vị trí dọn context Python/Java mà các điều kiện kiểm chứng.

### Bài 3. Phân tích thời lượng và giới hạn bằng chứng

Một trace tuần tự, lấy mẫu đầy đủ có Python server 310 ms, Python client 220 ms, Spring server 170 ms và span DB bên trong Spring 120 ms. Cho biết thời lượng đầu vào, khoảng Python ngoài client, khoảng Spring ngoài DB và chênh client/server. Viết một kết luận hợp lệ và một kết luận chưa đủ chứng cứ. Nếu DB và một HTTP call chạy song song, mô tả cách đổi phương pháp đọc trace.

### Bài 4. Chẩn đoán tích hợp và kế hoạch nghiệm thu

Một ứng dụng Python dùng HTTPX gọi Spring MVC. Python trả 504 sau khi chờ upstream; Spring ghi hoàn tất 200 muộn hơn. Hai bên có cùng request ID nhưng trace ID khác nhau. Một kỹ sư đề xuất thay mọi span ID bằng request ID để log “khớp hoàn toàn”.

Hãy trình bày:

1. Vì sao kết quả 504 và 200 có thể cùng đúng?
2. Cần kiểm tra những điểm nào trước khi sửa mã nghiệp vụ?
3. Vì sao đề xuất thay span ID là sai?
4. Bạn sẽ dùng fixture nào để chứng minh bản sửa propagation hoạt động?
5. Khi triển khai, cần giới hạn dữ liệu và phạm vi tin cậy ra sao?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.**

| Request | Quyết định | Response và lời gọi Spring |
| --- | --- | --- |
| a: thiếu | Tạo ID mới | Cùng một ID mới hợp lệ ở response và downstream |
| b: `lab-001` | Nhận giá trị đã kiểm tra | Cùng `lab-001` ở response và downstream |
| c: `lab 001` | Tạo ID mới vì có dấu cách | Không dùng lại giá trị bị loại, không log nguyên giá trị đó |
| d: hai giá trị | Tạo ID mới vì hợp đồng chỉ nhận một giá trị | Không lấy tùy ý giá trị đầu/cuối; hai chặng cùng ID mới |

Kiểm tra giá trị sinh mới bằng full match regex đã nêu, việc không bằng giá trị bị loại và sự bằng nhau qua các chặng của **cùng** request, không so với UUID cố định. Việc không có trace context tạo trace gốc mới độc lập với quyết định request ID; UUID do bài chọn có dạng 32 ký tự hex và đáp ứng regex.

**Bài 2.** Điều kiện nghiệm thu gồm:

1. Response R1 là 200, có `run-A`; response R2 là 504, có `run-B`, vì đây là lỗi dự kiến được endpoint xử lý.
2. Các log thuộc R1 không có `run-B`, các log thuộc R2 không có `run-A`; HTTPX gửi đúng ID của context tương ứng.
3. Trong fixture không có context cha và không có chính sách nối khác, R1 và R2 tạo trace khác nhau; trong mỗi trace, các span có ID riêng và quan hệ cha-con đúng.
4. R3 được cấp ID mới, không thừa kế `run-A` hoặc `run-B` khi worker/thread được dùng lại.
5. Sau khi scope request kết thúc, `ContextVar` ở context gọi ngoài được khôi phục; MDC trả khóa `requestId` về giá trị trước hoặc loại khóa khi trước đó không có. Không kiểm tra một background task đã chụp context cũ như thể đó là context của request đã kết thúc.

Cơ chế cần kiểm chứng là `request_id_var.reset(token)` và khối `finally` khôi phục MDC. Dọn chỉ ở nhánh thành công sẽ không vượt qua ca R2. Các span Spring nếu còn chạy sau timeout phải giữ đúng context của công việc đó, không bị thay bởi R3.

**Bài 3.** Thời lượng server Python là 310 ms; khoảng ngoài client là `310 − 220 = 90 ms`; Spring ngoài DB là `170 − 120 = 50 ms`; chênh client/server là `220 − 170 = 50 ms`. Hợp lệ: DB chiếm phần lớn thời lượng trong Spring ở fixture này. Chưa đủ chứng cứ: mạng đã tiêu tốn chính xác 50 ms, vì client/server có ranh giới đo khác nhau và có thể có chờ kết nối. Không cộng thành 820 ms. Khi tác vụ con chạy song song, đọc timeline và đường găng, xét phần hợp thời gian của các span con thay vì cộng hoặc trừ từng span một cách máy móc.

**Bài 4.** Năm ý sau lần lượt trả lời năm yêu cầu của đề:

- Timeout là quyết định chờ của phía Python, không phải xác nhận phía Spring đã dừng xử lý. Việc retry một thao tác có tác dụng phụ cần được thiết kế riêng.
- Kiểm tra hai phía có dùng cùng định dạng W3C không; HTTPX có được instrument không; Spring có bridge tracing và observability đúng không; gateway có loại header không; có client tự tạo hoặc instrumentation trùng không; context có mất ở executor không.
- Request ID là nhãn tra cứu, còn span ID xác định từng thao tác với định dạng và quan hệ riêng. Gán cùng một span ID cho mọi nơi phá mô hình tracing và vẫn không sửa nguyên nhân mất context.
- Dùng một yêu cầu cục bộ có traceparent hợp lệ, xác nhận Python client span là cha trực tiếp của Spring server span; tiếp theo thử hai yêu cầu đồng thời để kiểm tra tính cô lập. Không chỉ so chuỗi request ID.
- Xác thực và kiểm soát truy cập độc lập với observability. Giới hạn request ID, không truyền baggage không cần thiết, lọc dữ liệu nhạy cảm, giới hạn lấy mẫu và bảo vệ quyền xem kho log/trace.

</details>

## Câu hỏi tự kiểm tra

1. Request ID hợp lệ có thể dùng để cấp quyền xem log hoặc chống xử lý trùng không? Vì sao?
2. Trong `traceparent` gửi từ HTTPX tới Spring, parent ID phải là A hay B trong mô hình Python server A → client B → Spring server C?
3. Vì sao log `downstream_ok` ở Python có thể mang span ID A trong khi Spring mang C mà vẫn đúng?
4. Flags `00` trong `traceparent` hợp lệ khác gì với không có `traceparent` khi dùng bộ lấy mẫu theo cha?
5. Vì sao chỉ copy MDC khi chuyển sang executor chưa bảo đảm client HTTP ở thread mới truyền đúng trace context?
6. Đã có trace ID ở hai bên nhưng không thấy trace trong backend: có nên kết luận HTTP header bị mất không? Cần tách những tầng bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Không. Người gọi có thể tự chọn hoặc dùng lại request ID; nó chỉ là nhãn tìm kiếm, không chứng minh danh tính hay tính duy nhất của thao tác. Phân quyền và khóa idempotency phải có hợp đồng riêng.
2. Là B khi HTTP instrumentation tạo client span B. Parent ID truyền đi là ID của span đang truyền context; Spring tạo C mới, không dùng lại ID B làm span ID của server.
3. Client span B đã đóng trước thời điểm ghi log nên current span trở lại A. Bằng chứng nối hai dịch vụ là quan hệ B → C trong dữ liệu span, không phải mọi dòng log cùng một span ID.
4. `00` giữ trace context hợp lệ nhưng bit sampled không bật. Bộ lấy mẫu theo cha của ví dụ có thể không ghi/xuất span con dù vẫn có ID trong log; thiếu header bắt đầu trace gốc mới và dùng quyết định lấy mẫu gốc.
5. MDC chủ yếu mang các trường log theo thread, không thay thế đối tượng context/scope tracing. Phải truyền và khôi phục context tương thích với executor, đồng thời dọn các khóa MDC cần dùng khi scope kết thúc.
6. Không. Tách kiểm tra propagation và quan hệ parent khỏi quyết định sampling, việc exporter gửi được hay không và khả năng lưu/truy vấn của backend. Cùng ID trong log là bằng chứng tương quan hữu ích nhưng chưa tự chứng minh cây span đã được lưu đầy đủ.

</details>

## Checklist trước khi xuất bản

- [ ] Hai phía dùng cùng hợp đồng W3C; bộ truyền chuẩn extract/inject, không tự ghép `traceparent`.
- [ ] Fixture xác nhận cùng trace ID nhưng A, B, C có span ID riêng và `C.parent_id == B.span_id`.
- [ ] Request ID thiếu, sai định dạng hoặc lặp được thay mới theo cùng quy tắc 1–64 ký tự ở Python và Spring.
- [ ] Response bình thường và lỗi HTTP dự kiến 502/504 có request ID tra được ở log; phạm vi response 500 ngoài middleware đã được ghi rõ.
- [ ] Hai request đồng thời và một request tiếp theo trên worker tái sử dụng không bị trộn request ID.
- [ ] `ContextVar` reset bằng token và MDC khôi phục đúng khóa trong `finally`, kể cả timeout/exception.
- [ ] HTTPX và Spring client chỉ có một cơ chế instrumentation; client Spring lấy từ builder đã được cấu hình observability.
- [ ] Log Java/Python được ánh xạ cùng tên trường, thời gian có múi giờ, thời lượng cùng đơn vị và route là mẫu hữu hạn.
- [ ] Các phép phân tích độ trễ ghi rõ giả định lồng nhau/tuần tự; không cộng trùng span hoặc gọi chênh client/server là thời gian mạng đã chứng minh.
- [ ] Fixture phân biệt timeout, HTTP lỗi và thiếu dữ liệu xuất span; không kết luận timeout đã hủy công việc phía Spring.
- [ ] Không log token, cookie, body tùy ý, baggage không cần thiết hoặc nguyên request ID bị loại; không dùng ID làm nhãn metric hay cơ sở phân quyền.
- [ ] Tỷ lệ lấy mẫu, chính sách tiếp nối context tại biên và quyền truy cập kho log/trace được xác định; mọi ca thực hành chỉ dùng dữ liệu/dịch vụ cục bộ được kiểm soát.

## Ghi nhớ

Kết quả cần đạt không phải “mọi dòng log có cùng ID”, mà là: một yêu cầu có thể được lần theo qua hai nền tảng, từng thao tác có định danh riêng, độ trễ được diễn giải đúng ranh giới đo và lỗi tích hợp được phân loại mà không làm lộ dữ liệu không cần thiết.

## Tài liệu tham khảo

- [W3C Trace Context](https://www.w3.org/TR/trace-context/): Tra cấu trúc `traceparent`, `tracestate`, điều kiện ID hợp lệ, sampled flag và quy tắc xử lý context không hợp lệ.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): Tra Context Propagation, Python SDK, sampler theo cha, instrumentation HTTP và mô hình xuất span; đối chiếu phiên bản gói của dự án trước khi áp dụng cấu hình.
- [Python: contextvars](https://docs.python.org/3/library/contextvars.html): Tra `ContextVar`, token/reset và giới hạn phạm vi context khi xử lý bất đồng bộ hoặc chuyển luồng.
- [Spring Boot Documentation](https://docs.spring.io/spring-boot/): Tra các mục Actuator Observability/Tracing, Micrometer Tracing, W3C propagation và builder HTTP client tự cấu hình theo đúng dòng Spring Boot của dự án.
