# Truyền context qua hàng đợi và tác vụ bất đồng bộ

Một request có thể kết thúc trước khi công việc nó tạo ra được xử lý. Ví dụ, API nhận yêu cầu đặt hàng, đưa một message vào queue rồi trả HTTP 202; worker xử lý message sau đó. Nếu mỗi phía chỉ tự tạo span mà không truyền context, trace của API và trace của worker có thể không thể hiện quan hệ mong muốn.

Bài này giải thích cách giữ quan hệ nhân quả qua hai ranh giới: chuyển execution trong cùng tiến trình và chuyển message giữa các tiến trình. Ta dùng Datadog SDK để inject, extract và quản lý scope; đồng thời phân biệt trường hợp nên tiếp tục trace với trường hợp cần span links.

Các ví dụ là mã lab để đọc và thực hành có kiểm soát. Chúng không kết nối broker thật, không bảo đảm tương đương mọi integration và chưa được thực thi trong bài.

## 1. Phân biệt dữ liệu công việc với tracing context

| Loại thông tin | Ví dụ | Vai trò |
|---|---|---|
| Payload nghiệp vụ | Order ID, thao tác cần làm | Cho consumer biết công việc |
| Message metadata | Headers, attributes | Chứa thông tin vận chuyển bổ sung |
| Tracing context | Trace ID, parent span ID, sampling state | Liên kết telemetry giữa các bước |
| Ngữ cảnh execution | Span hoặc context đang active trong một task/thread | Quyết định parent khi tạo span mới |
| ID điều tra nghiệp vụ | Job ID, message ID, correlation ID | Theo dõi thực thể và các lần thử |

Trace context chứa nhiều hơn một Trace ID; việc chỉ sao chép ID không thay thế propagation qua SDK. [Tài liệu Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

Một message có thể được hình dung như:

```json
{
  "payload": {
    "job_id": "job-lab-17",
    "order_id": "order-lab-2048",
    "operation": "create_invoice"
  },
  "metadata": {
    "trace_context": {
      "propagator_generated_key": "propagator_generated_value"
    }
  }
}
```

Đây là mô hình envelope của bài, không phải schema bắt buộc của Kafka, RabbitMQ hoặc một broker cụ thể. Khóa context thật do propagator sinh và phải được chuyển sang cơ chế metadata của hệ thống đang dùng.

### Context không phải một Span object gửi qua mạng

Span là đối tượng có vòng đời và trạng thái trong tiến trình. Không serialize đối tượng tracer, span hay execution scope vào message.

Qua ranh giới mạng, truyền carrier chứa dữ liệu context theo định dạng được hỗ trợ. Consumer extract thành context phù hợp rồi tạo span của chính nó.

Tương tự, order ID có thể giúp tìm nhiều log nhưng không tự tạo quan hệ parent-child giữa các span.

## 2. Hiểu vòng đời producer, queue và consumer

Mô hình một message:

```mermaid
sequenceDiagram
    participant API as API
    participant P as Producer
    participant Q as Queue
    participant W as Worker
    API->>P: Tạo công việc
    P->>P: Tạo span gửi và inject context
    P->>Q: Payload + metadata
    Q-->>P: Kết quả publish
    P-->>API: Hoàn thành bước gửi
    Note over Q,W: Message có thể chờ
    W->>Q: Nhận message
    Q-->>W: Payload + metadata
    W->>W: Extract context, tạo span xử lý
    W->>W: Thực hiện công việc
    W->>Q: Ack hoặc quyết định retry
```

Những khoảng thời gian cần phân biệt:

| Khoảng | Đo điều gì? |
|---|---|
| Publish | Thời gian gửi hoặc xác nhận gửi theo client |
| Queue wait | Thời gian message chờ trước khi được xử lý |
| Process | Thời gian worker thực hiện công việc |
| Settle/ack | Hoàn tất trạng thái nhận theo cơ chế broker |
| End-to-end | Tổng trải nghiệm từ phát sinh tới hoàn thành theo định nghĩa |

Một span xử lý dài 100 ms không chứng minh toàn công việc chỉ mất 100 ms nếu message đã chờ một phút.

Cũng không giữ span HTTP mở chỉ để bao trùm toàn bộ thời gian chờ của mọi background job. Span cần mô tả đúng operation; quan hệ xuyên ranh giới được thể hiện bằng propagation và mô hình trace phù hợp.

## 3. Kiểm tra integration trước khi tự truyền context

Một số integration SDK đã biết cách thêm và đọc tracing metadata cho thư viện queue hoặc task framework được hỗ trợ. Tuy nhiên, có integration tạo span nhưng propagation là lựa chọn cấu hình riêng.

Ví dụ Python Celery có cấu hình `DD_CELERY_DISTRIBUTED_TRACING` áp dụng riêng ở caller và worker. Theo tài liệu hiện tại, không nên mặc nhiên coi nó đã bật chỉ vì thấy task span. [Tài liệu Celery integration](https://ddtrace.readthedocs.io/en/stable/integrations.html#celery)

Checklist cho một integration cụ thể:

```text
Ngôn ngữ và SDK version
Thư viện producer và version
Thư viện consumer và version
Cách SDK được nạp trên cả hai phía
Integration có được bật không
Propagation có được bật không
Định dạng context phía gửi và phía nhận
Cách message metadata đi qua broker và middleware
Cách retry, batch và fan-out được instrument
```

Không thêm manual propagation ngay khi chưa biết integration đã làm gì. Có thể tạo span trùng hoặc hai cơ chế cùng ghi metadata.

Một cách triển khai có thể giải thích:

- Dùng integration chuẩn cho các operation nó hỗ trợ.
- Kiểm chứng message thực tế và cấu trúc trace.
- Chỉ bổ sung đoạn thủ công ở ranh giới chưa được hỗ trợ hoặc cần mô hình riêng.
- Ghi rõ ai chịu trách nhiệm tạo producer span, consumer span và context.

Bài dùng envelope tự quản lý để minh họa cơ chế, không chồng lên một client đang auto instrument.

## 4. Hai phía phải thống nhất định dạng carrier

Datadog SDK hỗ trợ các định dạng propagation như Datadog và W3C Trace Context theo ngôn ngữ, phiên bản và cấu hình. Các thiết lập inject và extract có thể được chỉ định riêng. [Tài liệu Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

Ví dụ ý định cấu hình cho một luồng đã đối chiếu hỗ trợ:

```text
DD_TRACE_PROPAGATION_STYLE_INJECT=datadog,tracecontext
DD_TRACE_PROPAGATION_STYLE_EXTRACT=datadog,tracecontext
```

Đây là lựa chọn minh họa, không yêu cầu thay mọi dịch vụ sang danh sách này. Kiểm tra giá trị hỗ trợ của SDK đang chạy ở từng phía.

W3C Trace Context định nghĩa cấu trúc `traceparent` và `tracestate` để truyền thông tin tracing giữa hệ thống. Không tự xây header bằng cách nối một Trace ID hoặc dùng một Span ID tùy ý. [Đặc tả W3C Trace Context](https://www.w3.org/TR/trace-context/)

### Adapter metadata phải giữ đúng dữ liệu

Một propagator có thể làm việc với dictionary chuỗi, còn broker client có thể dùng:

- Danh sách cặp key/value.
- Header có value dạng bytes.
- Message attributes có khai báo kiểu.
- Envelope do ứng dụng tự định nghĩa.

Cần một adapter chuyển đổi rõ ràng:

```text
Dictionary do SDK inject
    → biểu diễn metadata của client
    → message qua broker
    → biểu diễn metadata nhận được
    → dictionary SDK extract
```

Kiểm tra key và value sau vòng đi, không chỉ kiểm tra payload nghiệp vụ.

Ví dụ lỗi:

| Thay đổi | Hậu quả có thể có |
|---|---|
| Chỉ gửi payload, bỏ headers | Mất context qua queue |
| Chuyển giá trị số/ID không đúng định dạng | Extract không hợp lệ hoặc quan hệ sai |
| Đặt mọi metadata vào một chuỗi rồi không giải mã lại | Extract không thấy các khóa cần đọc |
| Middleware chỉ allowlist một số header | Context bị loại giữa đường |
| Một message dùng lại dictionary của message trước | Quan hệ với job trước có thể bị gán nhầm |

Không để tracing metadata dùng chung một vùng mutable cho nhiều message đang được tạo đồng thời.

## 5. Thuật toán truyền một message

### Phía producer

```text
1. Xác định active context của operation đang tạo việc.
2. Tạo span cho bước publish nếu chưa có integration tạo.
3. Chuẩn bị carrier mới cho message này.
4. Dùng propagator inject context tại điểm gửi.
5. Gắn carrier vào metadata.
6. Gửi message qua client.
7. Kết thúc span theo vòng đời operation publish.
```

### Phía consumer

```text
1. Nhận một message.
2. Đọc và chuyển metadata sang carrier SDK hiểu.
3. Extract remote context.
4. Xác định mô hình quan hệ: parent hoặc link.
5. Tạo span riêng cho lần xử lý này.
6. Activate scope trong execution thực hiện công việc.
7. Thực hiện công việc và ghi nhận lỗi theo kết quả thực.
8. Kết thúc span, đóng scope và khôi phục context trước đó.
9. Thực hiện ack/retry theo logic broker của ứng dụng.
```

Thứ tự 7–9 có thể khác theo operation và instrumentation. Điều quan trọng là mô tả đúng thời gian xử lý và không dùng kết quả tracing để thay quyết định nghiệp vụ của queue.

### Scope là phần dễ bị bỏ quên

Một worker chạy nhiều job tuần tự hoặc song song. Context của job A không được tiếp tục active khi job B bắt đầu nếu B không có quan hệ đó.

Lỗi này đặc biệt khó phát hiện vì trace vẫn có span, nhưng parent sai.

Cần kiểm tra cả:

```text
Inject có đúng không?
Extract có đúng không?
Activate có đúng execution không?
Scope có được dọn khi success, error hoặc cancellation không?
```

## 6. Ví dụ Python: envelope được serialize qua ranh giới

Ví dụ dùng API của `ddtrace` để inject/extract. `HTTPPropagator` làm việc với carrier theo cấu hình propagation; `start_span` cho phép chỉ định parent và activation. [Tài liệu ddtrace API](https://ddtrace.readthedocs.io/en/stable/api.html)

Dù tên API là HTTPPropagator, bài dùng dictionary do nó tạo làm metadata của envelope riêng. Khi dùng broker thật, phải có adapter và kiểm tra hỗ trợ, không giả định mọi client tự hiểu dictionary này.

Chuẩn bị:

- Python và SDK đã được đối chiếu compatibility.
- Agent có thể nhận traces từ môi trường chạy.
- Chưa auto instrument một broker client trong ví dụ này.
- `DD_ENV=lab` và `DD_VERSION=context-lab-v1` được đặt khi chạy.

Mã minh họa:

```python
import json
from time import sleep

from ddtrace.trace import tracer
from ddtrace.propagation.http import HTTPPropagator


def make_message(job_id):
    with tracer.trace(
        "checkout.accept",
        service="checkout-api",
        resource="accept_invoice_job",
    ):
        with tracer.trace(
            "queue.publish",
            service="checkout-api",
            resource="invoice-jobs",
        ) as publish_span:
            carrier = {}

            # Chốt sampling trước khi gửi Context qua ranh giới.
            root = tracer.current_root_span()
            if root is not None:
                tracer.sample(root)

            HTTPPropagator.inject(publish_span.context, carrier)

            envelope = {
                "payload": {
                    "job_id": job_id,
                    "operation": "create_invoice",
                },
                "metadata": carrier,
            }
            return json.dumps(envelope)


def consume_message(wire_message):
    envelope = json.loads(wire_message)
    carrier = envelope.get("metadata", {})
    payload = envelope["payload"]

    previous = tracer.current_trace_context()
    tracer.context_provider.activate(None)

    try:
        remote = HTTPPropagator.extract(carrier)
        parent = remote if remote and remote.trace_id else None

        with tracer.start_span(
            "job.process",
            child_of=parent,
            service="invoice-worker",
            resource="create_invoice",
            activate=True,
        ) as process_span:
            process_span.set_tag("lab.job_id", payload["job_id"])

            with tracer.trace("invoice.render", service="invoice-worker"):
                sleep(0.02)

            return {
                "job_id": payload["job_id"],
                "trace_id": str(process_span.trace_id),
                "span_id": str(process_span.span_id),
            }
    finally:
        tracer.context_provider.activate(previous)


if __name__ == "__main__":
    message_a = make_message("job-lab-a")

    # Consumer đọc sau khi phía producer đã kết thúc operation.
    result_a = consume_message(message_a)
    print(result_a)

    # Một job độc lập không mang tracing metadata.
    message_b = json.dumps({
        "payload": {
            "job_id": "job-lab-b",
            "operation": "create_invoice",
        },
        "metadata": {},
    })
    result_b = consume_message(message_b)
    print(result_b)

    tracer.shutdown()
```

Đây là mô phỏng bằng serialize/deserialize trong một script, không có network, ack, retry hay broker persistence. Mục đích là không vô tình dựa vào active scope của producer khi consumer chạy.

API và import path cần được đối chiếu với phiên bản SDK đã chọn; dùng tài liệu của nhánh tương ứng nếu dự án đang ở major khác.

### Kết quả quan hệ mong muốn

Với message A:

```text
Trace T-A
checkout.accept
└── queue.publish
    └── job.process
        └── invoice.render
```

Với message B:

```text
Trace T-B độc lập
job.process
└── invoice.render
```

Điểm quan trọng:

- A tiếp tục context đã mang theo message.
- B không vô tình kế thừa A chỉ vì cùng một worker.
- Mỗi lần xử lý có Span ID riêng.
- Tag job ID phục vụ đối chiếu lab, không thay Trace ID.
- Scope được khôi phục trong `finally`.

Không yêu cầu ID in ra phải giống một con số cố định. Kiểm tra quan hệ và sự khác biệt giữa các job.

## 7. Sampling cần đi cùng quyết định truyền context

Nếu tự truyền context, cần tránh producer và consumer tự quyết định rời rạc chỉ vì thời điểm lấy context chưa chứa trạng thái sampling cần thiết.

Tài liệu Python giải thích lazy sampling và hướng dẫn chốt sampling khi tự truyền context qua execution boundary. API cũng phân biệt cách truyền Span hoặc Context vào propagator. [Tài liệu ddtrace Advanced Usage](https://ddtrace.readthedocs.io/en/stable/advanced_usage.html), [Tài liệu ddtrace API](https://ddtrace.readthedocs.io/en/stable/api.html)

Trong ví dụ, có bước:

```python
root = tracer.current_root_span()
if root is not None:
    tracer.sample(root)
```

Sau đó inject context bằng propagator.

Đây không phải yêu cầu tự viết sampling rule trong mọi ứng dụng. Integration tự động đã có trách nhiệm tương ứng theo SDK; chỉ làm thủ công khi bạn đang sở hữu ranh giới đó.

### Có quan hệ context chưa bảo đảm mọi span đều nhìn thấy

Một trace có thể thiếu phần quan sát vì:

- Producer hoặc consumer chưa gửi được dữ liệu.
- Sampling hoặc retention ảnh hưởng phần được hiển thị.
- Sai time range khi worker xử lý muộn.
- Nhánh auto instrumentation chưa bật.
- Một execution kết thúc mà chưa hoàn tất span.
- Dữ liệu ở service hoặc môi trường khác với bộ lọc đang xem.

Khi kiểm chứng, đối chiếu cả SDK ở hai phía, carrier và metadata span. Không chỉ nhìn trace có ít thanh hơn dự kiến rồi sửa Trace ID bằng tay.

## 8. Tác vụ bất đồng bộ trong cùng tiến trình

Một task trong event loop không cần serialize message qua broker để nhận context của task cha. Tuy nhiên, thời điểm tạo task và cơ chế context của runtime quyết định nó nhìn thấy gì.

Trong Python, context được quản lý theo execution, với `contextvars`; asyncio task thường nhận context được sao chép tại lúc tạo. [Tài liệu ddtrace Advanced Usage](https://ddtrace.readthedocs.io/en/stable/advanced_usage.html#tracing-across-asyncio-tasks)

Ví dụ:

```python
import asyncio

from ddtrace.trace import tracer


async def part(name):
    with tracer.trace("job.part", resource=name):
        await asyncio.sleep(0.02)


async def main():
    with tracer.trace("job.dispatch"):
        root = tracer.current_root_span()
        if root is not None:
            tracer.sample(root)

        first = asyncio.create_task(part("render"))
        second = asyncio.create_task(part("notify"))
        await asyncio.gather(first, second)


if __name__ == "__main__":
    asyncio.run(main())
    tracer.shutdown()
```

Quan hệ mong muốn là hai span `job.part` cùng liên hệ tới scope đang active khi tạo task. Chúng không nên trở thành con của nhau chỉ vì một task được xử lý trước trong lịch chạy.

### Task sống lâu hơn request

Nếu tạo một task rồi không chờ nó trước khi request kết thúc, cần xác định ý nghĩa mong muốn:

- Đây có phải phần tiếp tục của cùng operation?
- Hay một job độc lập chỉ có quan hệ nhân quả?
- Tiến trình có còn sống đủ lâu để task chạy và gửi span không?
- Có cơ chế hủy hoặc retry không?

Trace không phải cơ chế bảo đảm tác vụ nền sẽ được thực thi. Nếu công việc phải tồn tại qua restart, cần một cơ chế quản lý job phù hợp ngoài việc giữ context trong RAM.

### Thread hoặc process khác là một ranh giới khác

Không giả định mọi API tạo thread đều sao chép context như asyncio. Có integration hỗ trợ executor nhất định; nếu tự quản lý, truyền context theo API phù hợp và activate trong execution mới.

Không chia sẻ một Span object rồi sửa hoặc kết thúc nó từ process khác. Tài liệu Python nêu span thuộc execution tạo ra nó; context là thứ dùng để tiếp tục quan hệ ở nơi khác. [Tài liệu ddtrace Advanced Usage](https://ddtrace.readthedocs.io/en/stable/advanced_usage.html#tracing-across-processes)

## 9. Parent-child và span links trả lời các quan hệ khác nhau

Một span có một parent trong mô hình cây. Một công việc nhận dữ liệu từ nhiều message không thể coi mọi producer đều là parent trực tiếp của cùng span đó.

Span links thể hiện quan hệ nhân quả ngoài mô hình cha-con đơn giản, kể cả giữa các trace khác nhau. Datadog hỗ trợ chúng trong các trường hợp instrumentation tương ứng. [Tài liệu Span Links](https://docs.datadoghq.com/tracing/trace_collection/span_links/)

| Mô hình công việc | Hướng mô tả quan hệ |
|---|---|
| Một message được một worker xử lý | Có thể tiếp tục context hoặc dùng link theo integration và thiết kế |
| Một message được nhiều subscriber xử lý | Mỗi subscriber có operation và scope riêng |
| Một batch chứa message từ nhiều trace | Cân nhắc span links tới các context liên quan |
| Một workflow kéo dài và được tiếp tục nhiều lần | Cân nhắc trace mới có link thay vì kéo một cây vô hạn |
| Tác vụ không có context hợp lệ | Bắt đầu trace độc lập theo chính sách |

Không sửa parent ID nhiều lần để cố tạo nhiều parent cho một span.

### Batch cần giữ context theo từng message

Ví dụ:

```text
Message A → context T-A
Message B → context T-B
Message C → context T-C
```

Nếu một bước tổng hợp xử lý cả ba:

```text
aggregate.batch
  links → context của A
  links → context của B
  links → context của C
```

Các quy ước messaging của OpenTelemetry mô tả operation và quan hệ context cho batch; instrumentation cụ thể có thể áp dụng mô hình khác theo phiên bản đang hỗ trợ. Dùng tài liệu integration làm căn cứ cho cấu trúc thực tế. [Tài liệu messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/)

Không chọn context của message đầu tiên rồi gán toàn bộ batch vào đó chỉ vì dễ lập trình. Việc ấy làm sai nguồn gốc của các message còn lại.

## 10. Fan-out, fan-in và xử lý đồng thời

### Fan-out

Một message dẫn tới hai tác vụ:

```text
checkout.accept
└── queue.publish
    ├── invoice-worker: job.process
    └── notification-worker: job.process
```

Đây là mô hình parent-child minh họa khi mỗi phía tiếp tục cùng context. Nếu integration dùng links, hình có thể khác mà vẫn thể hiện quan hệ đúng.

Điều cần giữ:

- Mỗi consumer tạo span riêng.
- Không dùng lại Span ID của producer.
- Context được đóng gói độc lập cho từng message nếu có bước tạo message mới.
- Mỗi execution dọn scope của nó.

### Fan-in

Hai tác vụ độc lập tạo kết quả để một bước tổng hợp dùng chung. Cần mô tả quan hệ nhiều nguồn, không ép cây cha-con chỉ vì giao diện flame graph thuận mắt.

### Concurrent worker

Với hai message xử lý đồng thời, biến toàn cục như `current_job_context` dễ bị ghi đè:

```text
Task A nhận context A
Task B ghi context B vào biến chung
Task A tạo span con nhưng đọc nhầm context B
```

Cách đúng cần execution-local scope hoặc truyền context rõ ràng qua API hỗ trợ, không dùng một ô active chung cho mọi job.

Đây là lỗi về quan hệ dữ liệu, không phải chỉ lỗi đặt tên span. Nó có thể làm người điều tra gán sự cố của một khách hàng hoặc một request sang request khác.

## 11. Retry và redelivery cần tách các lần xử lý

Một message có thể được xử lý nhiều lần. Job ID hoặc message ID có thể giữ nguyên, nhưng mỗi attempt là một lần thực hiện khác.

Ví dụ:

```text
job-lab-17
attempt 1 → dependency timeout
attempt 2 → thành công
```

Các thuộc tính điều tra nên phân biệt:

| Thuộc tính | Ý nghĩa |
|---|---|
| Job ID | Công việc nghiệp vụ |
| Message ID | Bản ghi vận chuyển theo hệ thống queue |
| Attempt | Lần xử lý |
| Consumer service | Thành phần thực hiện |
| Span ID | Operation cụ thể trong telemetry |
| Trace/link context | Quan hệ nhân quả |

Tên trường thực tế tùy ứng dụng và integration; không coi bảng này là schema dành riêng bắt buộc.

### Redelivery không tạo một lần publish mới

Nếu broker giao lại cùng message, metadata gốc có thể được giữ. Hai consumer attempt có thể cùng liên hệ tới producer ban đầu. Điều đó khác producer hoặc worker phát một message retry mới.

### Republish có thể tạo một bước mới trong chuỗi

Nếu worker tự publish retry:

1. Xác định operation retry.
2. Tạo producer span hoặc dùng integration.
3. Inject context tại lần publish mới theo mô hình đã chọn.
4. Ghi attempt và quan hệ với job gốc.
5. Không tái sử dụng dictionary metadata mutable của lần trước mà không kiểm tra.

Không ghi đè thông tin của attempt 1 bằng ID span của attempt 2 trong cùng dữ liệu cũ rồi coi lịch sử vẫn rõ ràng.

### Trace không thay thế idempotency

Context nối đúng không làm một worker xử lý đúng một lần. Ack, retry, deduplication và idempotency vẫn là thiết kế nghiệp vụ của hệ thống hàng đợi.

Khi kiểm chứng, tạo lỗi có kiểm soát trong lab để xem cả hai attempt. Đừng chỉ thử đường thành công rồi giả định error path dọn scope đúng.

## 12. Thời gian chờ, queue lag và trace duration

Một timeline ví dụ:

```text
10:00:00.000 API bắt đầu
10:00:00.020 Publish hoàn thành
10:00:00.030 API trả 202
10:01:00.000 Worker bắt đầu
10:01:00.100 Worker hoàn thành
```

Các số đo có ý nghĩa khác nhau:

```text
API ≈ 30 ms
Publish theo operation mẫu ≈ 20 ms
Xử lý worker ≈ 100 ms
Khoảng từ hoàn thành publish tới bắt đầu xử lý ≈ 59,98 s
End-to-end theo mốc API tới hoàn thành ≈ 60,1 s
```

Đừng gọi 100 ms là độ trễ toàn workflow.

Muốn đo queue wait, cần định nghĩa mốc và metadata thời gian phù hợp. Nếu hai máy có clock lệch, phép trừ timestamp có thể sai. Context propagation tự nó không đồng bộ đồng hồ và không tự tạo metric queue lag cho mọi broker.

### Không xem một trace dài là worker xử lý chậm

Một cây trace có thể trải dài vì công việc bất đồng bộ chờ lâu trước khi bắt đầu. Đọc vị trí span và thời điểm hoạt động, đối chiếu queue metrics, thay vì chỉ nhìn tổng chiều rộng.

Ngược lại, một consumer bắt đầu trace mới có link có thể làm trace duration ngắn hơn nhưng vẫn cần kiểm tra tổng thời gian nghiệp vụ. Mô hình hiển thị không thay thế định nghĩa SLI.

## 13. Giữ carrier gọn và kiểm tra ranh giới tiếp nhận

Tracing context phục vụ tương quan, không phải nơi chứa toàn bộ payload. Baggage cũng không tự trở thành tag cần tìm trên mọi span; chỉ đưa những dữ liệu có mục đích và được kiểm soát theo thiết kế.

Một carrier nên do SDK tạo và đọc. Không dùng order ID để thay Trace ID, không đưa token xác thực vào header tracing và không lưu thông tin lớn chỉ để thuận tiện điều tra.

W3C Trace Context có yêu cầu định dạng và các cân nhắc về dữ liệu header từ bên ngoài. Dùng parser của SDK và chính sách tin cậy phù hợp thay vì chấp nhận một chuỗi bất kỳ như context hợp lệ. [Đặc tả W3C Trace Context](https://www.w3.org/TR/trace-context/)

Trong lab, kiểm tra các trường hợp:

```text
Metadata hợp lệ
Không có metadata
Metadata rỗng
Giá trị không đúng định dạng
Một khóa bị mất
Headers đi qua adapter bytes/string
Context cũ còn active ở worker
```

Mục tiêu không phải tự triển khai validator của mọi propagation format. Mục tiêu là xác nhận ứng dụng xử lý các trường hợp này theo chính sách rõ và không gán nhầm job.

## 14. Quy trình kiểm chứng từ producer tới consumer

### Chuẩn bị

Ghi:

```text
SDK version của producer và consumer
Broker/client hoặc envelope đang dùng
Service/env/version hai phía
Integration tự động hay propagation tự quản lý
Định dạng inject/extract
Queue hoặc topic lab
Marker và job ID của phiên thử
```

### Kiểm tra một message đơn

1. Tạo request hoặc operation producer có thể nhận diện.
2. Xác nhận span publish được tạo theo cách mong muốn.
3. Quan sát metadata sau inject trong môi trường lab.
4. Xác nhận broker hoặc adapter giữ metadata.
5. Quan sát carrier trước extract.
6. Xác nhận consumer span có quan hệ parent hoặc link đúng.
7. Xác nhận span con trong consumer kế thừa scope đúng.
8. Kết thúc job và kiểm tra scope đã được dọn.
9. Tạo một job độc lập không có context để thử việc cô lập.

Khi so sánh parent-child:

```text
Trace ID của consumer liên hệ cùng trace như dự kiến
Parent ID trỏ tới span producer hoặc span được mô hình xác định
Span ID của consumer là ID mới
```

Nếu dùng links, Trace ID có thể khác theo thiết kế; kiểm tra link đúng thay vì coi khác Trace ID là hỏng.

### Ma trận thử tối thiểu

| Kịch bản | Điều cần xác nhận |
|---|---|
| Một message hợp lệ | Quan hệ producer-consumer đúng |
| Message không có context | Không kế thừa job trước |
| Hai message đồng thời | Không lẫn scope |
| Consumer phát sinh lỗi | Span phản ánh kết quả, scope vẫn được dọn |
| Retry | Các attempt có thể phân biệt |
| Fan-out | Mỗi consumer có span và quan hệ riêng |
| Batch nhiều nguồn | Không gán sai mọi message vào một parent |
| Worker xử lý muộn | Chọn đúng cửa sổ thời gian và mô hình quan hệ |

Không dùng việc chỉ thấy service map có hai service làm bằng chứng đầy đủ cho mọi kịch bản.

## 15. Khoanh vùng khi trace bị đứt hoặc nối sai

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Producer có span, consumer bắt đầu trace độc lập ngoài dự kiến | Inject, metadata qua broker, extract và cấu hình integration |
| Metadata có ở producer nhưng mất ở consumer | Adapter, middleware, allowlist hoặc cách republish |
| Consumer có đúng ID nhưng span con lạc trace | Activation trong task/thread và thời điểm tạo span |
| Job B thành con job A | Scope chưa được dọn hoặc biến context dùng chung |
| Cùng operation xuất hai span giống nhau | Auto instrumentation và manual instrumentation chồng lên nhau |
| Retry không phân biệt được | Attempt, message ID và operation span |
| Batch chỉ nối một producer | Đã chọn nhầm context đầu tiên cho toàn batch |
| Message xử lý sau nhưng không tìm thấy | Time range, sampling, lỗi gửi hoặc môi trường truy vấn |
| Header hợp lệ nhưng cấu trúc vẫn khác dự đoán | Integration có thể dùng links hoặc một mô hình operation khác |
| API nhanh nhưng workflow chậm | Queue wait và thời gian xử lý cần đo riêng |

Thứ tự điều tra nên bám ranh giới:

```text
SDK đã tạo context?
    → carrier sau inject?
    → metadata sau vận chuyển?
    → context sau extract?
    → scope consumer?
    → span đã gửi và được hiển thị?
```

Sửa tại ranh giới có bằng chứng sai thay vì tự gán toàn bộ trace về một ID cố định.

## 16. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — payload có ID nhưng thiếu context

Producer và consumer cùng ghi `job_id=job-lab-17`, nhưng không gửi tracing metadata. Có đủ để tạo một distributed trace liên tục không?

Không. ID nghiệp vụ giúp tìm và đối chiếu, nhưng cần propagation hoặc quan hệ link được tạo rõ để nối telemetry theo mô hình tracing.

### Bài tập B — worker giữ scope cũ

Job A có context; job B không có. B lại xuất hiện dưới trace của A. Cần kiểm tra gì trước tiên?

Scope sau A, cơ chế khôi phục context và việc dùng biến toàn cục. Trường hợp message không có context phải được xử lý có chủ đích, không để SDK kế thừa scope còn sót.

### Bài tập C — batch ba trace

Consumer nhận ba message từ ba trace khác nhau. Vì sao không thể gán cả ba context làm parent của một span?

Một span có một parent. Có thể dùng mô hình span links hoặc các span xử lý riêng theo thiết kế và integration.

### Bài tập D — retry sau nhiều phút

Attempt đầu lỗi, attempt sau thành công. Hai lần dùng cùng job ID. Cần giữ thông tin nào?

Phân biệt attempt, message hoặc thao tác republish, span riêng và quan hệ với nguồn gốc. Đồng thời chọn cửa sổ thời gian bao phủ các lần xử lý thực tế.

### Câu hỏi tự kiểm tra

1. Context qua queue khác context giữa asyncio task ở đâu?
2. Vì sao chỉ Trace ID chưa đủ thay propagator?
3. Carrier cần được chuyển đổi như thế nào giữa SDK và client queue?
4. Vì sao có task span chưa chứng minh propagation đã bật?
5. Khi nào producer nên inject context?
6. Consumer cần activate và dọn scope ở phạm vi nào?
7. Parent-child và span links phù hợp với các quan hệ nào?
8. Retry có thể giữ message cũ hoặc publish message mới khác nhau ra sao?
9. Queue wait khác thời gian xử lý worker thế nào?
10. Những trường hợp nào cần thử để phát hiện context rò sang job khác?

Bạn đã nắm được chủ đề khi có thể lần theo context từ execution tạo việc, qua message tới consumer, và giải thích được quan hệ của các span mà không nhầm chúng với độ tin cậy hoặc thời gian hoàn tất của công việc.