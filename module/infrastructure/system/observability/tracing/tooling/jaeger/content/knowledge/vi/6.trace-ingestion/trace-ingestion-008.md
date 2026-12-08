# Tiếp nhận định dạng Zipkin trong môi trường cần tương thích

Jaeger v2 ưu tiên tiếp nhận trace theo OpenTelemetry Protocol (OTLP), nhưng một số hệ thống cũ vẫn gửi dữ liệu theo định dạng Zipkin. Trong môi trường chuyển đổi từng phần, Jaeger có thể nhận trace Zipkin thông qua `zipkin` receiver của OpenTelemetry Collector nếu receiver này được đóng gói trong bản Jaeger đang chạy. Receiver tiếp nhận payload Zipkin qua HTTP, chuyển đổi span sang mô hình OpenTelemetry và đưa vào pipeline traces để xử lý, lưu trữ và truy vấn bằng Jaeger.

Khả năng tương thích này giúp giữ các ứng dụng Zipkin hiện có trong quá trình chuyển đổi backend. Tuy nhiên, cần phân biệt **tiếp nhận payload Zipkin** với **tương thích toàn bộ API của Zipkin**. Receiver chủ yếu cung cấp điểm ghi span; nó không mặc nhiên biến Jaeger thành Zipkin server với đầy đủ API truy vấn, giao diện, hành vi lưu trữ hoặc mọi phiên bản giao thức cũ. Jaeger Query và Jaeger UI vẫn là các thành phần dùng để tìm kiếm, xem trace sau khi dữ liệu đã được lưu.

## 1. Luồng tiếp nhận Zipkin trong Jaeger v2

Một ứng dụng Zipkin instrumented gửi span đến HTTP endpoint của Zipkin receiver. Receiver chuyển dữ liệu sang mô hình span của OpenTelemetry rồi đẩy vào pipeline traces. Từ đó, các processor và exporter hoạt động giống như với trace nhận qua OTLP.

```text
Ứng dụng Zipkin
  Zipkin v2 JSON
       |
       | HTTP POST /api/v2/spans
       v
Jaeger v2 - Zipkin receiver
       |
       v
OpenTelemetry spans
       |
       v
Traces pipeline
  processors -> Jaeger storage exporter
       |
       v
Trace storage backend
       |
       v
Jaeger Query -> Jaeger UI
```

Receiver Zipkin thường lắng nghe cổng `9411`. Endpoint nhận span theo API Zipkin v2 là `POST /api/v2/spans`. Cổng và địa chỉ bind có thể được thay đổi trong cấu hình; khi chạy Docker hoặc Kubernetes, ứng dụng cần truy cập đúng host/Service và cổng được expose.

Các bước xử lý quan trọng:

1. Ứng dụng tạo span theo mô hình Zipkin và gửi payload đến receiver.
2. Receiver kiểm tra, giải mã payload và chuyển span sang mô hình OpenTelemetry.
3. Pipeline traces áp dụng processor được khai báo, ví dụ memory limiter, filter hoặc batch.
4. Jaeger storage exporter ghi span vào backend đã cấu hình.
5. Jaeger Query đọc backend đó để Jaeger UI tìm và hiển thị trace.

Nếu receiver nhận được payload nhưng pipeline không tham chiếu `zipkin`, dữ liệu không đi vào đường xử lý mong muốn. Nếu exporter ghi vào backend khác với backend Query đọc, trace có thể đã được tiếp nhận nhưng không xuất hiện trong UI.

## 2. Bật Zipkin receiver trong cấu hình Jaeger v2

Khai báo receiver dưới khóa `receivers`, sau đó thêm ID của nó vào danh sách receiver của pipeline traces. Ví dụ:

```yaml
receivers:
  zipkin:
    endpoint: 0.0.0.0:9411
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp, zipkin]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

Đoạn YAML minh họa cách nối receiver Zipkin và OTLP vào cùng pipeline traces. `jaeger_storage_exporter` cần được khai báo và cấu hình với backend Jaeger tương ứng trong file hoàn chỉnh. Các component `zipkin`, `memory_limiter` và `batch` phải có trong distribution Jaeger v2 đang dùng. Không phải mọi binary hoặc image tùy biến đều chứa cùng tập receiver; nếu Jaeger báo không nhận diện component `zipkin`, hãy kiểm tra thành phần được build kèm và tài liệu đúng phiên bản.

Có thể chạy đồng thời OTLP và Zipkin receiver để tiếp nhận ứng dụng mới và cũ. Cả hai receiver đưa span vào pipeline traces, do đó dùng chung processor, exporter và storage. Điều này không yêu cầu ứng dụng phải thay đổi ngay, nhưng cần thống nhất quy ước service name, attributes, sampling và trace context để kết quả có thể phân tích cùng nhau.

### Cổng và địa chỉ mạng

| Thành phần | Endpoint thường dùng | Vai trò |
|---|---|---|
| Zipkin receiver | `0.0.0.0:9411` | Nhận Zipkin v2 qua HTTP |
| OTLP/gRPC receiver | `0.0.0.0:4317` | Nhận trace OTLP qua gRPC |
| OTLP/HTTP receiver | `0.0.0.0:4318` | Nhận trace OTLP qua HTTP |
| Jaeger Query/UI | Thường là cổng `16686` | Tìm kiếm và xem trace đã lưu |

Địa chỉ bind `0.0.0.0` cho phép receiver lắng nghe trên các interface của tiến trình. Trong production, hãy giới hạn nguồn truy cập bằng mạng nội bộ, firewall, NetworkPolicy hoặc cơ chế bảo vệ phù hợp. Nếu receiver hỗ trợ TLS trong phiên bản đang triển khai, cấu hình TLS theo schema của receiver; nếu không, đặt endpoint phía sau proxy hoặc gateway có bảo vệ và không expose HTTP không mã hóa ra mạng không tin cậy.

## 3. Zipkin v2 HTTP payload và các trường span

Zipkin v2 gửi một danh sách span dưới dạng JSON đến `/api/v2/spans`. Một span thường chứa các trường:

| Trường Zipkin | Ý nghĩa |
|---|---|
| `traceId` | Định danh trace; có thể biểu diễn ID 64-bit hoặc 128-bit bằng chuỗi hex |
| `id` | Định danh span, thường là 64-bit dưới dạng 16 ký tự hex |
| `parentId` | ID span cha nếu span có quan hệ cha–con |
| `name` | Tên thao tác của span |
| `timestamp` | Thời điểm bắt đầu, tính bằng microsecond Unix epoch |
| `duration` | Thời lượng span, tính bằng microsecond |
| `kind` | Vai trò span như `CLIENT`, `SERVER`, `PRODUCER` hoặc `CONSUMER` |
| `localEndpoint` | Endpoint cục bộ, thường chứa `serviceName` và thông tin địa chỉ |
| `remoteEndpoint` | Endpoint phía bên kia của lời gọi, nếu có |
| `tags` | Thuộc tính dạng key/value mô tả span |
| `annotations` | Sự kiện gắn với thời điểm cụ thể trong span |
| `debug` / `shared` | Cờ điều khiển hoặc ngữ nghĩa tương thích Zipkin trong một số trường hợp |

Ví dụ một payload Zipkin v2 đơn giản:

```json
[
  {
    "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
    "id": "00f067aa0ba902b7",
    "name": "GET /orders",
    "timestamp": 1710000000000000,
    "duration": 12000,
    "kind": "SERVER",
    "localEndpoint": {
      "serviceName": "checkout",
      "ipv4": "10.0.0.12",
      "port": 8080
    },
    "tags": {
      "http.method": "GET",
      "http.route": "/orders",
      "http.status_code": "200"
    }
  }
]
```

Trong ví dụ, `timestamp` là microsecond Unix epoch, còn `duration` là microsecond. Không chuyển các giá trị này sang millisecond khi tạo payload. Trace ID và span ID phải có định dạng hex hợp lệ; `parentId` có thể bỏ qua đối với span gốc.

Gửi payload bằng curl:

```bash
curl -i -X POST http://localhost:9411/api/v2/spans \
  -H 'Content-Type: application/json' \
  --data-binary @zipkin-spans.json
```

Trong ví dụ, `zipkin-spans.json` chứa mảng JSON ở trên. Phản hồi thành công từ endpoint cho biết receiver đã chấp nhận yêu cầu theo giao thức; vẫn cần kiểm tra exporter và Jaeger Query để xác nhận trace đã được lưu và có thể tìm thấy.

## 4. Chuyển đổi dữ liệu Zipkin sang mô hình OpenTelemetry

Zipkin receiver là cầu nối định dạng. Nó chuyển các trường Zipkin thành thông tin span/resource tương ứng trong mô hình OpenTelemetry để các processor và exporter phía sau xử lý thống nhất.

Một số ánh xạ khái niệm thường gặp:

| Zipkin | Mô hình OpenTelemetry | Lưu ý |
|---|---|---|
| `traceId` | Trace ID | Giữ vai trò định danh trace |
| `id` | Span ID | Định danh span |
| `parentId` | Parent span ID | Xác định quan hệ cha–con nếu có |
| `name` | Span name | Dùng làm tên operation khi tìm kiếm |
| `timestamp`, `duration` | Start time, end time | Receiver chuyển đơn vị microsecond sang đơn vị thời gian nội bộ tương ứng |
| `kind` | Span kind | Ánh xạ vai trò client/server/producer/consumer |
| `localEndpoint.serviceName` | Thông tin service/resource | Thường là nguồn quan trọng để xác định `service.name`; cần xác minh kết quả trong trace thực tế |
| `tags` | Span attributes | Kiểu dữ liệu và tên attribute có thể được chuẩn hóa tùy receiver |
| `annotations` | Span events | Annotation có timestamp có thể trở thành event trên span |
| `remoteEndpoint` | Thông tin peer/remote | Cách biểu diễn phụ thuộc quy tắc chuyển đổi của receiver và conventions |

Không nên giả định mọi tag Zipkin đều tự động trở thành semantic convention mới của OpenTelemetry. Ví dụ, một ứng dụng có thể gửi `http.status_code` trong khi instrumentation OTLP mới dùng khóa khác. Khi kết hợp dữ liệu từ hai nguồn, hãy mở chi tiết span trong Jaeger để xác minh tên và kiểu attribute thực tế trước khi tạo bộ lọc hoặc dashboard.

### Service name và operation

Trong Zipkin, `localEndpoint.serviceName` thường xác định service tạo ra span. Trường `name` cung cấp tên thao tác. Hãy giữ tên service ổn định giữa các lần triển khai và tránh đưa pod ID, request ID hoặc dữ liệu cá nhân vào các trường này. Nếu Zipkin client không gửi `localEndpoint.serviceName`, receiver có thể không tạo ra tên service hữu ích; kết quả có thể xuất hiện dưới tên mặc định hoặc thiếu phân loại như mong đợi.

Operation nên có cardinality thấp. Ví dụ, dùng `GET /orders/{orderId}` hoặc route mẫu thay vì `GET /orders/928374`. Các ID động nên được đưa vào attribute có kiểm soát nếu thực sự cần điều tra, không gắn vào tên operation.

## 5. Tương thích payload không đồng nghĩa tương thích propagation

Có hai vấn đề độc lập khi kết nối hệ thống Zipkin với Jaeger:

- **Payload ingestion:** ứng dụng gửi dữ liệu span theo Zipkin v2 HTTP API đến Zipkin receiver.
- **Trace context propagation:** các dịch vụ truyền trace ID và span ID qua header trong lời gọi liên dịch vụ để span được nối vào cùng trace.

Receiver xử lý payload không tự cấu hình propagator cho ứng dụng. Hệ thống cũ thường dùng B3 propagation, gồm dạng single-header `b3` hoặc multi-header như `X-B3-TraceId`, `X-B3-SpanId`, `X-B3-Sampled` và `X-B3-Flags`. OpenTelemetry SDK ở các dịch vụ cần được cấu hình hỗ trợ B3 khi giao tiếp với thành phần chỉ hiểu B3; các dịch vụ mới có thể dùng W3C Trace Context nếu toàn bộ đường đi hỗ trợ định dạng đó.

Ví dụ header B3 multi-header minh họa:

```http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
```

Header cần được inject vào request gửi đi và extract ở dịch vụ nhận. Nếu gateway nhận B3 nhưng dịch vụ đích chỉ đọc W3C Trace Context, trace context có thể bị đứt đoạn. Có thể cần cấu hình propagator hỗ trợ cả hai định dạng ở các điểm chuyển tiếp, đồng thời xác định thứ tự ưu tiên rõ ràng khi request chứa nhiều loại header. Tránh tạo trace mới độc lập khi context hợp lệ đã có trong request.

Hãy kiểm tra trace ID ở các span sau khi gửi một request xuyên dịch vụ. Nếu mỗi service tạo một trace ID khác nhau, điều tra propagation và instrumentation trước khi thay đổi receiver Zipkin.

## 6. Sampling và dữ liệu bị thiếu

Zipkin payload có thể chứa thông tin lấy mẫu như `debug` hoặc `shared`, còn ứng dụng instrumented có thể quyết định sampling trước khi gửi span. Jaeger receiver không thể khôi phục span mà ứng dụng đã loại bỏ trước khi gửi. Collector cũng có thể loại span qua filter hoặc sampling processor.

Khi chỉ thấy một phần trace, kiểm tra lần lượt:

1. Ứng dụng có tạo span cho mọi thao tác dự kiến không?
2. Sampling ở ứng dụng có loại trace hoặc span không?
3. Payload Zipkin có chứa các span con và parent ID cần thiết không?
4. Receiver có chấp nhận toàn bộ request và chuyển đổi span không?
5. Processor trong pipeline có filter hoặc sampling span không?
6. Exporter có ghi dữ liệu thành công vào backend không?

Không nên tăng sampling một cách tùy tiện trước khi xác định giới hạn lưu trữ và chi phí. Trong giai đoạn migration, có thể giữ tỷ lệ sampling nhất quán giữa các service hoặc dùng chính sách có chủ đích để bảo toàn trace cần thiết. Nếu dùng tail sampling tại Collector, cần bảo đảm các span cùng trace được định tuyến đến cùng bộ xử lý có trạng thái.

## 7. Chuyển tiếp dần từ Zipkin sang OTLP

Một chiến lược chuyển đổi an toàn là cho phép Jaeger nhận cả Zipkin và OTLP trong một giai đoạn. Các ứng dụng cũ tiếp tục gửi Zipkin v2; ứng dụng mới gửi OTLP. Cả hai luồng đi vào pipeline traces chung và được ghi vào cùng backend.

```text
Ứng dụng cũ -----------------> Zipkin receiver --+
                                                |
                                                v
                                         Traces pipeline
                                                |
Ứng dụng mới ----------------> OTLP receiver ----+
                                                |
                                                v
                                      Jaeger storage exporter
                                                |
                                                v
                                         Trace storage
                                                |
                                                v
                                           Jaeger UI
```

Khi chuyển đổi:

- Chuẩn hóa `service.name`, operation và các thuộc tính quan trọng giữa hai instrumentation stack.
- Chọn quy ước propagation thống nhất hoặc cấu hình tương thích B3/W3C ở các điểm giao tiếp.
- Đảm bảo không gửi cùng một span đồng thời qua Zipkin và OTLP nếu hai đường phát sinh bản sao của cùng telemetry.
- So sánh số span, tỷ lệ lỗi, duration và trace ID trong một khoảng thời gian trước và sau khi chuyển đổi.
- Chuyển từng service sang OTLP, xác minh dữ liệu rồi mới ngừng Zipkin receiver nếu không còn client sử dụng.

Hai receiver cùng đưa dữ liệu vào pipeline không có nghĩa Jaeger tự khử trùng lặp. Nếu một ứng dụng dual-write cùng span đến cả hai endpoint, backend có thể lưu hai bản ghi hoặc hai trace tương tự. Hãy chọn một đường xuất dữ liệu cho từng nguồn trong mỗi giai đoạn migration.

## 8. Giới hạn tương thích cần hiểu rõ

Zipkin receiver trong Jaeger v2 là một đầu vào telemetry. Khi đánh giá khả năng tương thích, cần xác định chính xác điều gì được hỗ trợ:

| Nhu cầu | Điều cần xác minh |
|---|---|
| Gửi Zipkin v2 JSON | Receiver có trong binary và endpoint `/api/v2/spans` đang bật |
| Gửi Zipkin v1 hoặc định dạng cũ | Không giả định được hỗ trợ; kiểm tra tài liệu receiver và phiên bản cụ thể |
| Gửi Zipkin qua Thrift hoặc codec khác | Xác minh codec/transport được receiver hỗ trợ; ví dụ JSON v2 không chứng minh các codec khác hoạt động |
| Dùng API Zipkin để tìm kiếm trace | Receiver ghi dữ liệu không đồng nghĩa Jaeger Query cung cấp đầy đủ Zipkin query API |
| Dùng Zipkin UI | Jaeger UI là giao diện truy vấn riêng; không mặc nhiên thay thế Zipkin UI |
| Dùng B3 propagation | Cấu hình propagator ở SDK/gateway; đây là cấu hình độc lập với receiver |
| Giữ toàn bộ tags/annotations | Kiểm tra span sau chuyển đổi vì một số kiểu dữ liệu hoặc quy ước có thể được ánh xạ khác |

Khả năng hỗ trợ phụ thuộc phiên bản Jaeger v2 và component được đóng gói. Với ứng dụng sử dụng API Zipkin cũ hoặc tính năng đặc thù, cần thử nghiệm bằng payload thực tế trước khi chuyển backend production. Không nên kết luận “tương thích Zipkin hoàn toàn” chỉ vì một request POST v2 JSON được chấp nhận.

## 9. Chẩn đoán khi Zipkin trace không xuất hiện

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Client không kết nối được | Receiver chưa bật, sai cổng hoặc Service chưa expose | Kiểm tra `receivers.zipkin.endpoint`, `service.pipelines.traces.receivers`, cổng 9411 và mạng |
| HTTP trả 404 | Sai đường dẫn hoặc request đi đến Query/UI thay vì receiver | Gửi `POST /api/v2/spans` đến đúng cổng Zipkin receiver |
| HTTP trả lỗi payload | JSON không hợp lệ, kiểu dữ liệu sai hoặc content type không đúng | Kiểm tra mảng span, ID hex, timestamp/duration và `Content-Type: application/json` |
| Receiver không được nhận diện | Binary Jaeger không chứa Zipkin receiver | Kiểm tra distribution và phiên bản Jaeger v2 đang chạy |
| Request được chấp nhận nhưng Search không thấy trace | Pipeline/exporter/storage/query lỗi hoặc Lookback sai | Kiểm tra log exporter, backend ghi/đọc, thời gian và retention |
| Service xuất hiện với tên không mong muốn | `localEndpoint.serviceName` thiếu hoặc không ổn định | Kiểm tra payload và resource/service trong span sau chuyển đổi |
| Trace có các span rời rạc | B3/W3C propagation không đồng nhất hoặc parent ID thiếu | So sánh trace ID, parent ID và header ở từng lời gọi |
| Thiếu tag hoặc annotation | Mapping hoặc processor thay đổi dữ liệu | Mở span, so sánh payload gốc với attributes/events sau chuyển đổi |

Quy trình điều tra nên theo thứ tự:

1. Xác nhận client gửi đúng HTTP method, host, port và `/api/v2/spans`.
2. Đọc phản hồi HTTP và log receiver để biết payload có được chấp nhận không.
3. Kiểm tra receiver Zipkin được nối vào pipeline traces.
4. Kiểm tra processor, sampling và metric accepted/refused nếu được expose.
5. Kiểm tra exporter sent/failed và trạng thái storage.
6. Tìm trong Jaeger UI theo service thực tế, mở rộng Lookback và bỏ bớt filter.
7. Nếu trace có một phần, kiểm tra trace ID, parent ID và B3/W3C propagation giữa các service.

## 10. Bài thực hành tiếp nhận một Zipkin span

Thực hiện trong môi trường local hoặc staging có Jaeger v2 và Zipkin receiver đã được cấu hình:

1. Xác nhận receiver Zipkin lắng nghe trên cổng `9411` và được nối vào pipeline traces.
2. Tạo file `zipkin-spans.json` chứa payload Zipkin v2 hợp lệ ở phần 3.
3. Gửi payload bằng curl đến `http://localhost:9411/api/v2/spans`.
4. Kiểm tra phản hồi HTTP và log Jaeger receiver/exporter.
5. Mở Jaeger UI, tìm service `checkout`, chọn Lookback bao phủ thời điểm gửi payload.
6. Mở trace và xác minh trace ID, span ID, operation `GET /orders`, thời gian và tag HTTP.
7. Thử gửi payload có `parentId` và một span cha tương ứng để quan sát quan hệ cha–con.
8. Nếu có ứng dụng Zipkin nhiều dịch vụ, gửi request xuyên dịch vụ và kiểm tra B3 propagation để xác nhận các span thuộc cùng trace.

Kết quả đạt yêu cầu khi payload Zipkin v2 được receiver chấp nhận, span được chuyển vào pipeline và lưu vào backend, Jaeger UI tìm được trace, đồng thời các trường quan trọng được ánh xạ đủ để phân tích. Nếu kiểm tra propagation, trace ID và quan hệ cha–con giữa các service cũng phải nhất quán.

## Tài liệu tham khảo

- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
- [OpenTelemetry Collector Contrib - Zipkin Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/zipkinreceiver)
- [Zipkin - API v2](https://zipkin.io/zipkin-api/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
