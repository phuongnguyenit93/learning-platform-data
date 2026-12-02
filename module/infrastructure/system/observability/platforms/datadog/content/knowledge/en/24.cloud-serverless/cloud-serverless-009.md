# Liên kết yêu cầu serverless với dịch vụ và hàng đợi bên ngoài

Một Lambda trả về thành công chỉ chứng minh phần công việc của invocation đó đã hoàn tất theo cách ứng dụng định nghĩa. Yêu cầu có thể còn đang chờ trong SQS, gặp lỗi tại dịch vụ HTTP hoặc được xử lý lại ở một consumer khác. Muốn vận hành dựa trên dữ liệu, bạn cần lần theo được đường đi của công việc, ranh giới trách nhiệm và thời điểm công việc thực sự hoàn thành.

Bài này dùng AWS Lambda, một dịch vụ HTTP và Amazon SQS để thực hành liên kết signals trong Datadog. Mục tiêu là phân biệt ba câu hỏi: yêu cầu gọi sang đâu, từng chặng mất bao lâu và kết quả nghiệp vụ cuối cùng là gì. Ví dụ dùng Lambda xử lý event thông thường; các kiểu thực thi khác cần đối chiếu hỗ trợ runtime và instrumentation tương ứng.

## 1. Vẽ đường đi của công việc trước khi xem trace

Giả sử hệ thống nhận đơn hàng theo luồng sau:

```mermaid
flowchart LR
    U[Người gọi] --> A[Lambda order-api]
    A -->|HTTP đồng bộ| I[Dịch vụ inventory]
    A -->|SendMessage| Q[SQS orders-lab]
    Q -->|Event source mapping| F[Lambda fulfillment-worker]
    F --> N[Dịch vụ thông báo]
    F --> D[(Kho trạng thái đơn)]
```

`order-api` chỉ trả kết quả sau khi kiểm tra inventory và gửi message thành công. Việc hoàn tất đơn hàng diễn ra ở `fulfillment-worker`. Người gọi nhận trạng thái `accepted` không có nghĩa thông báo đã được gửi hoặc kho trạng thái đã cập nhật.

| Mốc nghiệp vụ | Bằng chứng tối thiểu | Điều còn chưa biết |
|---|---|---|
| `request_received` | Invocation đã nhận yêu cầu | Inventory có chấp nhận không |
| `inventory_checked` | HTTP response được xử lý | Message có gửi được không |
| `message_sent` | SQS trả kết quả cho thao tác gửi | Consumer đã xử lý hay chưa |
| `processing_started` | Consumer bắt đầu một record | Record có hoàn tất hoặc bị retry không |
| `processing_completed` | Ứng dụng xác nhận kết quả | Tác động bên ngoài có cần đối soát thêm không |

Bản đồ này giúp tránh dùng một dấu xanh của Lambda để kết luận toàn bộ giao dịch thành công. Nó cũng xác định nơi cần metric tổng hợp, log sự kiện và trace của một lần thực thi cụ thể.

## 2. Ba loại định danh cần giữ riêng

Một luồng có thể đi qua nhiều invocation, nhiều message và nhiều lần thử. Một trường `request_id` chung chung sẽ dễ gây hiểu nhầm.

| Định danh | Phạm vi sử dụng | Ví dụ |
|---|---|---|
| Trace ID và Span ID | Quan hệ giữa các thao tác được tracing | HTTP client span liên hệ server span |
| AWS Lambda request ID | Một invocation cụ thể | Producer khác invocation consumer |
| SQS message ID | Message trong đường vận chuyển SQS | Đối chiếu gửi, nhận và xử lý record |
| `workflow_id` của ứng dụng | Công việc nghiệp vụ xuyên các chặng | Một đơn lab có thể được xử lý nhiều lần |
| `env`, `service`, `version` | Hệ thống và bản triển khai | `lab`, `order-api`, `1.0` |

Cùng `workflow_id` không tự tạo quan hệ parent-child trong APM. Cùng `env` không chứng minh hai span thuộc một yêu cầu. Ngược lại, trace có thể bị tách nhưng vẫn điều tra được theo `workflow_id` được truyền có chủ đích qua payload và log.

Business ID cần quy tắc riêng: ai tạo, tính duy nhất nằm ở đâu, có giữ khi replay hay không và có chứa dữ liệu nhạy cảm không. Trace context phục vụ quan sát; nó không thay thế khóa idempotency hoặc định danh giao dịch.

## 3. Context phải được truyền qua từng ranh giới

Distributed tracing liên kết các phần của một yêu cầu bằng context gồm trace, span và thông tin sampling. Bên gửi inject context vào carrier; bên nhận extract trước khi tạo span xử lý. HTTP thường dùng headers. Luồng message dùng metadata hoặc payload mà integration hỗ trợ. Datadog hỗ trợ những định dạng như Datadog và W3C Trace Context; cần đối chiếu cấu hình theo SDK đang dùng. [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/).

```text
Span Lambda hiện tại
  -> HTTP client span
  -> headers chứa context
  -> proxy / load balancer
  -> tracer phía dịch vụ nhận extract context
  -> server span của inventory
```

Để chuỗi nối được, cả bên gửi và nhận cần được instrument đúng, carrier không mất context và hai bên hiểu định dạng tương thích. Chỉ bật Extension ở Lambda không làm một dịch vụ HTTP bất kỳ tự xuất hiện span nội bộ.

Không tự tạo trace ID rồi chép cùng giá trị vào mọi log để mô phỏng propagation. Cách đó không biểu diễn đúng parent span, sampling hoặc quan hệ nhiều thao tác. Với giao thức đã được hỗ trợ, ưu tiên propagation của tracer trước khi bổ sung code thủ công.

## 4. Phạm vi quan sát tại một dependency

Datadog Lambda Library và SDK cho Python, Node.js hỗ trợ nhiều đường HTTP và AWS managed services, gồm SQS, SNS, EventBridge và các đường bất đồng bộ khác. Khi luồng đi qua host/container, cần instrumentation ở ứng dụng đó. Khả năng cụ thể phụ thuộc runtime, thư viện, phiên bản và đường event. [Distributed Tracing with AWS Lambda](https://docs.datadoghq.com/serverless/aws_lambda/distributed_tracing/).

| Thành phần nhìn thấy | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| HTTP client span trong Lambda | Lambda đã thực hiện thao tác HTTP được instrument | Nội bộ dịch vụ bên kia đã làm những bước nào |
| Server span inventory | Dịch vụ nhận có instrumentation và dữ liệu span | Mọi lần gọi đều được giữ trong Datadog |
| SQS send span | Producer đã gọi thao tác gửi | Consumer đã hoàn tất công việc |
| Span đại diện managed service | Có dữ liệu mô tả ranh giới managed service | Có Agent chạy bên trong SQS |
| Database client span | Ứng dụng thực hiện thao tác database | Có đủ chi tiết thực thi bên trong database |

Datadog có thể suy ra span của một số AWS managed resources từ event đi vào Lambda. Đây là mô hình hóa tài nguyên upstream, không phải đo mọi hoạt động nội bộ của tài nguyên. `DD_TRACE_MANAGED_SERVICES` liên quan đến tính năng này. [Collect traces from non-Lambda resources](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#collect-traces-from-non-lambda-resources).

Một HTTP span mất 1,5 giây chưa đủ để quy lỗi cho CPU ở inventory. Khoảng đó có thể gồm kết nối, mạng, chờ response hoặc retry bên client. Đối chiếu server span, log và metric của dependency trước khi chọn hành động sửa.

## 5. Chuẩn bị lab có phạm vi kiểm chứng rõ ràng

Lab gồm hai Lambda Python, một SQS standard queue riêng và HTTP endpoint inventory giả lập. Dùng dữ liệu tổng hợp. Không nối consumer thử lỗi vào queue phục vụ hệ thống thật.

Chuẩn bị:

1. `order-api`: gửi HTTP request rồi gửi message tới queue.
2. `fulfillment-worker`: được SQS event source mapping gọi và xử lý từng record.
3. `orders-lab`: standard queue cùng Region với consumer, có DLQ và redrive policy cho thử nghiệm lỗi.
4. Inventory endpoint có thể trả thành công, chậm hoặc lỗi theo dữ liệu lab.
5. Datadog AWS integration thu thập queue metrics, bên cạnh instrumentation ứng dụng gửi traces và logs.

Ở mỗi Lambda, cài Datadog Lambda Library và Extension theo hướng dẫn Python, chọn layer đúng Region, runtime, kiến trúc và giữ lại phiên bản triển khai. Với cách redirect handler, handler Lambda là `datadog_lambda.handler.handler`; `DD_LAMBDA_HANDLER` trỏ tới handler gốc. Các cách triển khai khác có thể cấu hình qua IaC hoặc wrapper tương ứng. [Instrumenting Python Serverless Applications](https://docs.datadoghq.com/serverless/aws_lambda/instrumentation/python/).

Các biến sau là phần cấu hình minh họa, chưa phải template triển khai hoàn chỉnh:

```yaml
# Lambda order-api
DD_ENV: lab
DD_SERVICE: order-api
DD_VERSION: "1.0"
DD_TRACE_ENABLED: "true"
DD_LAMBDA_HANDLER: producer.handler
DD_SITE: "<DATADOG_SITE>"
DD_API_KEY_SECRET_ARN: "<DATADOG_API_KEY_SECRET_ARN>"
INVENTORY_URL: "<INVENTORY_LAB_HTTPS_ENDPOINT>"
QUEUE_URL: "<ORDERS_LAB_QUEUE_URL>"
```

Consumer dùng `DD_SERVICE: fulfillment-worker` và `DD_LAMBDA_HANDLER: consumer.handler`. Các tag `env`, `service`, `version` giúp lọc telemetry theo danh tính triển khai. Không đặt hai ứng dụng cùng service chỉ để bản đồ trông liền nhau. [Connect telemetry using tags](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#connect-telemetry-using-tags).

Producer cần quyền gửi tới đúng queue; consumer cần quyền xử lý queue theo yêu cầu event source mapping. Quyền đọc secret Datadog, KMS nếu có và đường mạng gửi telemetry cũng phải phù hợp. IAM của Datadog AWS integration là phạm vi riêng với execution role ứng dụng.

Trước khi nối toàn tuyến, xác minh từng Lambda tạo được trace và một log marker trong Datadog. Nếu một function độc lập chưa có telemetry, thêm nhiều dependency sẽ làm khó tìm điểm hỏng.

## 6. Producer: gọi HTTP rồi gửi message

Ví dụ dùng `requests`, `boto3` và dữ liệu lab. Đóng gói dependency phù hợp môi trường triển khai. Datadog phải được khởi tạo trước khi các client cần instrument được sử dụng. Lambda instrumentation thiết lập vòng đời tracing; không thêm tracer provider khác chỉ để chạy ví dụ.

```python
# producer.py
import json
import os
import uuid

import boto3
import requests

sqs = boto3.client("sqs")


def handler(event, context):
    event = event or {}
    mode = event.get("mode", "ok")
    allowed_modes = {"ok", "http_slow", "http_error", "consumer_error"}
    if mode not in allowed_modes:
        raise ValueError("unsupported_lab_mode")

    workflow_id = str(uuid.uuid4())
    print(json.dumps({
        "stage": "request_received",
        "workflow_id": workflow_id,
        "producer_request_id": context.aws_request_id,
        "lab_mode": mode,
    }))

    response = requests.post(
        os.environ["INVENTORY_URL"],
        json={"workflow_id": workflow_id, "sku": "LAB-001"},
        headers={"X-Lab-Mode": mode},
        timeout=(1.0, 3.0),
    )
    response.raise_for_status()

    result = sqs.send_message(
        QueueUrl=os.environ["QUEUE_URL"],
        MessageBody=json.dumps({
            "event_type": "order.created",
            "workflow_id": workflow_id,
            "lab_mode": mode,
        }),
    )

    print(json.dumps({
        "stage": "message_sent",
        "workflow_id": workflow_id,
        "sqs_message_id": result["MessageId"],
        "producer_request_id": context.aws_request_id,
    }))
    return {
        "status": "accepted",
        "workflow_id": workflow_id,
        "sqs_message_id": result["MessageId"],
    }
```

Code minh họa quan sát, chưa triển khai idempotency, xác thực hoặc bảo đảm ghi trạng thái và gửi event nhất quán cho nghiệp vụ thật. Nếu HTTP thành công nhưng gửi SQS thất bại, cần giữ riêng kết quả hai thao tác thay vì ghi một log `success` bao trùm.

Integration Python cho `requests` tạo HTTP client spans; integration `botocore` áp dụng cho lệnh qua `boto3` và hỗ trợ inject context vào các đường AWS tương ứng. Không cần tự thêm trường trace vào body ví dụ SQS này khi dùng instrumentation tiêu chuẩn. [Python SDK integrations](https://ddtrace.readthedocs.io/en/stable/integrations.html).

`SendMessage` trả kết quả của việc gửi message tới queue. Consumer chưa cần chạy xong tại thời điểm đó. Giữ riêng `message_sent` với `processing_completed` để quan sát phần công việc nằm ngoài producer. [Amazon SQS SendMessage](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_SendMessage.html).

`workflow_id` được tạo mới mỗi lần gọi producer. Với API có retry từ người gọi, cần thiết kế cách giữ định danh nghiệp vụ và khóa idempotency; tạo UUID mới cho mọi lần gọi không tự giải quyết giao dịch lặp.

## 7. Dịch vụ HTTP cần nhận và xuất telemetry của chính nó

Nếu inventory do đội của bạn sở hữu, instrument server framework và gửi traces về Datadog. Tracer phía server cần nhận context từ HTTP request. Kiểm tra cả proxy ở giữa vì proxy có thể loại bỏ hoặc thay thế headers.

Nếu inventory là API nhà cung cấp không thể instrument, bạn vẫn có client span, kết quả HTTP, timeout và log chọn lọc. Phạm vi chứng minh dừng ở ranh giới API. Dùng mã yêu cầu của nhà cung cấp để đối soát nếu hợp đồng API hỗ trợ; không khẳng định đã quan sát nội bộ nhà cung cấp.

Với Python trên host/container, một cách instrument là cài `ddtrace`, cấu hình Agent APM rồi khởi động entry point qua `ddtrace-run`. Lambda Extension phục vụ execution environment Lambda; dịch vụ container cần đường gửi APM của môi trường đó. [Tracing Python Applications](https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/python/).

Inventory lab cần cung cấp hợp đồng hành vi sau bằng HTTP framework được hỗ trợ và đã instrument:

| Header `X-Lab-Mode` | Hành vi endpoint | Kỳ vọng producer |
|---|---|---|
| `ok` | HTTP 200 | Gửi message |
| `http_slow` | Chờ khoảng 500 ms rồi HTTP 200 | HTTP span dài hơn, vẫn gửi message |
| `http_error` | HTTP 503 | `raise_for_status()` làm handler thất bại trước khi gửi |
| `consumer_error` | HTTP 200 | Gửi message thử lỗi tại consumer |

Các giá trị dành riêng cho lab. Không cho phép người dùng ngoài điều khiển chế độ lỗi ở endpoint production. Thời gian 500 ms là dữ liệu thử để nhận ra trên timeline, không phải ngưỡng cảnh báo chung.

## 8. Consumer: quan sát từng record và báo lỗi batch đúng cách

Với SQS event source mapping, Lambda poll queue rồi gọi function với một batch. Một invocation có thể chứa nhiều record. Luồng xử lý ít nhất một lần nên ứng dụng phải chịu được việc record được xử lý lặp. [Using Lambda with Amazon SQS](https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html).

Bắt đầu lab với batch size bằng 1 để kiểm tra một message, rồi mới tăng để quan sát quan hệ phức tạp hơn. Đây là lựa chọn làm rõ ví dụ, không phải cấu hình tối ưu chung.

Code sau dùng custom span cho thao tác nghiệp vụ từng record. Span bổ sung này nằm trong invocation hiện tại; nó không tự extract context riêng của mọi message và không thay instrumentation SQS của Lambda Library.

```python
# consumer.py
import json

from ddtrace import tracer


def process_record(record, context):
    with tracer.trace("order.process", resource="order.created") as span:
        payload = json.loads(record["body"])
        workflow_id = payload["workflow_id"]
        span.set_tag("workflow_id", workflow_id)
        span.set_tag("event.type", payload["event_type"])

        print(json.dumps({
            "stage": "processing_started",
            "workflow_id": workflow_id,
            "sqs_message_id": record["messageId"],
            "consumer_request_id": context.aws_request_id,
            "receive_count": record.get("attributes", {}).get(
                "ApproximateReceiveCount"
            ),
        }))

        if payload.get("lab_mode") == "consumer_error":
            raise RuntimeError("intentional_consumer_lab_error")

        # Lab không thanh toán, gửi thư hoặc ghi dữ liệu thật.
        print(json.dumps({
            "stage": "processing_completed",
            "workflow_id": workflow_id,
            "sqs_message_id": record["messageId"],
            "consumer_request_id": context.aws_request_id,
        }))


def handler(event, context):
    failures = []
    for record in event.get("Records", []):
        try:
            process_record(record, context)
        except Exception as exc:
            print(json.dumps({
                "stage": "processing_failed",
                "sqs_message_id": record["messageId"],
                "consumer_request_id": context.aws_request_id,
                "error_type": type(exc).__name__,
            }))
            failures.append({"itemIdentifier": record["messageId"]})

    return {"batchItemFailures": failures}
```

Exception thoát khỏi khối context manager được ghi nhận ở span trước khi handler bắt exception để tạo batch response. Resource ổn định `order.created` giúp nhóm thao tác. `workflow_id` là thuộc tính điều tra, không đưa vào tên span hoặc service. [Python custom instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/python/).

Phải bật `ReportBatchItemFailures` trong event source mapping để response có ý nghĩa xử lý lỗi từng record. Nếu chưa bật, không được cho rằng trả `batchItemFailures` làm Lambda retry đúng record như dự kiến. Với FIFO, cần đổi vòng lặp để dừng sau lỗi đầu và báo cả record lỗi lẫn record chưa xử lý nhằm giữ thứ tự. [Handling errors for an SQS event source](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html).

Ở standard queue lab, `consumer_error` cố ý thất bại mọi lần. Giới hạn thử nghiệm bằng redrive policy/DLQ và dừng phát message lỗi khi đủ bằng chứng. Trước khi dùng cho nghiệp vụ thật, bổ sung idempotency, phân loại lỗi có thể retry và cơ chế lưu kết quả bền vững.

## 9. Kiểm tra đường thành công theo hai hướng

Gửi event thử `{"mode":"ok"}` tới producer bằng công cụ gọi Lambda của môi trường lab. Lưu thời điểm, Region, function version/alias, `workflow_id` và SQS message ID trả về. Không dùng mã thành công của API gọi Lambda thay cho đọc kết quả thực thi handler.

### Đi từ producer tới dependency

Trong Datadog, lọc khoảng thời gian vừa chạy, service `order-api` và môi trường `lab`. Mở invocation/trace cụ thể rồi kiểm tra:

1. Có span Lambda của đúng invocation không?
2. Có HTTP client span cho inventory không?
3. Nếu inventory do bạn instrument, có server span tương ứng không?
4. Có span thao tác gửi SQS không?
5. Có đường liên hệ tới consumer trong trace hoặc giao diện liên kết được hỗ trợ không?

Tên operation có thể thay đổi theo SDK và span naming schema. Nhận diện bằng loại thao tác, dependency và tài nguyên thực tế thay vì yêu cầu một tên span cố định cho mọi phiên bản.

### Đi từ công việc tới lần xử lý

Từ Logs Explorer, thử tìm theo dữ liệu lab:

```text
env:lab @workflow_id:<WORKFLOW_ID>
```

Nếu pipeline chưa đưa JSON thành thuộc tính, kiểm tra raw log và parsing trước khi kết luận ứng dụng không phát log. Khi tìm thấy `message_sent` và `processing_started`, đối chiếu SQS message ID. Lấy consumer request ID để xác định invocation, rồi tìm log và trace của invocation đó.

Với Lambda Extension, Datadog dùng AWS Lambda request ID để liên hệ log và span Lambda. Trường `consumer_request_id` tự đặt trong ví dụ là dữ liệu ứng dụng bổ sung, không tự trở thành trường tương quan chuẩn của Datadog. [Connect logs and traces](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#connect-logs-and-traces).

Không tìm thấy trace bằng một bộ lọc chưa đủ để kết luận message mất. Kiểm tra log nguồn, parsing, scope tìm kiếm, trace đã ingest và khả năng dữ liệu được giữ để truy vấn tại thời điểm điều tra.

## 10. Phân biệt thời gian gửi, chờ và xử lý

Một thao tác gửi SQS nhanh có thể đi kèm trải nghiệm nghiệp vụ rất chậm. Xét timeline tổng hợp sau, đơn vị ms từ lúc nhận yêu cầu:

```text
0      producer nhận yêu cầu
10     bắt đầu HTTP inventory
160    inventory trả kết quả
170    bắt đầu SendMessage
200    SendMessage hoàn tất
220    producer trả accepted
5200   consumer bắt đầu xử lý record
5300   công việc hoàn tất
```

Trong dữ liệu giả định này:

- HTTP client mất khoảng 150 ms.
- Thao tác gửi SQS mất khoảng 30 ms.
- Từ lúc gửi hoàn tất tới consumer bắt đầu có khoảng 5 giây.
- Xử lý consumer mất khoảng 100 ms.
- Từ yêu cầu bắt đầu tới công việc hoàn tất khoảng 5,3 giây.

Các khoảng có mục tiêu đo khác nhau. Khoảng 5 giây là ước lượng từ mốc đã chọn, có thể gồm polling, batching, delay được cấu hình và yếu tố khác. Không gắn nhãn toàn bộ khoảng này là “SQS xử lý chậm” khi chưa kiểm tra cấu hình và capacity consumer.

Để đo end-to-end trong hệ thống thật, định nghĩa mốc bắt đầu/kết thúc, cách đồng bộ thời gian và cách đối xử với retry. Message có nhiều lần xử lý cần phân biệt độ trễ tới lần thử đầu, tới thành công cuối và thời gian tồn tại của công việc.

Nếu các chặng chạy song song, không cộng mọi span duration để tính thời gian người dùng chờ. Hai dependency cùng chạy 200 ms có thể chồng thời gian; critical path quyết định phần latency nối tiếp của yêu cầu.

## 11. Batch, fan-out và retry làm thay đổi cách đọc trace

### Một invocation có nhiều message

Producer P1 gửi M1, producer P2 gửi M2, rồi Lambda nhận batch gồm cả M1 và M2. Invocation consumer chỉ là một lần thực thi nhưng có hai nguồn công việc. Một quan hệ parent-child duy nhất không mô tả đủ mọi quan hệ nhân quả.

Khi tăng batch size, kiểm tra cách SDK hiện tại biểu diễn context và liên kết từng record. Không lấy context record đầu gán cho tất cả record còn lại. Custom span `order.process` trong ví dụ giúp nhìn riêng thời gian xử lý từng record, nhưng vẫn cần `workflow_id` và message ID để kiểm chứng nguồn.

### Một event tạo nhiều nhánh

Một sự kiện qua SNS có thể đi tới nhiều queue hoặc subscriber. Mỗi consumer hoàn tất ở thời điểm khác nhau. Xác định nhánh nào chịu trách nhiệm cho kết quả người dùng đang chờ; đừng dùng trạng thái một nhánh suy ra toàn bộ fan-out hoàn tất.

### Một message được nhận lại

Nhiều log `processing_started` cùng message ID có thể là retry hoặc delivery lặp, không nhất thiết là gửi log trùng. Đối chiếu invocation ID, receive count, thời điểm lỗi, visibility timeout và DLQ.

Một `workflow_id` xuất hiện trên nhiều message ID có thể do producer gửi lại hoặc ứng dụng chủ động phát sự kiện mới. Trace là bằng chứng thực thi; ứng dụng vẫn cần chính sách nghiệp vụ xác định tác động nào được phép lặp.

Khi consumer trả partial batch response hợp lệ, invocation có thể kết thúc bình thường trong khi một số record vẫn cần retry. Metric lỗi invocation và số record nghiệp vụ thất bại có thể khác nhau. Đặt tên metric/log theo đúng đơn vị đo thay vì gọi tất cả là `error_count`.

## 12. Khi trace tách: điều tra đúng ranh giới

Dùng bảng sau để thu hẹp giả thuyết. Mỗi dòng cần bằng chứng ở cả bên gửi và nhận.

| Hiện tượng | Ranh giới kiểm tra | Bước kiểm chứng tiếp theo |
|---|---|---|
| Lambda có trace, HTTP không có client span | Client instrumentation | Thư viện client và cách khởi tạo có được hỗ trợ không |
| Có client span, server tạo trace riêng | Propagation HTTP | Context có rời client, qua proxy và được server extract không |
| Gửi SQS thành công, consumer không có log | Vận chuyển và trigger | Queue đích, mapping, quyền, filter và concurrency |
| Consumer có log nhưng chưa thấy trace | Thu thập telemetry | Tracing, đường gửi, time window và sampling |
| Consumer có trace riêng | Propagation event | SDK/version, event envelope và metadata qua trung gian |
| Consumer span không thể hiện đủ record | Batch và mô hình liên kết | Kiểm tra từng record, batch và khả năng SDK |
| Chỉ một bản triển khai mất liên kết | Cấu hình triển khai | Version/alias thực tế, runtime, library và biến môi trường |
| Trace thiếu sau nhiều giờ | Lưu giữ và phạm vi truy vấn | Retention, khoảng thời gian và filter |

Adapter chỉ sao chép body rồi bỏ metadata có thể làm đứt liên kết. Một dịch vụ nhận message, dựng message mới rồi gửi queue khác cần instrumentation ở cả hai thao tác hoặc thiết kế propagation rõ ràng. Business payload giống nhau không bảo đảm context được giữ.

Với S3 change events hoặc DynamoDB Streams, Datadog có Auto-linking cho các công nghệ, thao tác và phiên bản được hỗ trợ. Liên kết có thể nằm ở Span Links thay vì một cây trace duy nhất. Sampling và retention cũng ảnh hưởng việc nhìn thấy span liên kết. [Span Auto-linking](https://docs.datadoghq.com/serverless/aws_lambda/distributed_tracing/#span-auto-linking).

Ghi kết quả dạng “producer span tồn tại, consumer log tồn tại, context không được giữ qua adapter X” khi đã chứng minh được. Kết luận này dẫn tới hành động cụ thể hơn nhận xét “serverless tracing bị hỏng”.

## 13. Dùng metrics để biết mức độ ảnh hưởng

Trace trả lời về một số lần thực thi. Queue metrics mô tả tình trạng tổng thể và giúp kiểm tra liệu vấn đề vượt ra ngoài một ví dụ hay không. Datadog Amazon SQS integration thu thập SQS metrics qua AWS integration; có queue metrics không tự tạo distributed tracing cho ứng dụng. [Amazon SQS integration](https://docs.datadoghq.com/integrations/amazon_sqs/).

Theo dõi những nhóm tín hiệu sau, rồi chọn metric tương ứng thực tế hiện có trong tài khoản Datadog:

| Tín hiệu AWS/SQS | Câu hỏi vận hành | Cách đọc cùng tín hiệu khác |
|---|---|---|
| `ApproximateNumberOfMessagesVisible` | Bao nhiêu message sẵn sàng được nhận? | Backlog tăng cùng throughput consumer giảm gợi ý thiếu khả năng xử lý |
| `ApproximateNumberOfMessagesNotVisible` | Bao nhiêu message đang in-flight? | Đối chiếu duration, concurrency và visibility timeout |
| `ApproximateAgeOfOldestMessage` | Công việc tồn đọng có già đi không? | Đọc cùng backlog, lỗi và redrive policy |
| Số message nhận/xóa | Consumer có hoạt động không? | Không coi là số đơn hàng duy nhất hoàn tất |
| Số message visible ở DLQ | Có công việc rơi khỏi đường xử lý chính không? | Điều tra nguyên nhân trước khi replay |

Nhiều SQS metrics là giá trị xấp xỉ. Một message có thể được nhận nhiều lần nên `NumberOfMessagesReceived` không phải số công việc duy nhất. Age metric có quy tắc riêng đối với message lỗi lặp và DLQ; đọc đúng ý nghĩa trước khi đặt SLO nghiệp vụ. [Available CloudWatch metrics for Amazon SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html).

Dashboard lab hữu ích đặt cạnh nhau: latency/error inventory, duration/throttle consumer, backlog/age queue và log `processing_failed`. Dùng cùng Region, environment và phạm vi queue/function; tránh đặt chart queue production cạnh trace function lab rồi suy ra quan hệ.

Nếu HTTP inventory ổn, consumer duration ổn nhưng backlog và age cùng tăng, ưu tiên kiểm tra lượng vào, polling và giới hạn concurrency. Nếu mỗi lần consumer lại chờ API thông báo nhiều giây, tăng concurrency có thể đẩy thêm tải sang API đó. Cần xem dependency trước khi chỉ mở rộng consumer.

## 14. Khi cần quan sát pipeline ở quy mô lớn

Hệ thống nhiều producer, queue và consumer có thể cần pathway latency và throughput ngoài từng trace. Datadog Data Streams Monitoring hướng tới quan sát pipeline và tìm producer, consumer hoặc queue gây nghẽn. Năng lực này cần cấu hình và kiểm tra hỗ trợ riêng; không suy ra đã bật chỉ vì APM có SQS spans. [Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

Với SQS, kiểm tra ma trận hỗ trợ ngôn ngữ, tracer và Lambda Library trước khi triển khai. Data Streams Monitoring dùng một message attribute để theo dõi đường đi; cần chừa dung lượng thuộc tính theo giới hạn SQS. Metadata quan sát vì vậy cũng là một phần của hợp đồng vận chuyển message. [Data Streams Monitoring for Amazon SQS](https://docs.datadoghq.com/data_streams/setup/technologies/sqs/).

Trong lab, distributed traces, logs và queue metrics đủ để kiểm chứng hai chặng cơ bản. Chỉ mở rộng sang pipeline monitoring khi có câu hỏi rõ ràng như “nhánh nào làm tăng độ trễ hoàn tất toàn luồng?” và đã xác định cách đánh giá dữ liệu trả về.

## 15. Giao thức tùy biến cần hợp đồng propagation

Một số hệ thống dùng API riêng, chuyển đổi event hoặc nhà cung cấp thứ ba không giữ context tiêu chuẩn. Thiết kế hợp đồng trước khi thêm extractor:

1. Chỉ ra carrier chứa context mà không phá schema hoặc chữ ký message.
2. Dùng API inject của tracer để tạo context; không tự ghép trace ID, parent ID bằng chuỗi tùy ý.
3. Bên nhận extract trước khi khởi tạo phần xử lý cần liên kết.
4. Xác định hành vi khi context thiếu, lỗi định dạng hoặc không đáng tin cậy.
5. Kiểm thử retry, batch, fan-out và adapter ở giữa.

Datadog có hướng dẫn custom propagation/extractor cho đường chưa được hỗ trợ sẵn. Dùng ví dụ đúng runtime, phiên bản; không áp dụng nguyên trạng extractor chỉ xử lý một record cho batch nhiều nguồn. [Trace propagation for Lambda](https://docs.datadoghq.com/serverless/aws_lambda/distributed_tracing/#trace-propagation).

Trace context không phải chứng thư xác thực. Không dùng trace ID để cấp quyền hoặc quyết định khách hàng được truy cập đơn hàng nào. Với ranh giới đối tác, thống nhất chính sách nhận/gửi headers và metadata, đồng thời giữ business correlation ID phù hợp để đối soát khi không thể nối trace.

Không cần bật thu thập toàn bộ request, response hoặc message body chỉ để chứng minh propagation. Có thể kiểm tra context trong môi trường lab bằng metadata cần thiết đã che lọc; giữ token, thông tin cá nhân và payload không liên quan ngoài log.

## 16. Sampling, retention và chi phí bám theo mục tiêu quan sát

Luồng nhiều chặng có thể tạo nhiều span, nhất là khi batch lớn, HTTP retry hoặc consumer thất bại lặp. Trước khi đổi sampling, xác định thiếu dữ liệu ở đâu: SDK có tạo span, span có được gửi, backend có ingest và dữ liệu còn truy vấn được không.

Datadog Lambda dùng `DD_TRACE_SAMPLING_RULES` để cấu hình sampling invocation; ingestion và retention là những bước khác nhau. [Select sampling rates for APM spans](https://docs.datadoghq.com/serverless/aws_lambda/configuration/#select-sampling-rates-for-ingesting-apm-spans).

Không dùng số trace tìm thấy làm mẫu số thay tổng message hoặc tổng yêu cầu. Trong lab lưu lượng thấp, chọn chính sách đủ thấy các lần thử theo phạm vi được phép rồi khôi phục cấu hình sau kiểm chứng. Với event chờ lâu hoặc replay muộn, tra cả thời điểm gửi lẫn xử lý; một đầu không còn hiển thị có thể liên quan lưu giữ dữ liệu thay vì propagation.

Giữ tag metric có số giá trị hữu hạn như `env`, `service`, `event_type`, `outcome`. Đưa workflow ID, message ID và invocation ID vào log hoặc thuộc tính span để điều tra chọn lọc. Tạo metric series cho từng ID làm chi phí tăng theo số công việc mà khả năng tổng hợp vận hành không cải thiện tương xứng.

Đếm retry theo lần thử và đếm kết quả nghiệp vụ theo công việc là hai phép đo khác nhau. Dashboard phải ghi rõ đơn vị: invocation, record, message delivery attempt hoặc workflow hoàn tất.

## 17. Bài thực hành kiểm chứng toàn tuyến

Thực hiện từng kịch bản với lượng event nhỏ, chờ đủ thời gian xử lý rồi lưu bằng chứng.

| Kịch bản | Thay đổi chủ động | Bằng chứng cần thu |
|---|---|---|
| Thành công | `mode=ok` | HTTP thành công, SQS send, consumer completed cùng workflow |
| HTTP chậm | `mode=http_slow` | HTTP span dài hơn; phân biệt queue wait |
| HTTP lỗi | `mode=http_error` | Producer thất bại trước SQS send; không mong consumer xuất hiện |
| Consumer lỗi | `mode=consumer_error` | Producer accepted, record span lỗi, receive/retry và DLQ theo cấu hình |
| Batch nhiều nguồn | Tăng batch size, gửi vài event lab | Phân biệt invocation với từng message/workflow |
| Trace tách có chủ đích | Bỏ propagation ở adapter lab riêng | Log chứng minh công việc đi qua; tìm đúng ranh giới mất context |

Không tắt propagation trên tài nguyên dùng chung để thử nghiệm. Nếu chưa có adapter lab riêng, mô tả thiết kế kiểm thử kịch bản cuối thay vì thay đổi tuyến phục vụ người dùng.

Bản ghi kết quả nên chứa:

```text
Môi trường / Region:
Producer version và service:
Consumer version và service:
Runtime / Lambda Library / tracer / Extension:
Queue và event source mapping:
Batch size / partial batch response / DLQ:
Workflow ID:
Producer invocation ID:
SQS message ID:
Consumer invocation ID hoặc các lần retry:
Chặng HTTP nhìn thấy:
Chặng queue/consumer nhìn thấy:
Thời gian gửi / chờ / xử lý đã đo:
Bằng chứng kết quả nghiệp vụ:
Khoảng chưa quan sát được và giả thuyết tiếp theo:
```

Sau bài thực hành, dừng phát event lỗi, kiểm tra message lab còn ở queue/DLQ và xử lý theo kế hoạch thử nghiệm. Khôi phục sampling hoặc propagation tạm thời, giữ bằng chứng cần học và gỡ tài nguyên lab khi không dùng nữa theo phạm vi sở hữu.

Bạn đạt mục tiêu khi đi từ một yêu cầu tới HTTP dependency, từ thao tác gửi message tới từng lần xử lý consumer, đồng thời giải thích khoảng chờ và kết quả cuối. Khi không nối được toàn bộ trace, bạn vẫn chỉ ra chặng đã có bằng chứng, chặng còn thiếu context và tín hiệu sẽ kiểm chứng giả thuyết tiếp theo.