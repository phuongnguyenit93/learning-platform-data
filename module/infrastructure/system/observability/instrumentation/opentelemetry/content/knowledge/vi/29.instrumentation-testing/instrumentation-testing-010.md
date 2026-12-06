# Kiểm thử pipeline Collector bằng dữ liệu đầu vào xác định

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định đầu vào, biến đổi và đầu ra mong đợi của một Collector pipeline.
- Tạo fixture OTLP cố định cho traces, metrics và logs.
- Phân biệt kiểm tra cấu hình, kiểm thử component, kiểm thử tích hợp và kiểm thử end-to-end.
- Dùng otelcol validate, OTLP/HTTP và debug exporter để kiểm tra pipeline cục bộ.
- Xây dựng assertion dựa trên trace ID, span ID, attributes, metric points và log records.
- Phân biệt dữ liệu được receiver chấp nhận với dữ liệu đã được exporter gửi và backend lưu.
- Kiểm thử filter, transform, batching, sampling, retry và partial success.
- Dùng telemetrygen cho smoke/load test và hiểu giới hạn của dữ liệu sinh động khi cần kết quả golden.
- Thiết kế bộ kiểm thử lặp lại được trong CI mà không phụ thuộc backend production.

## 1. Vì sao cần dữ liệu đầu vào xác định?

OpenTelemetry Collector nhận traces, metrics và logs, đưa dữ liệu qua một chuỗi receivers, processors, connectors và exporters. Một thay đổi nhỏ trong cấu hình có thể làm mất span, đổi resource attribute, thay đổi metric dimensions hoặc khiến log record không còn trace context.

Kiểm thử bằng dữ liệu đầu vào xác định giúp trả lời những câu hỏi cụ thể:

- Receiver có nhận đúng tín hiệu và giao thức không?
- Processor có thêm, sửa, xóa hoặc lọc đúng thuộc tính không?
- Batch processor có phát dữ liệu sau thời gian chờ không?
- Connector có chuyển đổi dữ liệu đúng như mong đợi không?
- Exporter có nhận được dữ liệu sau xử lý không?
- Khi input lỗi hoặc backend unavailable, pipeline phản hồi theo đúng hợp đồng không?

Một fixture tốt có những giá trị được kiểm soát: service name, trace ID, span ID, tên span, timestamp, metric value, log body và attributes. Khi chạy lại cùng fixture trên cùng cấu hình, kết quả cần tương đương về semantics.

~~~text
Fixture cố định
      |
      v
OTLP receiver
      |
      v
Processor / Connector
      |
      v
Exporter
      |
      v
Test sink / mock backend
      |
      v
Assertions
      |
      +---- PASS: dữ liệu và biến đổi đúng
      |
      +---- FAIL: thiếu, thừa hoặc sai dữ liệu
~~~

Không nên dùng một lượng telemetry ngẫu nhiên lớn để xác nhận một biến đổi đơn giản. Bắt đầu bằng fixture nhỏ, có thể kiểm tra từng record; sau đó mới chạy smoke test và load test.

## 2. Các lớp kiểm thử Collector pipeline

| Loại kiểm thử | Phạm vi | Ví dụ |
|---|---|---|
| Configuration validation | Cấu trúc cấu hình và component có được binary hỗ trợ | otelcol validate |
| Component test | Một receiver, processor, exporter hoặc connector | Kiểm tra attributes processor xóa trường nhạy cảm |
| Pipeline integration test | Nhiều component nối với nhau | OTLP receiver → resource processor → debug exporter |
| End-to-end test | Nguồn gửi telemetry đến sink/backend thử nghiệm | Gửi OTLP fixture, nhận dữ liệu ở mock OTLP backend |
| Failure test | Hành vi khi lỗi | Payload sai, exporter timeout, queue đầy |
| Performance/stability test | Throughput, latency, tài nguyên và thời gian dài | Burst telemetry, soak test |

otelcol validate không thay thế kiểm thử tích hợp. Nó không chứng minh endpoint backend có thể kết nối, credential hợp lệ hoặc dữ liệu sau xử lý đúng với yêu cầu nghiệp vụ.

## 3. Chọn công cụ theo mục tiêu

Các công cụ thường dùng:

- **otelcol validate:** kiểm tra cấu hình bằng chính Collector distribution đang triển khai.
- **OTLP/HTTP fixtures:** gửi dữ liệu JSON/protobuf có giá trị cố định vào receiver.
- **debug exporter:** quan sát dữ liệu Collector chuyển đến exporter.
- **Mock OTLP backend:** nhận và lưu dữ liệu export để test assertion tự động.
- **telemetrygen:** tạo telemetry tổng hợp để smoke test, kiểm tra khả năng nhận và tạo tải.
- **Collector Testbed:** framework dành cho kiểm thử end-to-end, correctness, benchmark và stability trong phát triển Collector/component.

Mỗi công cụ có vai trò khác nhau. Fixture cố định phù hợp với golden assertions; telemetrygen phù hợp để tạo traffic nhanh; mock backend phù hợp để xác nhận dữ liệu thật sự đi qua exporter; Testbed phù hợp với nhà phát triển Collector và component.

## 4. Thiết kế fixture xác định

Một fixture nên:

1. Có định danh ổn định cho từng record.
2. Dùng timestamp cố định, không sinh thời gian hiện tại trong test golden.
3. Dùng service/resource attributes đã biết.
4. Chứa cả trường cần giữ và trường cần biến đổi/xóa.
5. Có số lượng records nhỏ để assertion dễ đọc.
6. Được lưu trong version control cùng test.
7. Không chứa token, dữ liệu khách hàng hoặc bí mật thật.

Ví dụ một trace fixture có trace ID và span ID cố định:

~~~json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": {
            "name": "pipeline-fixture",
            "version": "1.0.0"
          },
          "spans": [
            {
              "traceId": "5B8EFFF798038103D269B633813FC60C",
              "spanId": "EEE19B7EC3C1B174",
              "name": "POST /orders",
              "kind": 2,
              "startTimeUnixNano": "1700000000000000000",
              "endTimeUnixNano": "1700000000123000000",
              "attributes": [
                {
                  "key": "http.request.method",
                  "value": { "stringValue": "POST" }
                },
                {
                  "key": "http.route",
                  "value": { "stringValue": "/orders" }
                },
                {
                  "key": "test.secret",
                  "value": { "stringValue": "FIXTURE_SECRET_REMOVE" }
                }
              ],
              "status": { "code": 1 }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là OTLP/HTTP JSON mapping: tên field dùng lowerCamelCase, trace ID/span ID là chuỗi hex, timestamp 64-bit được biểu diễn bằng chuỗi thập phân và enum được biểu diễn bằng số nguyên. kind bằng 2 là SERVER; status code bằng 1 là OK.

Fixture cố ý có test.secret để kiểm tra processor xóa trường. Chỉ dùng chuỗi giả lập này trong môi trường test.

## 5. Fixture cho metrics và logs

Để kiểm tra đủ ba tín hiệu, có thể dùng resource và scope giống nhau. Metric fixture sau ghi một cumulative monotonic sum với giá trị cố định:

~~~json
{
  "resourceMetrics": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeMetrics": [
        {
          "scope": {
            "name": "pipeline-fixture",
            "version": "1.0.0"
          },
          "metrics": [
            {
              "name": "checkout.requests",
              "description": "Requests in fixture",
              "unit": "{request}",
              "sum": {
                "aggregationTemporality": 2,
                "isMonotonic": true,
                "dataPoints": [
                  {
                    "startTimeUnixNano": "1700000000000000000",
                    "timeUnixNano": "1700000001000000000",
                    "asInt": "3",
                    "attributes": [
                      {
                        "key": "http.route",
                        "value": { "stringValue": "/orders" }
                      }
                    ]
                  }
                ]
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

aggregationTemporality bằng 2 biểu thị CUMULATIVE. Metric fixture dùng timestamp và giá trị cố định để test không phụ thuộc vào thời gian chạy.

Log fixture có trace ID/span ID trùng với trace fixture để kiểm tra tương quan:

~~~json
{
  "resourceLogs": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeLogs": [
        {
          "scope": {
            "name": "pipeline-fixture",
            "version": "1.0.0"
          },
          "logRecords": [
            {
              "timeUnixNano": "1700000000123000000",
              "severityNumber": 9,
              "severityText": "INFO",
              "body": {
                "stringValue": "checkout completed"
              },
              "attributes": [
                {
                  "key": "event.name",
                  "value": { "stringValue": "checkout.completed" }
                }
              ],
              "traceId": "5B8EFFF798038103D269B633813FC60C",
              "spanId": "EEE19B7EC3C1B174"
            }
          ]
        }
      ]
    }
  ]
}
~~~

Khi kiểm thử, xác nhận log record giữ trace ID/span ID, severity, body và resource attributes theo đúng kỳ vọng. Không yêu cầu Collector tự tạo correlation nếu fixture không gửi trace context hoặc pipeline không có processor thực hiện việc đó.

## 6. Cấu hình pipeline test tối giản

Một pipeline test có thể nhận OTLP/HTTP, thêm resource attribute cố định, gom batch rồi in dữ liệu bằng debug exporter:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  resource/test:
    attributes:
      - key: deployment.environment.name
        value: test
        action: upsert

  attributes/redact:
    actions:
      - key: test.secret
        action: delete

  batch/test:
    timeout: 1s
    send_batch_size: 10

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/test, attributes/redact, batch/test]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [resource/test, batch/test]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [resource/test, attributes/redact, batch/test]
      exporters: [debug]
~~~

Đây là cấu hình minh họa cho Collector distribution có OTLP receiver, resource/attributes/batch processors và debug exporter. Cần kiểm tra schema theo đúng phiên bản. attributes processor ở đây xóa trường test.secret trong spans/log records; metric fixture không chứa trường này.

Đối với pipeline test, chỉ bind receiver vào loopback. Không dùng cấu hình debug exporter chi tiết làm pipeline production nếu chưa đánh giá dữ liệu và log volume.

## 7. Validate cấu hình trước khi chạy

Dùng binary tương ứng với distribution đã cài:

~~~bash
otelcol validate --config=collector-test.yaml
~~~

Nếu dùng Contrib distribution, tên binary có thể là otelcol-contrib:

~~~bash
otelcol-contrib validate --config=collector-test.yaml
~~~

Sau khi validate thành công, khởi chạy Collector:

~~~bash
otelcol --config=collector-test.yaml
~~~

Lệnh validate kiểm tra cấu hình và khả năng khởi tạo component theo binary hiện tại. Nó không kiểm tra payload fixture, kết nối backend bên ngoài hoặc nội dung cuối cùng được export.

Nếu component không tồn tại trong distribution, validate sẽ báo lỗi không thể tạo component. Điều này thường xảy ra khi dùng core distribution với component chỉ có trong Contrib.

## 8. Gửi fixture qua OTLP/HTTP

OTLP/HTTP dùng POST với các path mặc định:

- Traces: /v1/traces
- Metrics: /v1/metrics
- Logs: /v1/logs

Gửi ba fixture đã lưu thành các file traces.json, metrics.json và logs.json:

~~~bash
curl -i -X POST http://127.0.0.1:4318/v1/traces \
  -H "Content-Type: application/json" \
  --data-binary @traces.json

curl -i -X POST http://127.0.0.1:4318/v1/metrics \
  -H "Content-Type: application/json" \
  --data-binary @metrics.json

curl -i -X POST http://127.0.0.1:4318/v1/logs \
  -H "Content-Type: application/json" \
  --data-binary @logs.json
~~~

Collector receiver OTLP/HTTP mặc định dùng port 4318 nếu endpoint không được thay đổi. Nếu gửi thành công toàn bộ request, receiver trả HTTP 200. Nếu response có partial_success, cần kiểm tra số records bị từ chối thay vì chỉ nhìn status code.

OTLP JSON là JSON mapping của protobuf, không phải JSON tùy ý. Enum dùng số nguyên, timestamp 64-bit thường dùng chuỗi thập phân và field names dùng lowerCamelCase. Khi fixture bị từ chối, kiểm tra schema và kiểu dữ liệu trước khi nghi ngờ processor.

## 9. Assertion đầu ra cần kiểm tra điều gì?

Với trace fixture:

- Có đúng trace ID và span ID đã gửi.
- Span name là POST /orders.
- Span kind là SERVER.
- Resource có service.name=checkout-api.
- Processor đã thêm deployment.environment.name=test.
- test.secret không còn sau attributes processor.
- Status và timestamps giữ nguyên.

Với metric fixture:

- Có metric checkout.requests.
- Unit là {request}.
- Sum có cumulative temporality và monotonic flag.
- Datapoint có giá trị 3.
- Attribute http.route=/orders còn nguyên.
- Resource có deployment.environment.name=test.

Với log fixture:

- Body là checkout completed.
- Severity number/text được giữ.
- event.name=checkout.completed còn nguyên.
- Trace ID/span ID khớp với trace fixture.
- Resource attribute được thêm đúng.

Không chỉ xác nhận số lượng records. Một pipeline có thể export đúng số lượng nhưng làm mất resource, đổi type, xóa nhầm attribute hoặc làm sai trace context.

## 10. Dùng debug exporter và giới hạn của nó

Debug exporter hiển thị telemetry mà Collector gửi đến exporter. Nó hữu ích để:

- Xem dữ liệu sau receiver và processors.
- Xác nhận attributes đã được thêm hoặc xóa.
- Kiểm tra span names, IDs, metric points và log bodies.
- Phân biệt dữ liệu đầu vào với dữ liệu sau biến đổi.

Tuy nhiên, debug exporter chỉ chứng minh dữ liệu đã đến nhánh exporter debug. Nó không chứng minh một OTLP exporter khác đã gửi dữ liệu đến backend, backend đã lưu bền vững hoặc dữ liệu có thể truy vấn.

Nếu cần xác nhận export end-to-end, cấu hình một mock OTLP backend làm đích exporter. Mock backend cần nhận request, giải mã payload và lưu bản ghi để test assertions. Có thể chạy mock server trong test process hoặc container riêng.

## 11. Kiểm thử tích hợp với mock backend

Một test tích hợp có thể thực hiện theo trình tự:

1. Khởi động mock OTLP backend trên port ngẫu nhiên.
2. Sinh Collector config với OTLP receiver và OTLP exporter trỏ đến mock backend.
3. Khởi động Collector process bằng đúng binary của distribution.
4. Gửi fixture cố định đến OTLP receiver.
5. Chờ đến khi mock backend nhận đủ records hoặc timeout.
6. Giải mã request và chuẩn hóa dữ liệu.
7. So sánh với expected output.
8. Dừng Collector và mock backend, giải phóng port.

Mock backend cần kiểm tra:

- Signal đúng endpoint /v1/traces, /v1/metrics, /v1/logs.
- Resource và scope đúng.
- Số lượng record đúng.
- Attributes sau processor đúng.
- Không có dữ liệu đã được yêu cầu xóa.
- Retry có thể tạo nhiều request cho cùng batch; assertion cần phân biệt request count với logical records.

Nếu test dùng mock backend HTTP, hãy kiểm tra OTLP/HTTP response theo đúng protobuf JSON/binary semantics. Nếu dùng gRPC, mock server cần implement đúng OTLP service.

## 12. Golden tests và chuẩn hóa kết quả

Golden test so sánh kết quả thực tế với một expected fixture đã lưu. Nó phù hợp để kiểm tra các biến đổi có semantics ổn định.

Trước khi so sánh:

- Sắp xếp attributes theo key nếu thứ tự không có ý nghĩa.
- Chuẩn hóa resource/scope groups khi thứ tự không được bảo đảm.
- Giữ nguyên trace ID, span ID và metric value để bắt lỗi thực sự.
- Loại hoặc thay thế timestamp chỉ khi processor có chủ đích tạo timestamp mới.
- Không bỏ qua toàn bộ attributes hoặc status vì như vậy test có thể không phát hiện regression.
- Không so sánh raw debug log text nếu format có thể thay đổi theo phiên bản.

Golden output nên lưu dưới dạng OTLP fixture hoặc cấu trúc dữ liệu đã giải mã, không phụ thuộc khoảng trắng và thứ tự map trong log text.

Nếu test có processor sinh giá trị động như timestamp hiện tại, random ID hoặc resource detection từ host, hãy inject giá trị cố định hoặc chuẩn hóa đúng trường động. Không chuẩn hóa quá rộng để che mất sai khác quan trọng.

## 13. Phân biệt telemetrygen với fixture cố định

telemetrygen là công cụ tạo telemetry tổng hợp để kiểm tra Collector nhận dữ liệu và tạo tải. Ví dụ gửi một số traces đến OTLP/gRPC:

~~~bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --traces 3
~~~

Các tùy chọn có thể thay đổi theo phiên bản telemetrygen; kiểm tra telemetrygen traces --help trước khi dùng trong script CI.

telemetrygen phù hợp cho:

- Smoke test sau khi khởi động Collector.
- Kiểm tra endpoint OTLP có nhận traffic.
- Tạo nhiều spans/metrics/log records cho thử nghiệm throughput.
- Thử nghiệm tải ngắn hoặc kéo dài.

Fixture OTLP cố định phù hợp hơn cho:

- Golden assertions.
- Kiểm tra chính xác trace ID/span ID.
- Xác minh processor thêm/xóa attribute.
- Kiểm tra metric value, temporality và log correlation.
- Reproduce bug với dữ liệu cụ thể.

Không giả định telemetrygen tạo cùng ID hoặc cùng nội dung ở mọi lần chạy. Nếu cần so sánh chính xác, dùng fixture cố định; nếu cần volume, dùng generator.

## 14. Kiểm thử filter và transform

Giả sử pipeline phải xóa attribute test.secret và thêm deployment.environment.name=test.

Các assertion:

| Đầu vào | Kết quả mong đợi |
|---|---|
| Span có test.secret | Attribute bị xóa |
| Span có http.route | Attribute được giữ |
| Resource chưa có environment | Thêm deployment.environment.name=test |
| Resource đã có environment=staging | upsert thay bằng test |
| Log body | Giữ nguyên nếu processor không xử lý body |

Kiểm tra cả trường hợp dương và âm. Ví dụ, test chỉ xác nhận test.secret biến mất có thể bỏ sót việc processor vô tình xóa luôn http.route.

Với filter processor, tạo ít nhất một record khớp điều kiện và một record không khớp. Assertion cần xác nhận đúng record bị loại, đúng record được giữ và số lượng thay đổi phù hợp.

## 15. Kiểm thử batch và thời gian flush

Batch processor có thể chỉ phát dữ liệu khi đạt ngưỡng hoặc hết timeout. Test cần chờ theo điều kiện có giới hạn thay vì sleep cố định dài.

Ví dụ kịch bản:

- Gửi 3 spans khi send_batch_size là 10.
- Xác nhận dữ liệu chưa nhất thiết xuất hiện ngay.
- Chờ quá timeout cấu hình.
- Xác nhận exporter nhận đủ 3 spans.
- Gửi 10 spans trong một burst khác.
- Xác nhận batch được flush khi đạt ngưỡng.

send_batch_size là ngưỡng kích hoạt flush, không phải giới hạn cứng số records trong batch. Nếu cần kiểm tra giới hạn kích thước batch, cấu hình thêm send_batch_max_size và assertion theo semantics của phiên bản Collector đang dùng.

Không dùng assertion quá nhạy với thời gian scheduler. Dùng polling có timeout tổng thể và cho phép một khoảng dao động hợp lý. Test phải thất bại rõ ràng nếu không có dữ liệu sau deadline.

## 16. Kiểm thử sampling và connector

Sampling làm thay đổi số span đến các bước sau. Khi test:

- Dùng fixture với số trace cố định.
- Đặt sampler và tỷ lệ rõ ràng.
- Nếu cần kết quả chính xác, dùng tỷ lệ 100% hoặc một sampler deterministic phù hợp.
- Với probabilistic sampling, không kỳ vọng một mẫu nhỏ luôn đúng tỷ lệ chính xác.
- Kiểm tra connector nhận spans trước hay sau tail sampling.
- Kiểm tra metric output và sampling metadata nếu connector có hỗ trợ.

Với tail sampling, cần chờ đủ decision window theo cấu hình trước khi assertion. Một test kết thúc quá sớm có thể kiểm tra trước khi sampler phát trace đã giữ.

## 17. Kiểm thử lỗi và partial success

Pipeline cần được kiểm tra cả với input lỗi và lỗi downstream:

| Tình huống | Cách tạo | Điều cần xác nhận |
|---|---|---|
| JSON sai schema | Thiếu field bắt buộc hoặc sai kiểu | Receiver trả lỗi phù hợp, không tạo output sai |
| Payload quá lớn | Gửi request vượt body limit test | Receiver từ chối theo giới hạn |
| Partial success | Dùng receiver/test sink có thể từ chối một phần | Rejected count và error message được ghi nhận |
| Exporter unavailable | Dừng mock backend | Retry/queue hoạt động theo cấu hình |
| Exporter phục hồi | Khởi động lại mock backend | Queue drain và records đến đích |
| Queue đầy | Giảm queue capacity trong test | Enqueue failure/refused data quan sát được |
| TLS/credential sai | Dùng certificate hoặc token giả lập không hợp lệ | Export lỗi và không lộ secret trong log |

OTLP có thể trả HTTP 200 cùng partial_success khi chỉ một phần telemetry được chấp nhận. Không coi HTTP 200 đơn thuần là bằng chứng mọi span, datapoint hoặc log record đã được nhận.

## 18. Kiểm thử dữ liệu bị drop và duplicate

Hai loại lỗi thường khó phát hiện:

- **Drop:** record bị loại bởi filter, sampling, queue overflow hoặc lỗi export sau khi hết retry budget.
- **Duplicate:** exporter retry sau timeout nhưng backend có thể đã nhận request trước khi response bị mất.

Để phát hiện:

1. Gán ID ổn định cho fixture.
2. Đếm logical records ở nguồn và sink.
3. Kiểm tra trace ID/span ID hoặc fixture key.
4. Kiểm tra duplicate IDs ở sink.
5. So sánh số record bị filter có chủ đích với số record thực tế.
6. Kiểm tra Collector self-telemetry về refused, failed và dropped data.

Không chỉ so sánh số HTTP requests. Một request có thể chứa nhiều records; retry có thể gửi lại cùng batch; batch processor có thể gộp nhiều nguồn thành một request.

## 19. Test cấu hình theo đúng distribution

Collector Core và Contrib không chứa cùng tập component. Một cấu hình dùng receiver, processor hoặc exporter chỉ có trong Contrib sẽ không chạy với binary Core.

Trong CI:

- Dùng image/binary cùng distribution và version với môi trường triển khai.
- Pin version cụ thể, tránh latest trong golden test.
- Chạy validate bằng binary đó.
- Khởi động Collector thực sự trong integration test.
- Ghi lại version/build info trong test artifact.
- Nếu component custom, dùng binary được build với component đó.

validate giúp phát hiện component không tồn tại, sai schema hoặc pipeline reference không hợp lệ. Test khởi động và gửi fixture mới xác nhận receiver bind được port và pipeline xử lý dữ liệu.

## 20. Collector Testbed cho nhà phát triển Collector

OpenTelemetry Collector Testbed là framework phục vụ end-to-end correctness tests, benchmark, stability tests và stress tests. Nó cung cấp các khái niệm như:

- DataProvider tạo traces/metrics/logs.
- DataSender gửi dữ liệu đến Collector.
- DataReceiver nhận dữ liệu từ Collector.
- OtelcolRunner khởi động và dừng Collector process hoặc instance trong test.
- MockBackend giữ dữ liệu để validator so sánh.

Testbed đặc biệt phù hợp khi phát triển receiver/exporter hoặc thay đổi Collector internals. Nó được thiết kế cho hệ sinh thái Go và cần viết test theo API của phiên bản dependency đang dùng.

Nhóm ứng dụng Java/Spring Boot không nhất thiết phải dùng Testbed. Một Collector process cục bộ cùng fixture OTLP và mock backend thường đủ để kiểm tra cấu hình pipeline được triển khai.

## 21. Tổ chức test suite trong CI

Một pipeline CI có thể chia thành các bước:

~~~text
Commit / Pull Request
        |
        v
1. Lint fixture và YAML
        |
        v
2. Collector validate
        |
        v
3. Start Collector + mock backend
        |
        v
4. Send deterministic OTLP fixtures
        |
        v
5. Wait for output with deadline
        |
        v
6. Normalize and compare golden output
        |
        v
7. Stop services and collect failure logs
        |
        v
      PASS / FAIL
~~~

Tách test nhanh và test dài:

- Pull request: validate, fixture integration tests và một số failure tests ngắn.
- Scheduled CI: throughput, burst, queue recovery và stability tests.
- Trước release: kiểm tra đúng Collector image/version và cấu hình production candidate.

Mỗi test cần có timeout và cleanup để không để lại Collector process, port hoặc container chạy nền sau khi test thất bại.

## 22. Ví dụ test matrix

| Test case | Input | Assertion chính |
|---|---|---|
| Trace happy path | Một server span cố định | ID, name, kind và status giữ nguyên |
| Resource enrichment | Trace/metric/log fixture | Environment attribute được thêm |
| Attribute redaction | Span có test.secret | Secret giả lập bị xóa |
| Metrics correctness | Sum datapoint giá trị 3 | Name, unit, temporality và value đúng |
| Log correlation | Log fixture cùng trace/span ID | IDs được giữ nguyên |
| Filter | Một record khớp và một record không khớp | Chỉ record mong đợi bị loại |
| Batch flush | Dưới ngưỡng và đạt ngưỡng | Output xuất hiện theo timeout/size |
| Export retry | Mock backend tạm dừng | Queue/retry và drain đúng |
| Partial success | Sink từ chối một phần | Rejected count được phát hiện |
| Duplicate check | Mô phỏng response bị mất | Sink phát hiện logical ID lặp |

Một test suite tốt không chỉ có happy path. Cần ít nhất một trường hợp dữ liệu sai, một trường hợp filter/drop và một trường hợp exporter thất bại.

## 23. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| validate thành công nhưng test không nhận dữ liệu | Receiver không bind được port hoặc protocol/path sai | Khởi động Collector và gửi request thực |
| OTLP/HTTP trả 404 | Sai path hoặc receiver chỉ bật gRPC | Dùng /v1/traces, /v1/metrics, /v1/logs và bật HTTP |
| HTTP 200 nhưng thiếu records | Partial success hoặc processor/filter loại dữ liệu | Kiểm tra partial_success và output sau processor |
| Debug exporter có dữ liệu nhưng backend trống | Chỉ test nhánh debug, exporter backend lỗi | Dùng mock backend ở đúng exporter cần kiểm tra |
| Golden test lúc pass lúc fail | Timestamp, ID hoặc thứ tự động | Dùng fixture cố định và normalize trường không ổn định |
| Test không phát hiện mất attribute | Assertion chỉ kiểm tra record count | Kiểm tra cả attributes, resource, status và type |
| Telemetrygen output thay đổi mỗi lần | Generator sinh dữ liệu động | Dùng fixture OTLP cho golden test |
| Batch test timeout ngẫu nhiên | Không chờ flush theo điều kiện hoặc deadline quá ngắn | Poll output với timeout tổng thể phù hợp |
| Test sampling không ổn định | Tỷ lệ xác suất trên tập nhỏ | Dùng fixture deterministic hoặc kiểm tra khoảng thống kê |
| CI chiếm port hoặc treo process | Cleanup không chạy sau lỗi | Dùng port ngẫu nhiên và teardown trong mọi nhánh |
| Chỉ kiểm tra số request | Một request có thể chứa nhiều records hoặc retry | Đếm logical record IDs tại sink |

## 24. Nguyên tắc áp dụng cho Java/Spring Boot

Kiểm thử Collector pipeline nên dùng fixture OTLP nhỏ, có ID và timestamp cố định để kiểm tra chính xác biến đổi của traces, metrics và logs. Dùng otelcol validate để kiểm tra cấu hình, debug exporter để xem dữ liệu sau processor và mock OTLP backend để xác nhận exporter thực sự gửi dữ liệu. telemetrygen hữu ích cho smoke/load test nhưng không thay thế fixture khi cần golden assertions.

Trong CI, pin Collector distribution/version, gửi fixture qua đúng transport, kiểm tra cả record count lẫn nội dung, xử lý partial success, retry, drop và duplicate, đồng thời dọn process/port sau mỗi test. HTTP 200 chỉ xác nhận receiver chấp nhận request theo phản hồi OTLP; cần kiểm tra sink hoặc backend để chứng minh dữ liệu đã đi qua pipeline đến đích.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Configuration and Validation](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector — Quick Start](https://opentelemetry.io/docs/collector/quick-start/)
- [OpenTelemetry Protocol — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OTLP Receiver — HTTP/JSON endpoints](https://go.opentelemetry.io/collector/receiver/otlpreceiver)
- [OpenTelemetry Collector Testbed](https://pkg.go.dev/go.opentelemetry.io/collector/testbed)

## Kết luận

Dữ liệu đầu vào xác định giúp kiểm tra Collector pipeline có thể lặp lại và giải thích được. Hãy dùng fixture OTLP cố định để xác nhận traces, metrics, logs và các biến đổi; dùng otelcol validate cho cấu hình; dùng debug exporter để quan sát đầu ra nội bộ; và dùng mock backend khi cần chứng minh exporter đã gửi dữ liệu đến đích. telemetrygen phù hợp với smoke/load test, còn golden test cần ID, timestamp và giá trị ổn định. Kiểm tra cả partial success, filter, retry, drop và duplicate để bộ test phản ánh đúng hành vi vận hành.
