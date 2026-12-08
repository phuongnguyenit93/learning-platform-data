# OTLP/gRPC và OTLP/HTTP trong việc gửi trace vào Jaeger

Ứng dụng chỉ có thể xuất trace đến Jaeger khi exporter dùng đúng giao thức, endpoint và cấu hình bảo mật mà receiver đang lắng nghe. OpenTelemetry Protocol (OTLP) định nghĩa cách gửi telemetry giữa SDK, Collector và backend quan sát. Với trace, hai phương thức truyền được dùng phổ biến là OTLP/gRPC và OTLP/HTTP.

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector và có thể tiếp nhận trace qua OTLP. Hai giao thức cùng mang dữ liệu theo mô hình trace/span của OpenTelemetry, nhưng khác nhau về transport, cổng mặc định, đường dẫn HTTP và cách cấu hình endpoint. Hiểu các khác biệt này giúp chọn đúng exporter cho ứng dụng, cấu hình receiver tương ứng và xác định lỗi nằm ở kết nối, giao thức hay pipeline lưu trữ.

## 1. OTLP là gì?

OTLP là giao thức chuẩn của OpenTelemetry để truyền traces, metrics và logs. Đối với trace, payload chứa resource, instrumentation scope và các span được tạo bởi ứng dụng. Mỗi span có thông tin như trace ID, span ID, tên thao tác, loại span, thời điểm bắt đầu/kết thúc, attributes, events, links và status.

OTLP định nghĩa cấu trúc dữ liệu và hai cách truyền chính:

- **OTLP/gRPC** sử dụng gRPC trên HTTP/2 và thông điệp Protocol Buffers. SDK serialize dữ liệu thành protobuf rồi gọi TraceService Export.
- **OTLP/HTTP** sử dụng HTTP POST với payload OTLP, phổ biến nhất là protobuf nhị phân; định dạng JSON theo mapping protobuf cũng được hỗ trợ khi exporter và receiver cho phép.

Hai phương thức không thay đổi ý nghĩa trace. Một span được gửi bằng gRPC hay HTTP vẫn có cùng trace ID, span ID, resource attributes và nội dung. Khác biệt nằm ở cách đóng gói, truyền tải, endpoint và hành vi của client/server khi lỗi.

```mermaid
flowchart LR
    A[Ứng dụng và OpenTelemetry SDK] --> B{OTLP exporter}
    B -->|OTLP/gRPC - HTTP/2| C[Receiver gRPC]
    B -->|OTLP/HTTP - HTTP POST| D[Receiver HTTP]
    C --> E[Jaeger v2 Collector pipeline]
    D --> E
    E --> F[Processors]
    F --> G[Storage exporter]
    G --> H[(Trace storage)]
    H --> I[Jaeger Query và UI]
```

## 2. So sánh OTLP/gRPC và OTLP/HTTP

| Đặc điểm | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Transport | gRPC trên HTTP/2 | HTTP POST |
| Payload thường dùng | Protocol Buffers nhị phân | Protobuf nhị phân; có thể dùng JSON theo mapping OTLP |
| Cổng mặc định | `4317` | `4318` |
| Endpoint trace | Địa chỉ receiver gRPC, không dùng đường dẫn REST `/v1/traces` | `POST /v1/traces` |
| Kết nối | Yêu cầu client và proxy hỗ trợ gRPC/HTTP/2 | Dễ đi qua hạ tầng HTTP thông thường hơn nếu hỗ trợ POST và payload phù hợp |
| Debug | Cần công cụ hiểu gRPC/protobuf | Có thể kiểm tra HTTP status, header và request body |
| Phù hợp | Service-to-service và môi trường kiểm soát được gRPC | Môi trường ưu tiên HTTP, proxy hoặc client có hỗ trợ OTLP/HTTP |

Không có giao thức nào luôn tốt hơn trong mọi môi trường. Hãy chọn dựa trên khả năng của SDK, proxy/ingress, yêu cầu TLS, chính sách mạng và cách vận hành. Quan trọng nhất là protocol của exporter phải khớp với receiver; mở đúng cổng TCP nhưng gửi sai giao thức vẫn không tạo được trace.

## 3. Cổng và endpoint mặc định

Hai cổng OTLP mặc định thường gặp:

- `4317`: receiver OTLP/gRPC.
- `4318`: receiver OTLP/HTTP.

Ví dụ endpoint khi ứng dụng chạy trên cùng máy với Jaeger:

```text
OTLP/gRPC:  localhost:4317
OTLP/HTTP:  http://localhost:4318/v1/traces
```

Nếu ứng dụng chạy trong container cùng network với Jaeger, endpoint thường dùng DNS service và cổng container, ví dụ `jaeger:4317` hoặc `http://jaeger:4318`. `localhost` trong container ứng dụng trỏ về chính container đó, không tự trỏ sang Jaeger.

Các cổng trên là mặc định phổ biến của OTLP, không phải cam kết rằng mọi bản dựng hoặc cấu hình Jaeger v2 đều mở sẵn chúng. Receiver phải được bật và bind trên địa chỉ có thể truy cập. Nếu thay đổi endpoint trong cấu hình Jaeger, cập nhật đồng bộ biến môi trường hoặc exporter của ứng dụng.

## 4. Cấu hình OTLP receiver trong Jaeger v2

Jaeger v2 dùng cấu hình theo mô hình OpenTelemetry Collector. Một receiver OTLP có thể bật cả gRPC và HTTP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 1s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là đoạn cấu hình minh họa phần receiver và pipeline. `jaeger_storage_exporter` cần được khai báo cùng storage extension/backend phù hợp với bản dựng Jaeger v2 đang sử dụng. Không nên sao chép đoạn này thành cấu hình hoàn chỉnh nếu chưa khai báo storage và các thành phần bắt buộc khác.

`0.0.0.0` cho phép receiver lắng nghe trên các giao diện mạng của container hoặc máy chủ. Nếu chỉ bind `127.0.0.1`, client ở container khác có thể không truy cập được. Trong production, cần kết hợp bind address với firewall, NetworkPolicy, TLS và authentication; không nên mở receiver ra mọi giao diện mà không kiểm soát nguồn kết nối.

Một receiver có thể bật cả hai protocol, nhưng mỗi protocol dùng endpoint và cổng riêng. Nếu chỉ bật `grpc`, ứng dụng cấu hình `http/protobuf` sẽ không thể gửi dữ liệu thành công dù cổng HTTP được publish ở Docker.

## 5. Gửi trace bằng OTLP/gRPC

OTLP/gRPC gọi dịch vụ TraceService Export qua gRPC trên HTTP/2. SDK chịu trách nhiệm tạo protobuf message, mã hóa và gửi request. Ứng dụng thường không cần tự tạo payload nhị phân hoặc gọi RPC bằng tay.

Ví dụ cấu hình bằng biến môi trường:

```bash
export OTEL_SERVICE_NAME="checkout-api"
export OTEL_EXPORTER_OTLP_PROTOCOL="grpc"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:4317"
```

Tên biến và cách diễn giải endpoint cần được SDK của ngôn ngữ hỗ trợ. Với một số SDK, endpoint gRPC được cấu hình dưới dạng authority/host:port; scheme `http` hoặc `https` thể hiện chế độ kết nối theo quy ước của exporter. Kiểm tra tài liệu SDK nếu exporter từ chối endpoint hoặc tự bật TLS ngoài dự kiến.

Khi dùng TLS, client cần tin cậy certificate của receiver và hostname phải khớp certificate. Nếu Jaeger nằm sau load balancer hoặc proxy, hạ tầng trung gian phải hỗ trợ gRPC trên HTTP/2 và chuyển đúng luồng đến receiver. Proxy chỉ hỗ trợ HTTP/1.1 có thể làm kết nối gRPC thất bại.

### Đặc điểm khi vận hành gRPC

- Một kết nối HTTP/2 có thể mang nhiều RPC; client có thể tái sử dụng kết nối thay vì mở một TCP connection cho mỗi batch.
- Lỗi thường thể hiện qua gRPC status code, chẳng hạn `UNAVAILABLE`, `DEADLINE_EXCEEDED` hoặc `UNAUTHENTICATED`.
- Cần kiểm tra DNS, TCP, HTTP/2 negotiation, TLS, endpoint và trạng thái receiver.
- Retry cần có backoff và giới hạn; retry quá nhanh có thể làm tăng tải khi receiver hoặc storage đang quá tải.

## 6. Gửi trace bằng OTLP/HTTP

OTLP/HTTP gửi trace bằng HTTP POST đến đường dẫn `/v1/traces`. Với protobuf nhị phân, header `Content-Type` thường là `application/x-protobuf`; với OTLP JSON mapping, dùng `application/json`. Receiver và exporter phải hỗ trợ encoding được chọn.

Ví dụ cấu hình SDK:

```bash
export OTEL_SERVICE_NAME="checkout-api"
export OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"
export OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:4318"
```

Khi sử dụng endpoint chung `OTEL_EXPORTER_OTLP_ENDPOINT`, SDK thường tự thêm đường dẫn theo signal, với trace là `/v1/traces`. Nếu cấu hình endpoint riêng cho traces bằng `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, giá trị thường phải chứa đầy đủ URL đích bao gồm `/v1/traces`. Quy tắc chính xác phụ thuộc phiên bản và triển khai SDK; không nên thêm hoặc bỏ path theo phỏng đoán.

Ví dụ request HTTP với OTLP JSON mapping:

```http
POST /v1/traces HTTP/1.1
Host: localhost:4318
Content-Type: application/json
Accept: application/json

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
          "scope": { "name": "checkout-instrumentation" },
          "spans": [
            {
              "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
              "spanId": "00f067aa0ba902b7",
              "name": "POST /orders",
              "kind": "SPAN_KIND_SERVER",
              "startTimeUnixNano": "1765191000000000000",
              "endTimeUnixNano": "1765191000120000000"
            }
          ]
        }
      ]
    }
  ]
}
```

Đây là ví dụ payload JSON theo cấu trúc OTLP; khi gửi thực tế, trace ID và span ID phải được tạo đúng quy tắc, thời gian phải phản ánh thời điểm thực, và span có thể cần thêm attributes, status, events hoặc parent span ID. Trong ứng dụng, nên để OpenTelemetry SDK tạo payload thay vì tự dựng JSON thủ công.

Một phản hồi HTTP thành công cho biết receiver đã chấp nhận request ở tầng giao thức. Nó không nhất thiết chứng minh trace đã được ghi bền vững vào storage hoặc có thể tìm thấy ngay trong Jaeger UI. Cần theo dõi processor, exporter, storage và query để xác nhận toàn bộ pipeline.

## 7. Các biến môi trường OTLP quan trọng

OpenTelemetry SDK thường cho phép cấu hình exporter qua biến môi trường. Những biến phổ biến gồm:

| Biến | Mục đích | Ví dụ |
|---|---|---|
| `OTEL_SERVICE_NAME` | Đặt tên service cho resource | `checkout-api` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Chọn protocol cho các signal | `grpc`, `http/protobuf` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Endpoint chung cho OTLP exporter | `http://jaeger:4318` |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Endpoint riêng cho trace exporter | `http://jaeger:4318/v1/traces` |
| `OTEL_EXPORTER_OTLP_HEADERS` | Header bổ sung cho request | `Authorization=Bearer ...` |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | Timeout export theo đơn vị SDK quy định | Giá trị mili giây trong nhiều SDK |
| `OTEL_EXPORTER_OTLP_CERTIFICATE` | CA certificate dùng xác minh TLS | Đường dẫn certificate |
| `OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE` | Client certificate khi dùng mTLS | Đường dẫn certificate |
| `OTEL_EXPORTER_OTLP_CLIENT_KEY` | Private key tương ứng client certificate | Đường dẫn key |

SDK thường có biến theo signal như `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL`, `OTEL_EXPORTER_OTLP_TRACES_HEADERS` và `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT`. Giá trị riêng cho traces có thể ghi đè giá trị chung. Thứ tự ưu tiên và biến nào được hỗ trợ cần kiểm tra trong SDK cụ thể.

Không đưa bearer token hoặc nội dung bí mật trực tiếp vào file cấu hình được commit. Dùng secret manager hoặc biến môi trường được quản lý an toàn. Khi bật TLS, cấu hình certificate và hostname đúng; không tắt xác minh TLS chỉ để né lỗi certificate trong production.

## 8. Chọn protocol cho từng môi trường

Có thể dùng các tiêu chí sau để quyết định:

| Điều kiện | Gợi ý |
|---|---|
| SDK và hạ tầng đều hỗ trợ gRPC/HTTP2 tốt | OTLP/gRPC là lựa chọn phù hợp |
| Proxy hoặc gateway chỉ hỗ trợ HTTP thông thường | Xem xét OTLP/HTTP và xác minh POST path được chuyển tiếp |
| Cần quan sát bằng curl hoặc công cụ HTTP | OTLP/HTTP dễ kiểm tra header, status và endpoint hơn |
| Mạng yêu cầu TLS hoặc mTLS | Cả hai đều có thể dùng TLS; kiểm tra cấu hình client/server và proxy |
| Client không hỗ trợ một trong hai exporter | Dùng protocol mà SDK/client hỗ trợ hoặc đặt Collector làm gateway chuyển đổi |
| Nhiều ứng dụng dùng các protocol khác nhau | Receiver có thể bật cả hai và đưa dữ liệu vào cùng pipeline traces |

Một mô hình phổ biến là ứng dụng gửi đến OpenTelemetry Collector gần workload; Collector nhận cả OTLP/gRPC lẫn OTLP/HTTP rồi chuyển tiếp đến Jaeger v2 theo một protocol thống nhất. Cách này giúp tách cấu hình ứng dụng khỏi endpoint backend, đồng thời tập trung retry, batching, TLS và định tuyến.

## 9. Xác nhận trace đã vào Jaeger

Việc client không báo lỗi chưa đủ để kết luận trace đã xuất hiện. Hãy xác minh theo từng chặng:

1. Kiểm tra SDK đã được khởi tạo và tạo span. Xác nhận `service.name` và sampling không loại bỏ trace.
2. Kiểm tra endpoint và protocol của exporter. Đối chiếu gRPC với cổng `4317`, HTTP với cổng `4318` và path `/v1/traces`.
3. Kiểm tra kết nối TCP, DNS, TLS và proxy từ đúng nơi ứng dụng chạy.
4. Xem log ứng dụng để tìm lỗi export, timeout, retry hoặc authentication.
5. Xem log Jaeger v2 để xác nhận receiver đã nhận request; kiểm tra processor có filter, sampling hoặc memory limiter tác động hay không.
6. Kiểm tra exporter và storage backend có ghi thành công. Một receiver nhận request không đồng nghĩa storage đã lưu trace.
7. Mở Jaeger UI và tìm theo service, operation, khoảng thời gian hoặc trace ID đã biết.

Khi thử nghiệm, hãy tạo một request có trace ID dễ ghi nhận từ log hoặc response header. Sau đó dùng ID đó tìm trong Jaeger. Nếu ứng dụng gửi OTLP thành công nhưng không thấy trace, kiểm tra sampling, storage, query endpoint và time range trước khi đổi protocol.

## 10. Chẩn đoán lỗi OTLP/gRPC và OTLP/HTTP

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
|---|---|---|
| `connection refused` | Receiver chưa chạy, sai port hoặc bind address | Kiểm tra Jaeger receiver, cổng publish và địa chỉ bind |
| gRPC `UNAVAILABLE` | Không đến được endpoint, proxy không hỗ trợ HTTP/2 hoặc server đóng kết nối | Kiểm tra DNS, TCP, TLS/HTTP2 và gRPC routing |
| gRPC `DEADLINE_EXCEEDED` | Receiver hoặc pipeline phản hồi quá chậm | Kiểm tra timeout, queue, processor và storage latency |
| HTTP `404` | Sai path hoặc proxy không chuyển tiếp `/v1/traces` | Dùng đúng đường dẫn OTLP/HTTP và kiểm tra rewrite rule |
| HTTP `405` | Dùng sai method | OTLP/HTTP export trace dùng `POST` |
| HTTP `415` | Content-Type hoặc encoding không được hỗ trợ | Đồng bộ `http/protobuf` với protobuf content type hoặc JSON mapping |
| HTTP `400` | Payload không đúng schema OTLP hoặc dữ liệu không hợp lệ | Để SDK serialize; kiểm tra encoding và cấu trúc request |
| HTTP `401`/`403` | Thiếu hoặc sai authentication/authorization | Kiểm tra headers, token, proxy và quyền receiver |
| TLS handshake lỗi | CA không tin cậy, hostname sai hoặc cấu hình mTLS thiếu | Kiểm tra certificate chain, SAN, client cert và thời hạn |
| Receiver nhận nhưng không tìm thấy trace | Sampling, processor filter, exporter lỗi hoặc query/storage sai | Theo dõi pipeline đến storage và tìm đúng khoảng thời gian |
| Chỉ một phần span xuất hiện | SDK/exporter lỗi, queue drop, sampling hoặc propagation không nhất quán | Kiểm tra dropped spans, retry, parent context và collector metrics |

### Phân biệt lỗi giao thức và lỗi pipeline

- Lỗi kết nối hoặc handshake xảy ra trước khi payload được xử lý: kiểm tra endpoint, cổng, DNS, TLS và proxy.
- Lỗi HTTP/gRPC status cho biết server đã phản hồi nhưng cần xem mã trạng thái và log để xác định request bị từ chối ở đâu.
- Receiver nhận thành công nhưng không có trace trong UI thường liên quan đến processor, exporter, storage, sampling hoặc query.
- Trace có nhưng thiếu span thường liên quan đến instrumentation, context propagation, sampling hoặc mất dữ liệu ở một chặng.

## 11. Các lưu ý về retry, batching và shutdown

Exporter thường gom nhiều span thành batch để giảm overhead. Batch lớn có thể tăng throughput nhưng cũng làm tăng bộ nhớ, thời gian chờ và kích thước request. Batch nhỏ phản hồi nhanh hơn nhưng có thể tăng số lần gọi và chi phí mạng. Cấu hình batch processor ở Collector và batch/export behavior của SDK cần được xem xét cùng nhau.

Khi receiver tạm thời không khả dụng, exporter có thể retry theo chính sách của SDK. Retry có giới hạn và backoff giúp phục hồi sau lỗi ngắn; retry không giới hạn có thể giữ queue quá lâu và gây áp lực bộ nhớ. Nếu cần giảm nguy cơ mất dữ liệu khi tiến trình dừng, hãy cấu hình shutdown timeout và gọi `ForceFlush`/`Shutdown` theo API của SDK trong quá trình dừng ứng dụng.

Một lần export được xác nhận ở tầng OTLP chỉ cho biết receiver đã chấp nhận request theo semantics của giao thức. Muốn bảo đảm trace tồn tại sau sự cố, cần xem xét queue, retry, Collector persistent queue nếu có, exporter, storage durability và retention. Không nên đồng nhất HTTP 200 hoặc gRPC OK với việc trace chắc chắn đã được lưu bền vững và truy vấn được.

## 12. Thực hành tốt

- Dùng OpenTelemetry SDK và exporter được hỗ trợ chính thức cho ngôn ngữ; để SDK tạo span và serialize OTLP.
- Đồng bộ protocol, endpoint, cổng và HTTP path giữa client với receiver.
- Bật receiver gRPC/HTTP có chủ đích; không giả định image Jaeger v2 nào cũng bật sẵn mọi endpoint.
- Dùng TLS và authentication khi dữ liệu đi qua mạng không tin cậy; quản lý secret ngoài mã nguồn.
- Kiểm tra hỗ trợ HTTP/2 của proxy khi dùng gRPC; kiểm tra POST và `/v1/traces` khi dùng HTTP.
- Đặt `service.name` ổn định và bổ sung resource attributes cần thiết để tìm trace.
- Cấu hình timeout, retry, batch và shutdown flush phù hợp với tải và yêu cầu mất dữ liệu.
- Theo dõi receiver request, refused connections, exporter errors, retries, queue size, dropped spans và storage write failures.
- Kiểm tra trace trong Jaeger UI sau khi xác nhận receiver đã nhận dữ liệu; đừng dừng ở bước TCP connect hoặc status thành công.
- Nếu nhiều loại client cần protocol khác nhau, có thể tiếp nhận cả hai tại Collector rồi chuẩn hóa đường đi trong pipeline.

## 13. Tóm tắt

OTLP là giao thức OpenTelemetry dùng để truyền trace. OTLP/gRPC gửi protobuf qua gRPC/HTTP2, thường dùng cổng `4317`; OTLP/HTTP gửi HTTP POST đến `/v1/traces`, thường dùng cổng `4318`. Hai giao thức mang cùng mô hình trace/span nhưng khác transport, endpoint, encoding và cách chẩn đoán.

Trong Jaeger v2, bật receiver tương ứng trong cấu hình Collector và nối receiver vào traces pipeline. Ở phía ứng dụng, chọn exporter protocol, endpoint, TLS và headers phù hợp với SDK. Khi trace không xuất hiện, kiểm tra từ exporter và mạng đến receiver, processor, storage rồi query. Chỉ khi xác minh toàn bộ đường đi mới có thể phân biệt lỗi gửi OTLP với lỗi xử lý hoặc lưu trữ trace.
