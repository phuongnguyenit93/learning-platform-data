# Liên kết trace với logs và runtime metrics

Một trace cho biết request đã đi qua những bước nào và mất thời gian ở đâu. Log có thể giải thích lỗi cụ thể hoặc trạng thái nghiệp vụ ở một bước. Runtime metrics bổ sung bối cảnh của tiến trình, chẳng hạn bộ nhớ, CPU, garbage collection hoặc số thread.

Ba nguồn này liên kết bằng những khóa khác nhau. **Trace ID và span ID** giúp tìm log gắn với một operation cụ thể. **Service, môi trường, phiên bản và danh tính runtime** giúp đối chiếu trạng thái ứng dụng trong khoảng thời gian liên quan.

Bài này hướng dẫn cấu hình, kiểm chứng và điều tra với cả ba nguồn. Ví dụ chính dùng Python, Datadog SDK và Agent trong lab. Mã và dữ liệu bên dưới chưa được thực thi trên một hệ thống thật.

## 1. Chọn đúng câu hỏi cho từng tín hiệu

| Tín hiệu | Câu hỏi điển hình | Đơn vị quan sát |
|---|---|---|
| Trace/span | Request chậm ở bước nào? | Operation và các quan hệ của nó |
| Log | Lỗi cụ thể là gì, có ngữ cảnh nào? | Bản ghi sự kiện |
| Runtime metric | Tiến trình có áp lực tài nguyên hoặc thay đổi hoạt động không? | Chuỗi số đo của runtime hoặc nhóm runtime |
| Host/container metric | Hạ tầng chứa tiến trình có vấn đề gì? | Host, container hoặc tài nguyên hạ tầng |

Ví dụ:

```text
Trace:
payment.call mất 850 ms

Log gắn cùng span:
dependency timeout khi gọi hệ thống thanh toán

Runtime:
RSS và CPU của tiến trình trong cửa sổ liên quan

Hạ tầng:
CPU throttling hoặc lỗi mạng của container, nếu có dữ liệu tương ứng
```

Một log cùng thời điểm nhưng thuộc request khác không tự trở thành lời giải thích của trace. Một metric CPU tăng ở toàn bộ service cũng chưa chứng minh request đang xem gây tăng CPU.

Liên kết dữ liệu là bước thu hẹp ngữ cảnh. Kết luận nguyên nhân cần thêm bằng chứng phù hợp.

## 2. Bản đồ các khóa liên kết

| Khóa | Dùng để nối | Điều cần giữ |
|---|---|---|
| Trace ID | Các span và log trong một trace | Đúng định dạng, không bị đổi kiểu làm mất dữ liệu |
| Span ID | Log với operation đang active | Lấy tại thời điểm ghi log |
| service | Danh tính dịch vụ giữa telemetry | Tên ổn định và nhất quán |
| env | Tách môi trường | Cùng giá trị và cách viết |
| version | Phân biệt bản triển khai | Phản ánh version thực tế |
| runtime_id | Phân biệt instance runtime khi được hỗ trợ | Không nhầm với Trace ID hoặc job ID |
| host/container metadata | Bối cảnh hạ tầng | Đúng tài nguyên và khoảng thời gian |

Datadog khuyến nghị đưa trace ID, span ID và các giá trị Unified Service Tagging vào log. Log cần được parse thành thuộc tính để cơ chế correlation sử dụng được. [Tài liệu Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

### Một log có hai mức quan hệ

Ví dụ:

```text
service=checkout-api, env=lab
```

giúp tìm log của dịch vụ trong môi trường.

Thêm trace ID giúp chọn log thuộc request đang điều tra. Thêm span ID giúp thu hẹp vào một operation của request đó.

Không coi ba mức này là tương đương:

```text
Cùng service
Cùng trace
Cùng span
```

Một trace có thể đi qua nhiều service; trong một service cũng có nhiều request đồng thời.

## 3. Tách ba đường thu thập

```mermaid
flowchart LR
    A["Ứng dụng và Datadog SDK"] --> T["Đường traces"]
    A --> L["Logger và log output"]
    A --> M["Đường runtime metrics"]
    T --> G["Agent và intake phù hợp"]
    L --> C["Thu thập, parse và index logs"]
    M --> R["DogStatsD hoặc đường export được chọn"]
    G --> D["Datadog APM"]
    C --> D
    R --> D
```

Sơ đồ thể hiện các đường cần kiểm chứng, không khẳng định mọi triển khai đi qua cùng một endpoint.

Bật log injection chỉ thêm thông tin tương quan vào log record theo integration. Nó không tự chứng minh log đã được thu thập, parse và giữ trong index.

Tương tự, có trace qua cổng APM không chứng minh đường runtime metrics đã hoạt động. Trong cấu hình DogStatsD của bài, đây là một đường metric riêng.

Một kế hoạch kiểm chứng phải có câu trả lời cho cả ba:

```text
Trace tới đâu?
Log được ghi và thu thập ở đâu?
Runtime metrics được gửi bằng đường nào?
```

## 4. Thiết lập danh tính chung trước

Ví dụ cấu hình của ứng dụng lab:

```text
DD_ENV=lab
DD_SERVICE=checkout-api
DD_VERSION=correlation-lab-v1
```

Ba giá trị này hỗ trợ liên kết giữa traces, metrics và logs. `version` nên phân biệt các bản triển khai khác nhau, còn service giữ danh tính dịch vụ ổn định. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Kiểm tra dữ liệu thực tế, không chỉ manifest:

| Nguồn | Điều cần thấy |
|---|---|
| Trace | env, service, version hiệu lực của SDK |
| Log | service chính thức và các giá trị môi trường/phiên bản được chuẩn hóa |
| Runtime metric | Tag tương ứng và instance có thể nhận diện |
| Agent/container | Metadata hỗ trợ đối chiếu khi cần |

Một log JSON có trường `env` chưa đủ để khẳng định mọi query `env:lab` đều hoạt động như mong muốn. Kiểm tra nó đang là tag, thuộc tính hay đã được integration chuẩn hóa.

Nếu log giữ môi trường dưới dạng thuộc tính, query có thể cần `@env:lab`. Nếu tổ chức dùng tag Unified Service Tagging, dùng cú pháp tag tương ứng. Mục tiêu là giá trị và ý nghĩa nhất quán, không phải ép mọi schema có cùng hình thức thô.

### Các sai lệch dễ bị bỏ qua

```text
Trace: service=checkout-api
Log: service=python
Metric: service=checkout

Trace: env=lab
Metric: env=Lab
```

Các giá trị gần giống vẫn có thể làm việc điều hướng hoặc lọc dữ liệu khác nhau. Xác nhận chữ hoa/thường và tên thật tại đầu nhận.

## 5. Log injection phải diễn ra trong context đúng

Log cần lấy ID từ context đang active tại thời điểm ghi. Khi đã rời scope, logger không nên tiếp tục gắn ID của request trước.

Ví dụ đúng về ý định:

```text
Bắt đầu request span
    → bắt đầu payment span
        → ghi log lỗi của lần gọi
    → kết thúc payment span
Kết thúc request span
```

Log trong payment span có thể gắn với span đó. Log khởi động ứng dụng ngoài mọi trace có thể không có ID hợp lệ; đó là trường hợp bình thường, không cần tạo một Trace ID giả.

### Với Python logging

Datadog hướng dẫn kích hoạt auto instrumentation và đưa các thuộc tính `dd.trace_id`, `dd.span_id`, `dd.env`, `dd.service`, `dd.version` của log record vào output. Việc có thuộc tính trong record chưa đủ nếu formatter không ghi chúng ra. [Tài liệu Correlating Python Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/python/)

Các bước:

1. SDK được nạp trước khi sử dụng đường logging cần instrument.
2. Logging integration tương ứng được kích hoạt.
3. Formatter giữ các trường correlation.
4. Ứng dụng ghi log trong một span đang active.
5. Đường thu thập giữ nguyên các trường.
6. Log processing parse và ánh xạ đúng.

Không lưu context của một request vào biến toàn cục để dùng cho mọi log sau đó. Với worker xử lý nhiều job, đó có thể là nguồn log liên kết nhầm.

## 6. Ví dụ Python: log JSON trong span

Giả định:

- SDK và Agent đã được cài theo compatibility phù hợp.
- Dùng `ddtrace-run` để nạp instrumentation.
- Log stdout được thu như một bản ghi JSON mỗi dòng.
- Không có một formatter khác loại các trường mới.
- Trace và runtime metrics dùng cùng service/env/version.

Cấu hình lab về mặt ý định:

```text
DD_ENV=lab
DD_SERVICE=checkout-api
DD_VERSION=correlation-lab-v1
DD_LOGS_INJECTION=true
DD_TRACE_AGENT_URL=http://datadog-agent:8126
DD_RUNTIME_METRICS_ENABLED=true
DD_AGENT_HOST=datadog-agent
DD_DOGSTATSD_PORT=8125
```

Hostname chỉ là ví dụ. Các biến cho đường trace và metric phải được đối chiếu với SDK, transport và vị trí Agent thực tế. Không mặc định localhost trong container là Agent.

Mã ứng dụng:

```python
import json
import logging
from datetime import datetime, timezone
from time import sleep

from ddtrace.trace import tracer


class CorrelationJsonFormatter(logging.Formatter):
    def format(self, record):
        fields = record.__dict__

        event = {
            "timestamp": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "message": record.getMessage(),
            "status": record.levelname.lower(),
            "service": fields.get("dd.service", ""),
            "env": fields.get("dd.env", ""),
            "version": fields.get("dd.version", ""),
            "dd.trace_id": str(fields.get("dd.trace_id", "0")),
            "dd.span_id": str(fields.get("dd.span_id", "0")),
            "lab_run": getattr(record, "lab_run", "correlation-42"),
        }

        if record.exc_info:
            event["error.stack"] = self.formatException(record.exc_info)

        return json.dumps(event, ensure_ascii=False)


handler = logging.StreamHandler()
handler.setFormatter(CorrelationJsonFormatter())

log = logging.getLogger("correlation-lab")
log.handlers.clear()
log.addHandler(handler)
log.setLevel(logging.INFO)
log.propagate = False


def process_order(sequence):
    with tracer.trace(
        "checkout.process",
        resource="process_order",
    ):
        log.info("Started lab order seq=%s", sequence)

        with tracer.trace(
            "payment.call",
            resource="lab_payment",
        ):
            sleep(0.03)
            log.info("Lab payment completed seq=%s", sequence)

        log.info("Finished lab order seq=%s", sequence)


if __name__ == "__main__":
    log.info("Lab process started outside a request span")

    try:
        for number in range(60):
            process_order(number)
            sleep(1)
    finally:
        tracer.shutdown()
```

Giả sử file là `correlation_lab.py`:

```bash
ddtrace-run python correlation_lab.py
```

Bài giữ tiến trình lab hoạt động khoảng một phút để có thời gian quan sát. Đây không phải cam kết rằng runtime metrics sẽ luôn xuất hiện sau đúng một phút; cần kiểm tra chu kỳ gửi và khả năng thu thập thực tế.

Mã dùng span tự tạo để thấy scope rõ ràng. Khi áp dụng vào ứng dụng đã auto instrument, không tạo thêm một server span cùng nghĩa chỉ để lặp lại ví dụ.

### Điều cần thấy trong output

Các log của cùng lần `process_order` nên có Trace ID liên quan. Log trong `payment.call` nên gắn Span ID của operation đó, khác Span ID của span bao ngoài.

Log khởi động nằm ngoài span không được kỳ vọng có một Trace ID hợp lệ của request.

Các ID do SDK sinh không được hardcode theo mẫu. Không điền một ID bất kỳ vào trường correlation chỉ để làm nút điều hướng xuất hiện.

## 7. Parse và ánh xạ ID ở đường logs

Các trường có trong JSON cần được hệ thống logs nhận thành thuộc tính. Với định dạng văn bản, phải parse trước khi ánh xạ.

Nếu dùng pipeline tự quản lý, Trace Remapper xác định thuộc tính nào là trace ID chính thức của log. Log integration phù hợp có thể đã xử lý phần này. [Tài liệu Trace Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/trace_remapper/)

Trích đoạn cấu hình minh họa:

```json
{
  "type": "trace-id-remapper",
  "name": "Use SDK trace ID for correlation",
  "is_enabled": true,
  "sources": ["dd.trace_id"]
}
```

Đây là một processor object để giải thích, không phải toàn bộ request tạo hoặc sửa pipeline.

Trước khi thêm remapper:

```text
Xem log đã ingest
    → xác nhận trường và kiểu
    → xem integration/pipeline hiện có
    → xác nhận trace ID chính thức
    → bổ sung mapping nếu thực sự cần
```

Không thêm nhiều remapper cạnh tranh khi chưa biết quy tắc nào đang được áp dụng.

### ID phải giữ nguyên biểu diễn SDK cung cấp

Trace ID và Span ID không phải giá trị để tính toán. Giữ chúng như chuỗi theo đầu ra và hướng dẫn của SDK.

Các lỗi thường gặp:

- Parse ID dài thành số floating point rồi mất độ chính xác.
- Cắt ID để vừa một field cũ.
- Đổi decimal sang hex hoặc ngược lại không theo quy tắc của đường thu thập.
- Bỏ số 0 ở đầu khi định dạng cần giữ chúng.
- Chọn nhầm request ID nghiệp vụ làm trace ID.
- Có ID trong message nhưng chưa parse thành thuộc tính.

Python log correlation hướng dẫn các ID được parse như chuỗi và remap đúng khi không dùng integration log chuẩn. [Tài liệu Correlating Python Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/python/)

Khi có ID 64-bit hoặc 128-bit tùy cấu hình, dùng khả năng hỗ trợ của SDK và pipeline tương ứng; không tự rút gọn để giống một ảnh chụp trong bài hướng dẫn cũ.

## 8. Runtime metrics dùng đường thu thập riêng

Runtime metrics mô tả trạng thái runtime như bộ nhớ, garbage collection và hoạt động thực thi. Hỗ trợ, cách bật và bộ metric phụ thuộc ngôn ngữ và phiên bản. Một flag chung không tạo ra khả năng chưa được runtime hỗ trợ. [Tài liệu Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/)

Bài dùng đường DogStatsD:

```text
SDK runtime metrics
    → DogStatsD endpoint của Agent
    → Datadog Metrics
```

Trong Python, `DD_RUNTIME_METRICS_ENABLED` bật thu thập runtime metrics; cấu hình host, port hoặc URL DogStatsD cần đúng với đường gửi đã chọn. `DD_TRACE_AGENT_URL` không thay mọi thiết lập metric. [Tài liệu Configuring the Python SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/python/)

Một ma trận kiểm tra:

| Traces | Logs | Runtime metrics | Hướng đọc |
|---|---|---|---|
| Có | Có | Có | Có thể bắt đầu đối chiếu |
| Có | Không | Có | Kiểm tra logging, collection và processing |
| Có | Có | Không | Kiểm tra hỗ trợ, enablement và đường metric |
| Không | Có ID | Có | Kiểm tra trace ingestion/retention và SDK |
| Không | Không | Không | Kiểm tra tiến trình, SDK, Agent và cấu hình chung |

### Không dùng việc trace hoạt động để bỏ qua metric transport

Trong container, có thể mở đường TCP cho APM nhưng chưa có đường UDP hoặc socket cho DogStatsD.

Cần kiểm tra:

- Agent có nhận DogStatsD theo transport đã chọn không?
- Host/port hoặc socket ứng dụng sử dụng có đúng không?
- Nếu khác container, có đường mạng và listener phù hợp không?
- Nếu dùng socket, mount và quyền truy cập đã đúng chưa?
- Tiến trình sống đủ lâu để có dữ liệu theo cơ chế thu thập không?
- Có metric ở Metrics Explorer nhưng bị query lọc sai không?

Không kiểm tra cổng UDP bằng kết luận từ một phép thử TCP. Chọn công cụ và bằng chứng tương ứng transport.

## 9. Nối metric tới đúng runtime

Cùng service có thể có nhiều process và replica. Nếu chỉ xem trung bình toàn service, một instance có vấn đề có thể bị che bởi các instance khác.

Khi SDK hỗ trợ enhanced runtime metrics, `runtime_id` giúp phân biệt một runtime instance; cấu hình và mặc định khác theo ngôn ngữ. Nó không phải khóa gắn một metric riêng cho từng request. [Tài liệu Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/)

Ví dụ câu hỏi:

```text
Request chậm ở replica nào?
Trong khoảng đó, runtime tương ứng có áp lực bộ nhớ hay CPU không?
Version nào đang chạy?
Các replica khác có cùng hiện tượng không?
```

Nếu cần runtime ID trong Python theo khả năng của phiên bản đang dùng, kiểm tra hướng dẫn và dữ liệu nhận được trước khi thêm bộ lọc theo tag này.

Không copy runtime ID của một process đã restart rồi mong nó vẫn đại diện cho process mới.

### Runtime ID khác PID và Trace ID

| Giá trị | Vai trò |
|---|---|
| Trace ID | Một distributed trace |
| Span ID | Một operation |
| PID | ID tiến trình của hệ điều hành trong phạm vi của nó |
| runtime_id | Danh tính runtime dùng cho telemetry khi được hỗ trợ |
| container ID | Danh tính container |
| service | Tập ứng dụng cùng vai trò |

Một metric có runtime ID hỗ trợ chọn đúng tiến trình. Nó vẫn có thể bao gồm hoạt động của nhiều request đang chạy đồng thời trong tiến trình ấy.

## 10. Tìm log từ trace và trace từ log

Một quy trình điều tra:

1. Chọn service, môi trường và time range có sự cố.
2. Mở một trace đại diện.
3. Xác định span cần kiểm tra, chẳng hạn payment.call.
4. Dùng phần log tương quan để đọc các bản ghi liên quan.
5. Kiểm tra timestamp, service và operation của từng log.
6. Nếu cần, mở log để đọc error type, message và dữ liệu nghiệp vụ phù hợp.
7. Quay lại trace và đánh giá giả thuyết.

Ở chiều ngược lại:

1. Tìm log lỗi theo điều kiện rõ.
2. Kiểm tra nó có correlation hợp lệ không.
3. Mở trace liên quan nếu dữ liệu còn khả dụng.
4. Xem span bao ngoài và các operation phụ thuộc.

Không chỉ tìm log có cùng service trong cả ngày rồi gọi đó là “log của trace”.

### Cần giữ đúng time range

Một task bất đồng bộ có thể xử lý sau request tạo việc. Nếu có propagation qua queue, các log liên quan có thể nằm ở thời điểm khác.

Time range quá hẹp có thể làm một liên kết đúng trông như thiếu dữ liệu. Time range quá rộng lại đưa nhiều log ngoài câu hỏi vào phần đọc thủ công.

Bắt đầu quanh operation đang xem, rồi mở rộng theo evidence như queue wait hoặc retry.

### Span ID giải thích vị trí của log

Một trace có ba span:

```text
checkout.process
├── inventory.call
└── payment.call
```

Một log timeout thuộc payment.call có ý nghĩa khác log của inventory.call. Nếu chỉ gắn Trace ID mà không có Span ID, vẫn có thể tìm log trong request, nhưng phạm vi operation cụ thể cần được đánh giá thêm.

## 11. Vì sao có trace ID nhưng không mở được trace?

Logs và traces được lấy mẫu và giữ theo các chính sách độc lập. Một log có thể giữ Trace ID đúng nhưng trace không được ingest hoặc không còn được giữ. Tình huống này không tự chứng minh injection bị lỗi. [Tài liệu Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/#log-has-a-trace-id-but-the-associated-trace-is-missing)

Thứ tự kiểm tra:

```text
ID có đúng và parse đúng không?
Dữ liệu thuộc đúng tổ chức/site và môi trường không?
Time range có phù hợp không?
SDK và Agent có lỗi gửi trace không?
Sampling hoặc retention có ảnh hưởng không?
Log và trace có cùng chính sách thời gian cần điều tra không?
```

Ở chiều ngược lại, trace còn nhưng log không xuất hiện có thể do collection, exclusion, quota, retention hoặc quyền đọc.

Không “sửa” một trường ID đúng chỉ vì dữ liệu ở đầu kia không còn khả dụng.

### Phân biệt ba trạng thái báo cáo

| Trạng thái | Điều đã biết |
|---|---|
| Correlation được ghi | ID có mặt đúng lúc ghi log |
| Correlation được nhận diện | Hệ thống logs nhận đúng thuộc tính liên kết |
| Dữ liệu đầu kia khả dụng | Có trace hoặc log để mở theo quyền và thời gian |

Có thể đạt hai trạng thái đầu nhưng chưa đạt trạng thái cuối. Khi bàn giao, nêu đúng phần đã xác nhận.

## 12. Đối chiếu trace với runtime metrics theo phạm vi

Sau khi chọn trace chậm, xem runtime metrics trong cửa sổ bao quanh operation và đúng instance nếu dữ liệu hỗ trợ.

Ví dụ phân tích giả định:

```text
10:02:00–10:03:00:
Một số request checkout chậm hơn nền

Trace đại diện:
Thời gian chủ yếu nằm ở bước render

Logs liên quan:
Có thông báo render bắt đầu và kết thúc, không có lỗi dependency

Runtime:
Bộ nhớ và hoạt động GC tăng trên instance tương ứng
```

Quan sát này hỗ trợ hướng điều tra allocation hoặc công việc trong process. Chưa đủ để kết luận GC là nguyên nhân của từng request.

Cần thêm bằng chứng như:

- Nhiều trace đại diện có cùng mẫu.
- Diễn biến ở các instance khác.
- Version hoặc thay đổi workload liên quan.
- Profiling hoặc số đo chi tiết khi cần.
- Loại trừ dependency và queue wait nếu chúng là giả thuyết phù hợp.

### Metric có độ phân giải và phép tổng hợp riêng

Một request kéo dài 80 ms có thể nằm trong một bucket metric dài hơn. Metric của bucket không phải mẫu đo riêng của đúng 80 ms đó.

Nếu chia nhỏ time range và áp một phép nội suy, dữ liệu không tự trở thành số đo ở độ phân giải chưa từng thu thập.

Kiểm tra:

```text
Metric đo gì?
Gauge, count hay dạng khác?
Đơn vị là gì?
Rollup nào đang áp dụng?
Đang average, max hay sum qua instance?
Có cùng runtime và version với trace không?
```

Tên chứa “gc” không đủ để biết giá trị là số lần, thời gian, tốc độ hay tỷ phần. Đọc metadata trước khi đặt câu kết luận hoặc ngưỡng.

## 13. Thiết kế một dashboard phục vụ điều tra

Không cần đưa mọi metric runtime lên một trang. Chọn một số góc nhìn gắn với câu hỏi:

| Vùng | Nội dung |
|---|---|
| Request | Lưu lượng, lỗi, độ trễ theo service/version |
| Trace | Liên kết hoặc góc nhìn dẫn tới trace đại diện |
| Log | Log liên quan trong cùng phạm vi |
| Runtime | Bộ nhớ, CPU, GC hoặc thread phù hợp runtime |
| Hạ tầng | Tài nguyên host/container cần để đánh giá giả thuyết |
| Thay đổi | Mốc triển khai hoặc cấu hình có liên quan |

Giữ bộ lọc môi trường, service và version dễ nhìn. Khi điều tra một instance, cần biết widget nào thực sự hỗ trợ và áp dụng bộ lọc instance.

### Tránh tổng hợp làm mờ instance lỗi

Giả sử hai process cùng service có RSS:

```text
Process A: 900 MiB
Process B: 100 MiB
```

Average là 500 MiB. Con số này không mô tả process A. Nếu trace chậm thuộc A, xem average có thể làm hướng điều tra thiếu căn cứ.

Tương tự, tổng CPU của nhiều instance không thể đem so trực tiếp với một giá trị CPU per-process nếu chưa thống nhất đơn vị và cách tổng hợp.

### Tránh Trace ID làm tag metric

Runtime metrics không nên được chia theo Trace ID để cố tạo quan hệ một-một với request. Điều đó làm số tổ hợp tăng mạnh và sai mô hình quan sát tài nguyên tiến trình.

Giữ ID request và trace trong trace/log phục vụ điều tra. Dùng các chiều metric có ý nghĩa vận hành và được quản lý.

## 14. Kiểm chứng trong lab theo từng lớp

### Lớp ứng dụng

Quan sát stdout hoặc file log thử:

- Log có JSON hợp lệ mỗi dòng không?
- Message nghiệp vụ còn đọc được không?
- Trong span có ID tương quan không?
- Các log khác scope có ID thay đổi phù hợp không?
- Log ngoài span không bị gán ID của request trước không?

### Lớp logs

Sau ingest:

- Timestamp có đúng cửa sổ không?
- service/env/version có giữ đúng không?
- ID có bị parse thành số mất chính xác không?
- Có mapping trace ID chính thức không?
- Có quota, exclusion hoặc quyền hạn đang tác động không?

### Lớp traces

Trong APM:

- Có trace của phiên lab không?
- Span payment.call nằm đúng dưới checkout.process không?
- Log của payment có mở từ operation tương ứng không?
- Đổi vòng xử lý có tạo span và Trace ID mới đúng thiết kế không?

### Lớp runtime metrics

Trong metric hoặc service view:

- Có metric của runtime đang chạy không?
- Có đúng tag service/env/version không?
- Có chọn được instance phù hợp khi được hỗ trợ không?
- Metric có dữ liệu trong giai đoạn lab không?
- Transport metric có lỗi hoặc cấu hình khác trace transport không?

Khi mọi lớp có bằng chứng, thử thêm một error path có kiểm soát. Kiểm tra log lỗi nằm trong span nào và context có được dọn sau đó không.

### Ma trận kết quả nên lưu

```text
SDK và runtime version
Agent và mô hình triển khai
Cách bật injection
Formatter hoặc logger integration
Một Trace ID và Span ID của phiên thử
Tên/đường parse và remapping
Cách bật runtime metrics
Transport và tag của metric
Time range tuyệt đối
Kết quả đạt, thiếu hoặc chưa kết luận
```

Không lưu một đống ảnh không có query, thời gian hoặc nguồn dữ liệu; người khác sẽ khó kiểm chứng lại.

## 15. Các lỗi thường gặp và hướng sửa

| Hiện tượng | Kiểm tra trước |
|---|---|
| Log chỉ có message, không có ID | SDK logging integration và formatter |
| Local log có ID, ingest không thấy | Agent collection, parse, field rename/drop |
| ID trong message nhưng không liên kết | Chưa parse hoặc mapping chưa đúng |
| ID thay đổi sau parse | Kiểu dữ liệu và độ chính xác |
| Log ngoài request có ID cũ | Scope rò hoặc ID được cache trong logger |
| Có ID nhưng trace missing | Sampling, retention, lỗi gửi, tổ chức/site |
| Trace có nhưng runtime trống | Hỗ trợ, flag enable, đường DogStatsD hoặc export |
| Metric có nhưng không hiện cùng trace | env/service/runtime scope và phiên bản hỗ trợ |
| Trace nhanh nhưng service memory cao | Có thể là các operation khác trong process |
| Log lỗi và CPU tăng cùng lúc | Chỉ là tương quan ban đầu, cần kiểm tra phạm vi và giả thuyết |
| Restart rồi không thấy cùng runtime | Danh tính runtime đã đổi |
| Worker async gắn log nhầm trace | Truyền và đóng context đúng execution |

Sửa lỗi ở lớp đã có bằng chứng sai. Không bật thêm mọi tính năng SDK hoặc thay tất cả pipeline chỉ vì thiếu một liên kết.

## 16. Bài tập và tự kiểm tra

### Bài tập A — formatter bỏ ID

SDK đã thêm correlation vào log record nhưng formatter chỉ xuất `message`. Vì sao log ingest chưa liên kết với trace?

Các giá trị chưa được ghi vào output để đường thu thập nhận. Cần điều chỉnh formatter hoặc logger integration phù hợp, rồi kiểm tra cả log thô và thuộc tính sau ingest.

### Bài tập B — trace hoạt động nhưng metric trống

Ứng dụng gửi được trace tới Agent ở 8126. Runtime metrics qua DogStatsD không có dữ liệu. Có thể bỏ qua cấu hình mạng vì trace đã hoạt động không?

Không. Hai đường có transport và listener riêng. Cần kiểm tra cấu hình metric đúng theo môi trường.

### Bài tập C — có log nhưng trace không còn

Log vẫn có Trace ID đúng, nhưng dữ liệu trace không được giữ theo chính sách. Có nên đổi ID hoặc thêm remapper khác không?

Chưa có cơ sở. Kiểm tra chính sách ingest/retention và trạng thái dữ liệu trước; ID đúng không tự tạo lại trace đã không còn.

### Bài tập D — runtime metric không thuộc request

Một trace chậm 100 ms nằm trong bucket metric có CPU cao. Có thể nói request đó gây CPU cao không?

Chưa. Metric có thể gồm nhiều operation trong cùng process và khoảng thời gian. Cần thêm bằng chứng về phạm vi, instance, workload và thời gian.

### Câu hỏi tự kiểm tra

1. Cùng service khác cùng trace và cùng span như thế nào?
2. Vì sao injection và collection là hai bước cần kiểm tra riêng?
3. Formatter cần giữ những trường correlation nào?
4. Vì sao ID nên được parse như chuỗi?
5. Khi nào cần Trace Remapper?
6. runtime_id khác Trace ID và PID ở vai trò nào?
7. Vì sao không dùng Trace ID làm tag runtime metric?
8. Trace có nhưng metric không có gợi ý kiểm tra đường nào?
9. Vì sao logs và traces có thể không cùng khả dụng dù ID đúng?
10. Một kết luận nguyên nhân từ ba tín hiệu cần thêm những bằng chứng gì?

Bạn đã nắm được chủ đề khi có thể đi từ trace tới log cụ thể, chọn bối cảnh runtime phù hợp và phân biệt rõ điều quan sát được với giả thuyết về nguyên nhân lỗi hoặc độ trễ.