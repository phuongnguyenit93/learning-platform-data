# Endpoint /v1/traces, định dạng Protobuf và JSON qua HTTP

Jaeger v2 tiếp nhận trace theo OpenTelemetry Protocol (OTLP). Khi ứng dụng chọn OTLP over HTTP, SDK gửi một yêu cầu HTTP POST tới endpoint trace, thường là đường dẫn `/v1/traces` trên cổng OTLP HTTP. Nội dung request có thể được mã hóa bằng Protobuf nhị phân hoặc JSON theo quy tắc ánh xạ JSON của Protocol Buffers. Hai dạng này mang cùng mô hình dữ liệu trace của OpenTelemetry; chúng khác cách biểu diễn trên đường truyền.

Nắm rõ endpoint, content type, cấu trúc body và cách xử lý response giúp kiểm tra ứng dụng có gửi đúng dữ liệu tới Jaeger hay không. Một request tới đúng cổng nhưng sai path, dùng JSON tùy ý thay cho OTLP JSON, hoặc gửi sai content type có thể bị receiver từ chối. Ngược lại, HTTP trả về thành công cũng chưa chắc mọi span đều được chấp nhận: response OTLP có thể báo một phần span bị từ chối. Bài viết trình bày cách gửi trace qua HTTP, cấu hình receiver trong Jaeger v2, chọn Protobuf hay JSON và chẩn đoán lỗi tiếp nhận.

## 1. Endpoint OTLP HTTP cho trace

OTLP HTTP sử dụng phương thức POST. Endpoint mặc định cho tín hiệu trace là:

```text
http://<collector-host>:4318/v1/traces
```

Trong đó:

- `collector-host` là hostname hoặc địa chỉ của Collector nhận telemetry. Đây có thể là Service của Jaeger v2, gateway Collector hoặc Collector đặt gần ứng dụng.
- `4318` là cổng OTLP HTTP thường dùng theo cấu hình mặc định. Deployment có thể thay đổi cổng này.
- `/v1/traces` là đường dẫn dành cho thao tác export trace. Đường dẫn này là một phần của giao thức và phải khớp với endpoint được cấu hình.

OTLP HTTP cũng có các đường dẫn riêng cho metric và log, chẳng hạn `/v1/metrics` và `/v1/logs`. Không gửi trace tới endpoint của metric hoặc log. Nếu dùng reverse proxy, ingress hoặc API gateway, phải bảo đảm proxy chuyển tiếp đúng path, method, header và body tới receiver OTLP.

Một số SDK cho phép khai báo endpoint gốc dùng chung cho nhiều tín hiệu. Khi dùng biến `OTEL_EXPORTER_OTLP_ENDPOINT`, SDK thường nối path tín hiệu tương ứng vào endpoint gốc. Ví dụ endpoint gốc `http://jaeger:4318` được mở rộng thành `http://jaeger:4318/v1/traces` cho trace. Ngược lại, biến endpoint riêng cho trace `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` được dùng như endpoint hoàn chỉnh; cần cung cấp cả path `/v1/traces`. Hãy kiểm tra quy tắc của SDK đang dùng để tránh nối path hai lần hoặc bỏ thiếu path.

## 2. Hai cách mã hóa body: Protobuf và JSON

OTLP HTTP hỗ trợ hai cách biểu diễn payload trace phổ biến:

| Đặc điểm | Protobuf nhị phân | JSON theo Protobuf mapping |
|---|---|---|
| Content-Type | `application/x-protobuf` | `application/json` |
| Body | Dữ liệu nhị phân theo schema OTLP | JSON biểu diễn các message OTLP |
| Kích thước và hiệu suất | Thường gọn và hiệu quả hơn | Thường lớn hơn, dễ quan sát bằng công cụ văn bản |
| Debug thủ công | Khó đọc trực tiếp | Dễ kiểm tra cấu trúc và giá trị |
| Tương thích | Cần client tạo đúng protobuf OTLP | Cần tuân thủ đúng Protobuf JSON mapping |

### Protobuf nhị phân

Đây là lựa chọn phổ biến cho SDK trong môi trường production. Client serialize message OTLP ExportTraceServiceRequest thành protobuf nhị phân và gửi trong body. Header Content-Type phải là `application/x-protobuf`. Không thể gửi một tài liệu JSON với header này và mong receiver tự chuyển đổi.

Protobuf định nghĩa cấu trúc dữ liệu rõ ràng, giảm chi phí biểu diễn tên trường và kiểu dữ liệu so với JSON. SDK OpenTelemetry thường tự đảm nhiệm việc tạo message, serialize, batch và export; người vận hành hiếm khi phải tự tạo payload protobuf bằng tay.

### JSON theo Protobuf mapping

JSON của OTLP không phải một định dạng JSON trace tùy ý. Nó phải tuân thủ cách ánh xạ JSON chuẩn của Protocol Buffers cho các message OTLP. Tên field dùng dạng lowerCamelCase, enum dùng tên enum theo schema, bytes được biểu diễn bằng Base64, và các trường số nguyên 64-bit được biểu diễn dưới dạng chuỗi trong JSON mapping.

Ví dụ, field protobuf `trace_id` xuất hiện dưới tên `traceId` trong JSON. Giá trị trace ID là bytes nên được biểu diễn Base64; nó không phải chuỗi hex W3C Trace Context được chép nguyên vào JSON. Tương tự, `start_time_unix_nano` xuất hiện dưới dạng `startTimeUnixNano` và giá trị int64 được biểu diễn thành chuỗi.

JSON hữu ích khi kiểm tra receiver bằng curl hoặc một HTTP client, nhưng phải bảo đảm cấu trúc chính xác. Một JSON chứa các trường tự đặt như `traceId`, `spanId` và `serviceName` ở cấp tùy ý không phải payload OTLP hợp lệ.

## 3. Cấu trúc dữ liệu trace trong OTLP

Một request export trace thường chứa danh sách `resourceSpans`. Mỗi phần tử đại diện cho telemetry của một Resource và có thể chứa nhiều `scopeSpans`. Mỗi scope gắn với thư viện hoặc phạm vi instrumentation; bên trong là danh sách `spans`.

Cấu trúc khái quát:

```text
ExportTraceServiceRequest
└── resourceSpans[]
    ├── resource
    │   └── attributes[]
    └── scopeSpans[]
        ├── scope
        └── spans[]
            ├── traceId
            ├── spanId
            ├── parentSpanId
            ├── name
            ├── kind
            ├── startTimeUnixNano
            ├── endTimeUnixNano
            ├── attributes[]
            ├── events[]
            ├── links[]
            └── status
```

Các thành phần quan trọng:

- **Resource:** mô tả dịch vụ hoặc instance phát telemetry, ví dụ `service.name`, `service.version` và `deployment.environment.name`.
- **Instrumentation scope:** nhận diện thư viện instrumentation, thường có tên và phiên bản.
- **traceId:** định danh trace, dùng để nối các span thuộc cùng một hành trình.
- **spanId:** định danh span trong trace; `parentSpanId` chỉ ra span cha nếu có.
- **name và kind:** mô tả thao tác và vai trò của span, ví dụ server hoặc client.
- **startTimeUnixNano và endTimeUnixNano:** thời điểm bắt đầu và kết thúc, tính theo nanosecond Unix time.
- **attributes:** các cặp khóa-giá trị có kiểu dữ liệu, mô tả thao tác.
- **events và links:** ghi nhận mốc sự kiện hoặc quan hệ liên kết với span khác.
- **status:** thể hiện kết quả của thao tác theo mô hình trạng thái OpenTelemetry.

Receiver không chỉ nhận một danh sách tag. Nó nhận cấu trúc trace có quan hệ, metadata Resource, scope, thời gian, event, link và trạng thái. Nếu client tự dựng JSON, cần giữ đúng các lớp cấu trúc này để Jaeger có thể diễn giải trace.

## 4. Ví dụ OTLP JSON gửi tới /v1/traces

Ví dụ sau là một payload JSON rút gọn theo Protobuf JSON mapping. Nó mô tả một span server của dịch vụ checkout, nhận request GET tới route health:

```json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout" }
          },
          {
            "key": "deployment.environment.name",
            "value": { "stringValue": "production" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": {
            "name": "checkout-instrumentation",
            "version": "1.0.0"
          },
          "spans": [
            {
              "traceId": "AAAAAAAAAAAAAAAAAAAAAQ==",
              "spanId": "AAAAAAAAAAI=",
              "name": "GET /health",
              "kind": "SPAN_KIND_SERVER",
              "startTimeUnixNano": "1730000000000000000",
              "endTimeUnixNano": "1730000000012000000",
              "attributes": [
                {
                  "key": "http.request.method",
                  "value": { "stringValue": "GET" }
                },
                {
                  "key": "http.route",
                  "value": { "stringValue": "/health" }
                },
                {
                  "key": "http.response.status_code",
                  "value": { "intValue": "200" }
                }
              ],
              "status": {
                "code": "STATUS_CODE_OK"
              }
            }
          ]
        }
      ]
    }
  ]
}
```

Các ID Base64 trong ví dụ chỉ là giá trị minh họa để thể hiện cách mã hóa bytes. Khi tạo trace thực, SDK phải sinh trace ID và span ID hợp lệ, bảo đảm trace ID có 16 bytes và span ID có 8 bytes. Thời gian bắt đầu phải nhỏ hơn hoặc bằng thời gian kết thúc. Các trường int64 như timestamp và `intValue` được biểu diễn thành chuỗi theo Protobuf JSON mapping.

Có thể lưu body trên thành file `trace.json` rồi gửi bằng curl:

```bash
curl -i \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace.json
```

Lệnh này chỉ dùng khi receiver OTLP HTTP đang lắng nghe trên localhost:4318 và chấp nhận JSON. Nếu Collector yêu cầu TLS hoặc xác thực, cần bổ sung cấu hình client tương ứng. Trong production, nên dùng SDK để tạo trace thay vì tự sinh ID và timestamp thủ công.

## 5. Gửi Protobuf nhị phân qua HTTP

Khi đã có payload OTLP Protobuf được serialize trong file `trace.pb`, có thể gửi bằng HTTP POST với content type tương ứng:

```bash
curl -i \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/x-protobuf" \
  --data-binary @trace.pb
```

Tùy chọn `--data-binary` giúp curl gửi nguyên bytes của file, phù hợp với payload nhị phân. Không dùng tùy chọn hoặc công cụ làm biến đổi body theo kiểu form URL encoded. File phải chứa một message OTLP ExportTraceServiceRequest đã serialize; một file protobuf bất kỳ không đủ để receiver hiểu là trace.

Với ứng dụng, SDK OpenTelemetry thường đảm nhiệm các chi tiết này. Ví dụ cấu hình exporter HTTP/Protobuf bằng biến môi trường:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4318
```

SDK sẽ tạo endpoint trace từ endpoint gốc theo quy tắc OTLP exporter. Nếu muốn đặt endpoint riêng cho trace, có thể dùng:

```bash
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4318/v1/traces
```

Biến signal-specific endpoint chứa URL đầy đủ của trace endpoint. Không thêm `/v1/traces` lần thứ hai nếu SDK dùng trực tiếp giá trị này. Các biến môi trường phải được SDK và phiên bản exporter cụ thể hỗ trợ; kiểm tra log khởi tạo exporter nếu endpoint hoặc protocol không được nhận diện.

## 6. Cấu hình OTLP HTTP receiver trong Jaeger v2

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Để nhận trace qua OTLP HTTP, cấu hình receiver OTLP với protocol HTTP và nối receiver vào traces pipeline. Ví dụ phần cấu hình liên quan:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      # Các processor và exporter được cấu hình theo backend đang dùng.
```

Đây là trích đoạn thể hiện receiver và pipeline; một cấu hình Jaeger v2 hoàn chỉnh còn cần các thành phần xử lý, exporter và storage phù hợp với deployment. Nếu dùng cấu hình mặc định của bản Jaeger v2, hãy xác nhận OTLP HTTP receiver đã được bật và endpoint đang lắng nghe trên cổng nào. Một receiver chỉ bind vào `127.0.0.1` sẽ không nhận được request từ pod khác qua Service Kubernetes; trong môi trường cần nhận kết nối mạng, endpoint thường phải bind vào interface phù hợp, chẳng hạn `0.0.0.0`.

Trên Kubernetes, Service phải expose đúng port và targetPort tương ứng với receiver. Ví dụ, nếu container lắng nghe 4318 nhưng Service chuyển tới 4317, client HTTP sẽ không thể gửi tới receiver mong muốn. Đồng thời, NetworkPolicy, service mesh và ingress cần cho phép POST tới path `/v1/traces`. Nếu proxy rewrite path, hãy kiểm tra path thực tế tới Collector.

OTLP HTTP và OTLP gRPC là hai transport khác nhau. HTTP thường dùng cổng 4318 và path `/v1/traces`; gRPC thường dùng cổng 4317 với service RPC OTLP. Không gửi HTTP POST tới cổng gRPC hoặc dùng endpoint gRPC cho HTTP exporter. Cấu hình receiver có thể bật cả hai protocol nếu image và deployment hỗ trợ.

## 7. Header, nén và response của OTLP HTTP

Một request OTLP HTTP cần có các thành phần chính:

| Thành phần | Giá trị hoặc quy tắc |
|---|---|
| Method | `POST` |
| Path | `/v1/traces` |
| Content-Type Protobuf | `application/x-protobuf` |
| Content-Type JSON | `application/json` |
| Body | ExportTraceServiceRequest theo Protobuf hoặc Protobuf JSON mapping |
| Content-Encoding | Có thể dùng `gzip` nếu client và receiver hỗ trợ |
| TLS/authentication | Theo cấu hình endpoint hoặc proxy bảo vệ receiver |

Nếu nén gzip, client gửi header `Content-Encoding: gzip` và body chứa dữ liệu đã nén. Receiver phải hỗ trợ giải nén. Không tự thêm header gzip nếu body chưa được nén; điều này làm receiver không thể parse payload.

Khi nhận thành công, OTLP HTTP trả về mã HTTP thành công và một response theo schema ExportTraceServiceResponse. Với JSON, response dùng Protobuf JSON mapping; với Protobuf, response là message protobuf. Response có thể rỗng về mặt ngữ nghĩa nếu không có thông tin bổ sung.

Một response có thể chứa `partialSuccess`. Trường này cho biết một phần span đã bị từ chối dù request được xử lý. Ví dụ, receiver có thể chấp nhận phần lớn batch nhưng từ chối một số span vì vượt giới hạn hoặc dữ liệu không hợp lệ. Client cần kiểm tra số lượng span bị từ chối và thông báo lỗi đi kèm; không được xem mọi HTTP 200 là toàn bộ span đều đã được lưu.

Với partial success, server báo số span bị từ chối trong response và có thể cung cấp thông điệp giải thích. Theo quy tắc OTLP, client không nên retry toàn bộ request chỉ vì partial success, bởi việc gửi lại có thể tạo bản sao của những span đã được chấp nhận. Cần điều tra nguyên nhân từ chối và sửa dữ liệu hoặc cấu hình ở nguồn.

Các lỗi HTTP tạm thời có thể yêu cầu retry theo quy tắc của OTLP exporter; một số response có thể cung cấp header `Retry-After`. Client nên dùng exporter SDK có xử lý retry/backoff phù hợp. Không retry vô hạn hoặc retry tất cả lỗi 4xx, vì lỗi path, content type, xác thực hoặc payload sai thường cần sửa cấu hình trước khi gửi lại.

## 8. Lựa chọn Protobuf hay JSON

Với ứng dụng production, HTTP/Protobuf thường là lựa chọn phù hợp vì payload nhỏ và SDK hỗ trợ export tự động. JSON có ích khi kiểm tra thủ công, tích hợp một hệ thống chỉ có khả năng gửi HTTP JSON hoặc cần quan sát payload trong quá trình debug.

| Tình huống | Lựa chọn nên cân nhắc |
|---|---|
| Ứng dụng dùng OpenTelemetry SDK thông thường | HTTP/Protobuf |
| Cần gửi thử payload từ curl hoặc kiểm tra cấu trúc request | HTTP/JSON |
| Lưu lượng lớn, muốn giảm kích thước body | HTTP/Protobuf và cân nhắc gzip nếu được hỗ trợ |
| Tích hợp hệ thống tự xây dựng | Chọn định dạng mà client serialize đúng OTLP schema |
| Cần debug bằng công cụ văn bản | HTTP/JSON, nhưng phải tuân thủ Protobuf JSON mapping |

Không nên chọn JSON chỉ vì dễ đọc rồi tự định nghĩa schema riêng. Tính tương thích phụ thuộc cấu trúc OTLP, kiểu dữ liệu và quy tắc ánh xạ. Cũng không nên tự chuyển protobuf thành JSON bằng cách đổi tên field thủ công; dùng thư viện protobuf hoặc exporter OpenTelemetry để tránh sai enum, bytes và int64.

## 9. Chẩn đoán lỗi endpoint và payload

Khi trace không tới Jaeger, hãy kiểm tra theo lớp từ kết nối tới nội dung:

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Connection refused hoặc timeout | Sai host/port, receiver chưa chạy, Service hoặc NetworkPolicy chặn | Kiểm tra endpoint, pod/Service, port, endpoint bind và network |
| HTTP 404 | Sai path hoặc proxy rewrite không đúng | Xác nhận request dùng POST `/v1/traces` |
| HTTP 405 | Dùng sai method | OTLP HTTP export trace cần POST |
| HTTP 400 hoặc lỗi parse | JSON không theo Protobuf mapping, protobuf sai schema hoặc body bị biến đổi | Kiểm tra Content-Type, cấu trúc body, Base64 bytes và kiểu int64 |
| HTTP 415 | Content-Type không được receiver hỗ trợ hoặc header sai | Dùng `application/x-protobuf` hoặc `application/json` tương ứng body |
| HTTP 401/403 | Thiếu hoặc sai thông tin xác thực, proxy từ chối | Kiểm tra token, mTLS, policy và log gateway |
| HTTP 200 nhưng thiếu span | Partial success, processor filter, sampling hoặc giới hạn dữ liệu | Đọc response body và metric/log Collector |
| Trace tới Collector nhưng không xuất hiện trong UI | Exporter/storage lỗi, sai pipeline hoặc truy vấn sai | Kiểm tra exporter, backend, thời gian và service filter |

Một quy trình kiểm tra thực tế:

1. Xác nhận ứng dụng đang dùng `http/protobuf` hay `http/json`.
2. Xác nhận URL cuối cùng, bao gồm host, port và path `/v1/traces`.
3. Kiểm tra method POST và Content-Type khớp với cách mã hóa body.
4. Nếu dùng JSON, kiểm tra `resourceSpans`, `scopeSpans`, `spans`, enum, Base64 ID và các trường int64.
5. Kiểm tra HTTP status cùng response body, đặc biệt là `partialSuccess`.
6. Đối chiếu metric receiver, processor và exporter để biết span bị từ chối, lọc hay lỗi khi ghi.
7. Nếu Collector báo export thành công, kiểm tra storage và truy vấn Jaeger UI theo service, thời gian và trace ID.

Khi debug, nên gửi một batch nhỏ gồm một trace và dùng một trace ID đã biết. Cách này giúp xác định chính xác request nào được nhận, tránh nhầm lẫn với sampling hoặc batch lớn. Sau khi request thử nghiệm hoạt động, chuyển lại SDK exporter và kiểm tra luồng thực tế từ ứng dụng.

## 10. Bảo mật và vận hành endpoint nhận trace

OTLP HTTP chứa dữ liệu vận hành có thể tiết lộ tên dịch vụ, route, lỗi, định danh và thông tin nghiệp vụ. Không nên mở cổng 4318 công khai nếu không có lớp kiểm soát. Trong Kubernetes, giới hạn nguồn bằng NetworkPolicy hoặc cơ chế mạng tương ứng; ở ranh giới mạng, dùng TLS hoặc mTLS và xác thực client nếu cần.

Không coi các thuộc tính Resource do client gửi là danh tính đã xác minh. Nếu gateway dùng `service.name`, environment hoặc tenant để định tuyến hay phân quyền, cần xác thực nguồn gửi trước rồi mới tin cậy metadata. Dùng proxy hoặc Collector processor để loại bỏ token, cookie, dữ liệu cá nhân và thông tin nhạy cảm trước khi lưu trace.

Theo dõi các chỉ số của receiver và pipeline như số request nhận, số span nhận, request lỗi, span bị từ chối, queue, retry, export latency và số span drop. Cảnh báo khi tỷ lệ lỗi tăng, queue kéo dài hoặc số span bị từ chối khác không. Khi có nhiều Collector, xác định rõ metric thuộc tầng nào để phân biệt lỗi ở receiver biên, gateway hay Jaeger v2 backend.

Khi ứng dụng gửi OTLP HTTP đúng path `/v1/traces`, dùng Content-Type tương ứng với Protobuf hoặc Protobuf JSON mapping và nhận được response không báo span bị từ chối, dữ liệu đã đi qua bước tiếp nhận. Để xác nhận trace thực sự dùng được, tiếp tục kiểm tra processor, exporter, storage và Jaeger Query. Kiểm soát cả request lẫn response giúp phân biệt lỗi giao thức, lỗi dữ liệu và lỗi ở các tầng phía sau.
