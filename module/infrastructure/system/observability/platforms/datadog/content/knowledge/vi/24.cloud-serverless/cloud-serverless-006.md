# Quan sát AWS Lambda và vai trò extension, SDK, forwarder

Quan sát Lambda không bắt đầu bằng việc tìm một host để cài Agent. Ta cần biết tín hiệu nào đến từ AWS, tín hiệu nào được tạo trong application runtime và thành phần nào chuyển dữ liệu tới Datadog. Extension, SDK/Lambda Library và Forwarder có thể xuất hiện trong cùng kiến trúc nhưng không làm cùng một việc.

Bài này tập trung vào Lambda Event Functions theo mô hình thông thường, với một function lab có invocation thành công và lỗi biết trước. Những chế độ compute/runtime đặc biệt, như Managed Instances, Durable Functions hoặc các loại Lambda mới, cần được đối chiếu tài liệu hỗ trợ riêng thay vì áp mọi giả định lifecycle của bài.

## 1. Ba lớp tín hiệu trong một ứng dụng Lambda

| Lớp | Câu hỏi | Nguồn điển hình |
| --- | --- | --- |
| Platform/service | Function có bị throttle, lỗi hoặc tăng concurrency không? | AWS Lambda/CloudWatch và AWS integration |
| Invocation/runtime | Lần chạy nào cold start, dùng memory ra sao, runtime mất bao lâu? | Lambda telemetry và khả năng enhanced metrics |
| Application | Handler gọi dependency nào, lỗi ở đâu, thao tác nghiệp vụ nào? | Datadog SDK/Lambda Library và application logs |

Một function có CloudWatch invocation metrics chưa chắc có traces. Có application logs chưa chắc có custom spans. Có trace của handler cũng chưa chứng minh đã quan sát toàn bộ queue/API/database xung quanh.

Datadog có các đường lấy CloudWatch metrics, enhanced metrics và custom metrics cho Lambda. Chọn nguồn theo câu hỏi, không cộng những metric cùng đếm một quần thể invocation chỉ vì chúng có namespace khác. [Tài liệu AWS Lambda metrics của Datadog](https://docs.datadoghq.com/serverless/aws_lambda/metrics/).

Một hợp đồng quan sát nhỏ nên ghi function ARN, account/region, alias/version, service/env/version, đường metrics, đường logs và cách instrument runtime.

## 2. SDK, Extension và Forwarder khác nhau thế nào?

| Thành phần | Chạy ở đâu? | Vai trò chính |
| --- | --- | --- |
| Datadog SDK/Lambda Library | Trong application runtime/package/layer phù hợp | Instrument handler/thư viện, tạo traces/custom spans/custom metrics theo hỗ trợ |
| Datadog Lambda Extension | Cùng execution environment với function | Nhận/xử lý và gửi telemetry từ môi trường Lambda tới Datadog |
| Datadog Forwarder | Một Lambda function riêng | Nhận nguồn logs/events AWS được cấu hình rồi chuyển dữ liệu tới Datadog |
| Datadog AWS integration | Kết nối cloud integration | Thu CloudWatch metrics cùng metadata/quyền được cấu hình |

SDK biết ngữ cảnh runtime và các thư viện ứng dụng. Extension có vị trí gần invocation để nhận telemetry và vận chuyển. Forwarder nằm ngoài execution environment của application Lambda.

Không dùng ba câu sau thay nhau:

```text
Đã thêm Extension
Đã instrument application runtime
Đã có log subscription tới Forwarder
```

Mỗi câu cần một loại bằng chứng khác. Thêm layer Extension không tự chứng minh một Python/Java/Node.js dependency đã có spans.

## 3. Luồng Extension cùng SDK

```mermaid
flowchart LR
    H[Handler và thư viện ứng dụng] --> S[SDK hoặc Datadog Lambda Library]
    S --> E[Datadog Lambda Extension]
    P[Lambda Telemetry API] --> E
    E --> D[Datadog metrics, logs và traces]
    P --> C[CloudWatch theo cấu hình AWS]
```

Datadog Lambda Extension hỗ trợ gửi telemetry từ execution environment, còn runtime-specific library phối hợp để tạo dữ liệu ứng dụng. Tài liệu hiện hành khuyến nghị Extension cho Serverless Monitoring của Lambda. [Tài liệu Datadog Lambda Extension](https://docs.datadoghq.com/serverless/libraries_integrations/extension/).

Phân biệt:

- Platform telemetry cho biết điều gì xảy ra với Lambda environment/invocation.
- SDK instrumentation bổ sung cấu trúc hoạt động bên trong ứng dụng.
- Transport thành công không bảo đảm instrumentation có đủ coverage.

Một function chỉ dùng thư viện không được auto-instrument vẫn có thể cần custom spans cho phần nghiệp vụ. Ngược lại, tự tạo span cho mọi dòng code không phải cách làm tốt hơn; chọn ranh giới thao tác có ý nghĩa khi điều tra.

## 4. Extension dùng lifecycle của Lambda, không phải Agent trên VM

AWS external extensions chạy như process riêng trong execution environment và tham gia các giai đoạn khởi tạo, invoke/shutdown theo cơ chế được hỗ trợ. Chúng chia sẻ CPU, memory, storage tạm và execution role/security context với function. [Tài liệu AWS Lambda Extensions API](https://docs.aws.amazon.com/lambda/latest/dg/runtimes-extensions-api.html).

Hệ quả vận hành:

| Đặc điểm | Điều cần đánh giá |
| --- | --- |
| Có startup/init | Cold-start behavior có thể thay đổi |
| Chia sẻ resources | Cần memory/CPU đủ cho runtime và extension |
| Cùng quyền IAM | Quyền đọc secret cho extension cũng thuộc role của function |
| Cùng đường network | VPC/egress của function ảnh hưởng telemetry |
| Có flush/buffering | Thời gian dữ liệu tới backend có thể khác thời điểm response |

Không cài một Docker host Agent với `/proc`, Docker socket và host networking vào Lambda. Extension được đóng gói qua layer cho ZIP deployment hoặc theo cách đưa vào container image được hỗ trợ.

Đồng thời, không giả định mọi compute mode của Lambda có cùng một invocation trên một environment hoặc cùng flush strategy. Kiểm tra hướng dẫn của mode/version thực tế khi rời phạm vi Lambda thông thường trong lab.

## 5. Telemetry API và CloudWatch không phải một công tắc loại trừ

AWS Telemetry API cho extension nhận platform telemetry, function logs và extension logs theo subscription. Việc extension đăng ký không tự tắt việc AWS gửi logs/metrics tới CloudWatch hoặc traces tới X-Ray khi được cấu hình. [Tài liệu AWS Lambda Telemetry API](https://docs.aws.amazon.com/lambda/latest/dg/telemetry-api.html).

Vì vậy, khi dùng Extension để gửi Lambda logs trực tiếp tới Datadog, bạn vẫn phải hiểu CloudWatch logging và các subscriptions hiện có. “Không cần CloudWatch làm chặng trung gian cho đường Datadog này” khác “CloudWatch không còn lưu logs”.

Một tình huống trùng dữ liệu:

```text
Cùng application log
  → Extension → Datadog
  → CloudWatch subscription → Forwarder → Datadog
```

Hai bản có thể khác metadata hoặc thời gian đến nhưng vẫn mô tả cùng record. Đừng xem đó là hai lỗi application chỉ vì query trả hai hàng.

Chọn một đường chủ động cho mỗi nguồn log khi không có mục đích thu song song rõ ràng. Việc chuyển đường cần xác minh dữ liệu mới và duplicate trước khi bỏ đường cũ.

## 6. Forwarder vẫn có vai trò trong hệ sinh thái AWS

Datadog Forwarder là một Lambda riêng có thể nhận CloudWatch/S3 logs và các nguồn được hỗ trợ rồi gửi sang Datadog. Với application Lambda telemetry, Datadog khuyến nghị dùng Extension; Forwarder vẫn phục vụ các nguồn logs AWS khác và các triển khai phù hợp. [Tài liệu Datadog Forwarder](https://docs.datadoghq.com/logs/guide/forwarder/).

Ví dụ kiến trúc:

| Nguồn | Đường được chọn |
| --- | --- |
| Application Lambda logs/traces | SDK cùng Extension trong function |
| API Gateway access logs | Đường cloud logging/Forwarder đã cấu hình |
| Logs dịch vụ ghi S3 | Trigger/delivery qua Forwarder phù hợp |
| CloudWatch Lambda service metrics | AWS integration |

Không cần gỡ toàn bộ Forwarder của một account chỉ vì đã chuyển một function sang Extension. Nó có thể còn phục vụ những log groups/buckets khác.

Forwarder cần được deploy và gắn triggers/subscriptions đúng nguồn. Một stack Forwarder tồn tại mà không có nguồn gửi vào không tự thu mọi logs trong account.

Khi nâng Forwarder, kiểm tra version, architecture, template và dependencies hiện hành. Đừng dùng khả năng của phiên bản mới để suy rằng một Forwarder cũ trong môi trường đang có cùng support.

## 7. Chọn một đường cài đặt để giữ cấu hình bền vững

Datadog có nhiều cách instrument Lambda, bao gồm tooling và tích hợp IaC theo runtime. Chọn cách phù hợp nguồn quản lý của function để lần deploy tiếp theo không xóa cấu hình vừa bật. [Tài liệu Instrument AWS Lambda applications](https://docs.datadoghq.com/serverless/aws_lambda/instrumentation/).

Trước thay đổi, ghi:

```text
Function account/region/ARN và alias/version
Runtime, architecture, package type
Original handler hoặc image command
Existing layers/extensions/tracers
Memory/timeout/concurrency settings
Execution role, network/VPC và secret references
Đường logs hiện tại, bao gồm Forwarder subscriptions
Nguồn IaC hoặc deployment pipeline
```

Một thay đổi trực tiếp trong console có thể giúp thử nhanh trên function lab, nhưng phải được đưa về nguồn quản lý nếu muốn giữ lâu dài. Ngược lại, không chạy một công cụ sửa toàn bộ functions theo regex rộng khi mục tiêu mới là một function thử.

Với layer ARN, chọn đúng region, partition, architecture và runtime support. Không hardcode một ARN sao chép từ account/region khác rồi xem lỗi startup là lỗi application.

## 8. Ví dụ hợp đồng cấu hình Python

Lab dùng file `app.py` với handler gốc `app.handler`. Với cách handler redirection được tài liệu Python hỗ trợ, cấu hình cuối có dạng:

```yaml
Handler: datadog_lambda.handler.handler
Layers:
  - "<DATADOG_PYTHON_LIBRARY_LAYER_ARN>"
  - "<DATADOG_EXTENSION_LAYER_ARN>"
Environment:
  Variables:
    DD_LAMBDA_HANDLER: app.handler
    DD_SITE: "<DATADOG_SITE>"
    DD_API_KEY_SECRET_ARN: "<API_KEY_SECRET_ARN>"
    DD_TRACE_ENABLED: "true"
    DD_SERVERLESS_LOGS_ENABLED: "true"
    DD_ENV: lab
    DD_SERVICE: lambda-observability-lab
    DD_VERSION: "1.0"
```

Đây là fragment mô tả cấu hình cần hợp nhất, không phải template deploy đầy đủ. Thay mọi placeholder và chọn versions/architecture phù hợp trước khi dùng. Secret được hướng dẫn theo định dạng mà cơ chế này yêu cầu và role cần quyền đọc secret tương ứng. [Tài liệu instrumentation Lambda Python](https://docs.datadoghq.com/serverless/aws_lambda/instrumentation/python/).

Đọc riêng hai handler:

| Handler | Vai trò |
| --- | --- |
| `datadog_lambda.handler.handler` | Entry point wrapper theo phương án cài này |
| `app.handler` trong `DD_LAMBDA_HANDLER` | Handler ứng dụng thật mà wrapper gọi |

Đặt wrapper nhưng thiếu package/layer có thể gây import error trước khi code lab chạy. Đổi handler gốc nhưng quên cập nhật cấu hình chuyển tiếp cũng có thể làm function lỗi.

Với runtime khác, dùng hướng dẫn tương ứng; không chuyển tên Python wrapper sang Java/Node.js/.NET. Nếu dùng wrapper trong code thay vì handler redirection, tránh bọc hai lần ngoài ý định.

## 9. Function lab tạo bằng chứng biết trước

Code thử trong `app.py`:

```python
import json
import time


def handler(event, context):
    event = event or {}
    mode = event.get("mode", "ok")

    print(json.dumps({
        "lab_marker": "lambda-observability-001",
        "lab_request_id": context.aws_request_id,
        "mode": mode,
        "stage": "handler_started"
    }))

    if mode == "slow":
        time.sleep(0.2)

    if mode == "error":
        raise RuntimeError("intentional_lambda_lab_error")

    return {
        "ok": True,
        "mode": mode,
        "request_id": context.aws_request_id
    }
```

Code chỉ phát marker và hành vi giả; không log toàn bộ event, authorization headers hoặc payload thật. `lab_request_id` là field lab do ta chọn, không phải lời hứa parser tự biến nó thành field correlation chuẩn.

Ba chế độ:

| Mode | Điều chủ động tạo |
| --- | --- |
| `ok` | Handler trả thành công |
| `slow` | Thêm khoảng sleep nhỏ trong handler |
| `error` | Ném exception có tên dễ tìm |

Sleep không mô phỏng mọi loại latency production và không chứng minh CPU pressure. Nó chỉ tạo một khoảng handler runtime biết trước để đối chiếu.

Triển khai code bằng pipeline/IaC của lab với cấu hình instrumentation đã chọn. Không thay production handler bằng code thử này.

## 10. Gọi đúng function/version và đọc kết quả invoke

Trước thử, xác minh AWS caller và region theo môi trường lab. Chọn function/alias cụ thể, tránh vô tình gọi một version đang phục vụ production.

Ví dụ AWS CLI v2, thay placeholders:

```bash
aws lambda invoke \
  --region <AWS_REGION> \
  --function-name <LAB_FUNCTION_NAME_OR_ARN> \
  --cli-binary-format raw-in-base64-out \
  --payload '{"mode":"ok"}' \
  ok-response.json
```

Lặp lại có chủ đích với `slow` và `error`, dùng tên response file khác nếu muốn giữ bằng chứng. Lệnh invoke có tác động thực thi function; chỉ dùng function thử không làm thay đổi dữ liệu thật.

Synchronous invocation trả thông tin API invoke cùng response của function. API call được chấp nhận không tự chứng minh handler thành công; đọc cả dấu hiệu function error và response payload. [Tài liệu AWS synchronous invocation](https://docs.aws.amazon.com/lambda/latest/dg/invocation-sync.html).

Ghi:

```text
Thời gian gọi và timezone
Function ARN/qualifier cùng executed version
Mode được gửi
Request ID nếu có trong response/logs
Kết quả handler hoặc lỗi chủ động
Instrumentation revision đã deploy
```

Một response object chứa trường HTTP `statusCode` theo convention ứng dụng cũng không tự có cùng ý nghĩa với Lambda function error. Tách lớp API gateway/client response và exception/runtime outcome.

## 11. Xác minh theo ba loại telemetry

Trong Datadog, chọn đúng organization/site và timeframe sau lần deploy/invoke. Dùng service/env/version cùng function/account/region thực tế để thu hẹp.

| Tín hiệu | Bằng chứng tối thiểu |
| --- | --- |
| Metrics | Có invocation/resource/runtime signal mới đúng function |
| Logs | Tìm marker `lambda-observability-001` đúng lần thử |
| Traces | Có trace/span của handler hoặc request theo instrumentation hỗ trợ |
| Error | Invocation mode error gắn với lỗi chủ động trong dữ liệu phù hợp |
| Identity | Version/alias/account/region không bị trộn với function khác |

Không yêu cầu mọi invocation phải thành một trace được giữ và tìm thấy; sampling/retention cùng cấu hình ảnh hưởng dữ liệu có thể query. Ngược lại, một metric invocation tăng không chứng minh SDK đã nạp.

Đọc timestamps cụ thể. Một function có dữ liệu lịch sử từ một lần instrument cũ chưa chứng minh cấu hình mới đang hoạt động.

Nếu chỉ logs tới, kiểm tra SDK/handler/tracing trước. Nếu trace được tạo nhưng submission lỗi, xem Extension/site/network. Nếu AWS metrics có nhưng mọi telemetry trực tiếp thiếu, ưu tiên kiểm tra execution environment instrumentation và đường egress.

## 12. CloudWatch metrics và enhanced metrics không được cộng trùng

Ví dụ một batch có 100 invocations được cả CloudWatch và enhanced metrics quan sát. Tổng công việc vẫn là 100 invocations theo cùng định nghĩa, không phải 200.

| Nguồn | Điều cần đối chiếu |
| --- | --- |
| AWS Lambda/CloudWatch | Service metric definition, dimensions, period/statistic và độ trễ |
| `aws.lambda.enhanced.*` | Kiểu metric/aggregation, runtime metadata và thời gian cập nhật |
| Custom business metric | Điểm ghi trong code, đơn vị nghiệp vụ và tags |

AWS phân biệt invocations, function errors và throttles; một invocation request bị throttle không tự tham gia mẫu số giống lần handler đã chạy. Error rate phải có tử/mẫu cùng semantics. [Tài liệu AWS Lambda metric types](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics-types.html).

Không tính error rate bằng một tử từ đường enhanced và mẫu từ CloudWatch trong cửa sổ ngắn mà chưa đánh giá alignment/coverage. Cùng namespace cũng chưa đủ nếu dimensions/function versions khác nhau.

Một job nghiệp vụ có thể retry nhiều invocations; số Lambda invocations khác số đơn hàng hoặc số message xử lý thành công cuối cùng. Đặt custom metrics cho câu hỏi nghiệp vụ, không đổi tên infrastructure metric để che khác biệt.

## 13. Cold start và overhead cần nhiều mốc thời gian

Tách các đại lượng:

```text
Client/end-to-end latency
Runtime/handler duration
Initialization/cold-start components
Post-runtime extension work
Billed duration và tài nguyên liên quan
```

Một synchronous response có thể được trả trước khi external extension hoàn tất phần việc của nó. Nhưng extension vẫn chia sẻ resources và có init overhead, nên không được kết luận instrumentation không thể ảnh hưởng latency hoặc mức tài nguyên.

Datadog có metrics như `aws.lambda.enhanced.runtime_duration` và `aws.lambda.enhanced.post_runtime_duration` để tách góc nhìn theo định nghĩa được cung cấp. Đọc đơn vị thật trước khi so sánh; không giả định mọi metric có chữ duration cùng dùng milliseconds.

Đừng tự cộng mọi duration có sẵn để ra end-to-end latency. Một số giai đoạn có thể chồng nhau hoặc có phạm vi đo khác; client/network/upstream cũng có phần thời gian ngoài handler.

Một phép so sánh có ích giữ app code, traffic, memory và version nhất quán, rồi ghi cả cold/warm samples. Một invocation duy nhất sau deploy không đủ đại diện p95 của workload.

Không khẳng định lần gọi thứ hai chắc chắn dùng cùng environment. Scaling, lifecycle và cấu hình concurrency ảnh hưởng environment thực tế; dùng metadata cold start/initialization để phân loại bằng chứng.

## 14. Flush và dữ liệu tới trễ khác lỗi application

Telemetry cần được gửi ra khỏi environment trong các điều kiện lifecycle và buffering cụ thể. Extension version/compute mode có thể thay đổi flush strategy; giữ hướng dẫn đúng version thay vì sao chép một biến cũ rồi coi mọi hành vi giống nhau.

Các tình huống cần xem:

| Quan sát | Điều cần kiểm tra |
| --- | --- |
| Response đã về nhưng dữ liệu chưa xuất hiện | Flush/ingest latency, timeframe và site |
| Chỉ một phần cuối invocation thiếu | Timeout/shutdown, buffer và lỗi gửi |
| Function ít traffic có độ trễ khác function bận | Flush behavior theo workload/cấu hình |
| Enhanced metrics có nhưng không có app spans | SDK/instrumentation support và sampling |
| Logs có exception của Extension | Phân biệt lỗi bộ thu với lỗi handler |

Không sleep lâu trong handler chỉ để cho tracing “kịp gửi” nếu đang dùng cơ chế Lambda được hỗ trợ. Trước tiên kiểm tra cấu hình lifecycle và diagnostics của phiên bản đã triển khai.

Cũng không dùng việc invocation trả thành công làm chứng nhận telemetry không thể bị mất. Tính liên tục của pipeline quan sát cần được kiểm tra bằng dữ liệu mới và lỗi bộ thu.

## 15. Correlation cần đúng invocation và trace context

Các identifiers có vai trò khác nhau:

| Identifier | Dùng để nối gì? |
| --- | --- |
| Function ARN/name | Tài nguyên function |
| Alias/executed version | Revision/traffic routing |
| AWS Lambda request ID | Một invocation cụ thể |
| Trace ID/span ID | Chuỗi thao tác trong distributed tracing |
| Business/message ID | Nghiệp vụ hoặc event mà ứng dụng xử lý |

Request ID không tự là trace ID. Một trace phân tán có thể gồm upstream/downstream khác, và một business event có thể tạo nhiều invocations do retry.

Datadog có cơ chế correlation logs/traces Lambda tùy đường Extension/Forwarder cùng runtime/logger. Kiểm tra fields đã parse thật, không chỉ tìm hai record cùng service name. [Tài liệu Lambda Log Collection và correlation](https://docs.datadoghq.com/serverless/aws_lambda/logs/).

Trong lab, dùng request ID cùng thời gian để tìm đúng invocation, rồi mở trace liên quan nếu có. Nếu log marker xuất hiện hai lần, đối chiếu route trước khi gọi đó là retry của ứng dụng.

Giữ request IDs trong logs/traces phù hợp; không đưa mỗi request ID thành tag của một custom metric dài hạn. Điều đó có thể tăng số series mà không giúp aggregate workload.

## 16. IAM và network của Extension khác Forwarder

Extension dùng execution role/security context của application function. Forwarder có execution role và triggers của Lambda riêng. AWS integration có role đọc cloud riêng. Ba identities không thay nhau.

| Đường | Quyền/kết nối cần xét |
| --- | --- |
| Function/Extension đọc API-key secret | Secret ARN, GetSecretValue và KMS permissions nếu áp dụng |
| Extension gửi Datadog | Site, DNS, TLS, proxy/egress/VPC routing |
| CloudWatch/S3 gửi Forwarder | Subscription/trigger/invoke permissions và source setup |
| Forwarder gửi Datadog | Credential, endpoint và network của Forwarder |
| AWS integration đọc service metrics | Role trust/policies và scope cloud |

Không cấp quyền đọc mọi secret chỉ để tiện cấu hình một API key. Cũng không thêm application key vào runtime nếu mục tiêu chỉ là gửi telemetry.

Một Lambda trong VPC không tự có đường outbound tới mọi endpoint ngoài VPC. Đọc route, NAT/private networking options theo môi trường, kiểm tra cả đường secret và đường telemetry. Image/code deploy thành công chưa chứng minh hai đường đó hoạt động.

Khi logs đi qua Forwarder, lỗi gửi ở Forwarder có thể làm nhiều application functions cùng mất logs trong Datadog dù mỗi handler vẫn chạy bình thường.

## 17. Chuyển từ Forwarder sang Extension theo từng nguồn

Kế hoạch cho một function lab hoặc canary:

```text
Ghi đường thu hiện tại và danh sách subscriptions/triggers
Lưu cấu hình handler/layers/env trước thay đổi
Chọn library/Extension versions tương thích
Triển khai trên một function/alias thử
Chứng minh metrics/logs/traces mới từ đường Extension
Kiểm tra record trùng nếu còn Forwarder cho cùng log group
Chuyển hoặc gỡ đúng subscription không cần nữa
Giữ Forwarder cho các nguồn khác vẫn phụ thuộc
```

Datadog mô tả Extension là đường khuyến nghị cho Lambda telemetry, trong khi Forwarder còn vai trò với các AWS service logs khác. [Hướng dẫn cân nhắc migration sang Extension](https://docs.datadoghq.com/serverless/guide/extension_motivation/).

Đừng tắt toàn bộ Forwarder trước rồi mới xem function nào chưa được instrument. Một migration có thể chạy theo tập function/alias và lưu coverage của từng nhóm.

Khi rollback, khôi phục đồng bộ handler/library/layers/environment và log route theo dependency. Gỡ library nhưng giữ wrapper handler có thể làm function lỗi khởi động; bật lại Forwarder mà quên tắt đường logs trùng cũng chưa phải quay lại trạng thái cũ rõ ràng.

## 18. Sampling, payload và chi phí thu phải có mục đích

Tăng observability không có nghĩa thu mọi payload và giữ mọi trace. Một event Lambda có thể chứa dữ liệu khách hàng, token hoặc nội dung message không nên được gửi nguyên vẹn chỉ để thử correlation.

Các lựa chọn nên được ghi:

| Lựa chọn | Câu hỏi |
| --- | --- |
| Trace sampling/retention | Cần đại diện workload nào và giữ lỗi ra sao? |
| Log route/filters | Record nào phục vụ điều tra, có trùng đường không? |
| Payload capture | Có cần và có được phép thu các fields cụ thể không? |
| Custom metric tags | Có stable dimensions hay IDs thay đổi từng request? |
| Memory/timeout | Có đủ cho runtime và bộ thu khi tải thay đổi? |
| Layer/SDK/Extension versions | Có kế hoạch nâng cấp và kiểm tra overhead không? |

Đo observed usage/startup/duration sau instrument trước khi mở rộng. Không giảm memory để bù overhead một cách máy móc; CPU allocation và thời gian chạy cũng có thể thay đổi theo cấu hình Lambda.

Đối với function gọi theo batch/async, retries và partial failures cần được đọc theo semantics nguồn. Một error spike có thể là nhiều lần thử cùng business event, không phải từng ấy khách hàng khác nhau.

## 19. Chẩn đoán theo thành phần chịu trách nhiệm

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| Import error trước handler | Library/layer/runtime và wrapper handler |
| Extension không khởi tạo | Layer/image architecture, version và startup diagnostics |
| Có logs nhưng không có trace | SDK nạp, handler wrapping, tracing config và request |
| Trace tạo nhưng không gửi được | Extension credential/site/network |
| Chỉ CloudWatch metrics có | Cloud integration đang chạy, runtime instrumentation có thể chưa đạt |
| Logs trùng trong Datadog | Extension và Forwarder cùng log group/source |
| Nhiều functions cùng mất forwarded logs | Forwarder errors/throttles/credential/trigger path |
| Duration tăng sau instrument | Tách init/runtime/post-runtime/client latency và resource usage |
| Lỗi mode error không thấy metric mong đợi | Cùng function/version/time, aggregation và nguồn metrics |
| Request ID khớp nhưng không có trace giữ lại | Sampling/retention/instrumentation coverage |
| Đổi layer không có hiệu lực với alias thử | Published version/alias routing và cấu hình thật được invoke |
| Rollback làm handler không import được | Wrapper và library phải được thay đồng bộ |

Đọc cả application logs, Extension diagnostics và Forwarder status nếu dùng. Một exception của handler khác một lỗi auth của telemetry pipeline.

Không tăng timeout hoặc cấp IAM rộng như phản xạ đầu tiên. Xác định lỗi xảy ra khi import, invoke, flush, trigger hay query backend rồi sửa đúng chặng.

## 20. Bài thực hành hoàn chỉnh

Bài thử gồm bốn mốc:

1. Xác nhận cấu hình function lab: runtime/architecture, handler gốc, SDK/library, Extension và log route.
2. Gọi `ok`, `slow`, `error`, ghi time/request ID/executed version và response.
3. Tìm metric mới, log marker và trace tương ứng theo khả năng/sampling; giải thích phần nào còn thiếu.
4. Kiểm tra không thu trùng log qua Forwarder, ghi overhead/giới hạn và cách rollback.

Một báo cáo lab ngắn nên có:

```text
Function account/region/ARN và alias/version
Datadog service/env/version/site
Library/SDK và Extension versions
Đường logs chủ động
Kết quả ba chế độ invoke
Metric + log + trace bằng chứng mới
Cách phân biệt handler error với pipeline error
Giới hạn sampling/retention và phần chưa xác minh
```

Dọn đúng function/resources lab theo nguồn quản lý khi không dùng tiếp, giữ các Forwarder/subscriptions dùng chung còn cần thiết. Không xóa mọi layer hoặc toàn bộ log group production để kết thúc bài thử.

Bạn đạt mục tiêu khi giải thích được SDK tạo ngữ cảnh ứng dụng nào, Extension nhận/gửi gì trong execution environment và Forwarder còn phục vụ nguồn nào bên ngoài. Từ đó, mỗi khoảng thiếu dữ liệu hoặc record trùng đều có một đường kiểm chứng cụ thể thay vì được gom vào kết luận “Datadog Lambda bị lỗi”.