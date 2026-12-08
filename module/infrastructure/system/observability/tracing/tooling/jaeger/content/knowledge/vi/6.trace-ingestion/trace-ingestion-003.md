# Chọn giao thức, cổng, đường dẫn và kiểu nội dung khớp nhau

Để Jaeger v2 nhận được trace, phía gửi và phía nhận phải thống nhất ít nhất bốn yếu tố: **giao thức truyền**, **cổng lắng nghe**, **đường dẫn request** và **kiểu nội dung của payload**. Một ứng dụng có thể phân giải đúng DNS và kết nối được đến máy chủ nhưng vẫn không gửi được span nếu dùng OTLP/gRPC đến cổng HTTP, gọi sai path `/v1/traces`, hoặc gửi JSON trong khi endpoint mong đợi protobuf.

Jaeger v2 sử dụng các component theo mô hình OpenTelemetry Collector. OTLP receiver có thể bật gRPC, HTTP hoặc cả hai tùy cấu hình. Các cổng mặc định thường gặp là `4317` cho OTLP/gRPC và `4318` cho OTLP/HTTP, nhưng endpoint thực tế phụ thuộc cấu hình Jaeger, địa chỉ bind, Service và Ingress. Không nên chỉ dựa vào số cổng để đoán giao thức; hãy đối chiếu cấu hình receiver và cách exporter của ứng dụng tạo request.

## 1. Bốn yếu tố phải khớp

| Yếu tố | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Giao thức | Client đang gửi OTLP/gRPC hay OTLP/HTTP? | `grpc`, `http/protobuf` |
| Cổng | Receiver đang lắng nghe ở cổng nào? | `4317`, `4318` |
| Đường dẫn | Request đi đến RPC method hoặc HTTP path nào? | gRPC Export method, `/v1/traces` |
| Kiểu nội dung | Payload được mã hóa theo định dạng nào? | Protobuf, JSON |

Ngoài bốn yếu tố này, cần khớp hostname/DNS, TLS, xác thực, network policy và giới hạn kích thước request. Ví dụ `4318` chỉ là cổng HTTP phổ biến; nó không chứng minh endpoint đang nhận đúng `/v1/traces` hoặc payload có encoding phù hợp.

## 2. OTLP/gRPC: cổng 4317 và RPC Export

OTLP/gRPC truyền dữ liệu bằng gRPC trên HTTP/2. Với trace, client gọi RPC `Export` của Trace Service trong OTLP. Client SDK hoặc exporter gRPC tạo method path và metadata cần thiết; người vận hành thường chỉ cấu hình endpoint và giao thức, không tự ghép path RPC.

Các đặc điểm chính:

- Cổng phổ biến: `4317`.
- Transport: gRPC trên HTTP/2.
- RPC: `opentelemetry.proto.collector.trace.v1.TraceService/Export`.
- Payload: protobuf message `ExportTraceServiceRequest`.
- Content type trên wire: gRPC sử dụng media type `application/grpc` cùng metadata gRPC; không gửi một HTTP POST JSON thông thường đến cổng này.
- TLS: có thể dùng plaintext trong mạng local tin cậy hoặc TLS theo cấu hình receiver và client.

Ví dụ biến môi trường trong ứng dụng có OpenTelemetry SDK hỗ trợ OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317
```

Hostname `jaeger` là ví dụ cho một service có thể phân giải từ container ứng dụng, chẳng hạn trong cùng Docker Compose network. Trong Kubernetes, thay bằng DNS Service phù hợp, ví dụ `jaeger-collector.observability.svc:4317`. Cấu hình endpoint và TLS phải theo exporter SDK của ngôn ngữ đang dùng.

Với gRPC, không thêm `/v1/traces` vào endpoint. Đường dẫn đó thuộc OTLP/HTTP. Nếu gửi request HTTP/1.1 hoặc POST JSON trực tiếp vào cổng gRPC, receiver có thể trả lỗi protocol hoặc đóng kết nối.

## 3. OTLP/HTTP: cổng 4318 và path /v1/traces

OTLP/HTTP sử dụng HTTP POST. Với signal traces, đường dẫn chuẩn thường là `/v1/traces`. Cổng phổ biến của receiver là `4318`.

Hai encoding thường gặp:

| Encoding | Content-Type | Payload |
|---|---|---|
| Protobuf | `application/x-protobuf` | OTLP protobuf binary |
| JSON | `application/json` | OTLP JSON mapping |

Ví dụ cấu hình SDK gửi OTLP/HTTP protobuf:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
```

Khi dùng endpoint chung `OTEL_EXPORTER_OTLP_ENDPOINT`, SDK thường tự thêm path theo signal, ví dụ `/v1/traces`. Nếu dùng endpoint riêng cho traces, cấu hình URL đầy đủ:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger:4318/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

Quy tắc endpoint chung và endpoint riêng cần được xác nhận theo SDK/ngôn ngữ. Không thêm path hai lần. Ví dụ nếu biến traces endpoint đã có `/v1/traces` mà client lại tự nối thêm, request có thể đi đến `/v1/traces/v1/traces` và bị 404.

### Gửi HTTP protobuf bằng curl

Để kiểm tra receiver độc lập với SDK, có thể tạo payload protobuf nhị phân hợp lệ rồi POST đến endpoint. Ví dụ sau giả định `trace-request.pb` là một `ExportTraceServiceRequest` đã được serialize đúng schema OTLP:

```bash
curl -i \
  -X POST http://localhost:4318/v1/traces \
  -H 'Content-Type: application/x-protobuf' \
  --data-binary @trace-request.pb
```

Không thể gửi YAML, JSON tùy ý hoặc một chuỗi trace ID vào endpoint này rồi kỳ vọng receiver coi đó là protobuf. File phải là binary protobuf đúng message và version schema tương thích.

### Gửi HTTP JSON

OTLP/HTTP cũng định nghĩa JSON mapping cho protobuf. Request gửi đến `/v1/traces` với `Content-Type: application/json` phải tuân theo OTLP JSON mapping, bao gồm cách biểu diễn bytes, enum và trường số nguyên 64-bit theo quy tắc tương ứng.

Ví dụ dưới đây chỉ minh họa hình dạng một request OTLP JSON có resource, scope và span; các ID và timestamp là giá trị mẫu:

```json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "order-service" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": { "name": "example.instrumentation" },
          "spans": [
            {
              "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
              "spanId": "00f067aa0ba902b7",
              "name": "GET /orders/42",
              "kind": 2,
              "startTimeUnixNano": "1796724000100000000",
              "endTimeUnixNano": "1796724000450000000"
            }
          ]
        }
      ]
    }
  ]
}
```

Gửi nội dung JSON đúng schema:

```bash
curl -i \
  -X POST http://localhost:4318/v1/traces \
  -H 'Content-Type: application/json' \
  --data-binary @trace-request.json
```

Nếu JSON không tuân theo OTLP JSON mapping, receiver có thể trả `400 Bad Request` hoặc lỗi decode. Một JSON hợp lệ về cú pháp chưa chắc là một OTLP request hợp lệ về schema.

## 4. Cấu hình receiver trong Jaeger v2

Receiver phải được khai báo trong cấu hình Jaeger v2 và được đưa vào traces pipeline. Ví dụ rút gọn:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là đoạn trích minh họa receiver và pipeline, không phải cấu hình Jaeger v2 hoàn chỉnh. Cần khai báo các component `batch`, `jaeger_storage_exporter`, storage và extension phù hợp trong cùng cấu hình. Component và schema phải tồn tại trong image Jaeger v2 đang sử dụng.

Địa chỉ bind `0.0.0.0` cho phép receiver lắng nghe trên các interface của container. Nếu chỉ bind `127.0.0.1`, traffic từ Pod/container khác thường không thể truy cập qua Service. Tuy nhiên, bind ra mọi interface không tự bảo vệ endpoint; hãy dùng NetworkPolicy, firewall, TLS và xác thực theo yêu cầu triển khai.

## 5. Kubernetes Service phải ánh xạ đúng cổng

Trong Kubernetes, receiver có thể lắng nghe `4317` và `4318` bên trong Pod, còn Service cung cấp DNS và ánh xạ port đến `targetPort` của container. Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
```

Client trong cùng namespace có thể gọi `jaeger-collector:4317` hoặc `jaeger-collector:4318`. Client ở namespace khác nên dùng tên DNS đầy đủ hoặc tên ngắn có namespace, chẳng hạn `jaeger-collector.observability.svc:4317`.

Service chỉ định tuyến TCP đến Pod được chọn. Nó không chuyển đổi OTLP/gRPC thành OTLP/HTTP, không đổi protobuf thành JSON và không tự thêm path `/v1/traces`. Nếu dùng Ingress hoặc gateway, cần xác minh thành phần đó hỗ trợ HTTP/2/gRPC khi chọn OTLP/gRPC. Một ingress chỉ cấu hình HTTP/1.1 thông thường có thể phục vụ OTLP/HTTP nhưng không chuyển tiếp gRPC đúng cách.

## 6. Đối chiếu cấu hình client và receiver

Bảng sau giúp kiểm tra nhanh một số tổ hợp phổ biến:

| Phía gửi | Receiver | Endpoint | Path | Nội dung |
|---|---|---|---|---|
| OTLP/gRPC exporter | OTLP receiver `grpc` | `jaeger:4317` | RPC TraceService/Export do gRPC client tạo | Protobuf qua gRPC |
| OTLP/HTTP protobuf exporter | OTLP receiver `http` | `http://jaeger:4318` với endpoint chung | `/v1/traces` được SDK thêm theo quy tắc endpoint | `application/x-protobuf` |
| OTLP/HTTP protobuf exporter | OTLP receiver `http` | `http://jaeger:4318/v1/traces` với traces endpoint riêng | `/v1/traces` | `application/x-protobuf` |
| OTLP/HTTP JSON client | OTLP receiver `http` | `http://jaeger:4318/v1/traces` | `/v1/traces` | `application/json` theo OTLP JSON mapping |

Nếu cấu hình SDK theo biến môi trường, ví dụ OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

Hoặc OTLP/HTTP protobuf:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
```

Các biến chuẩn được SDK hỗ trợ có thể khác theo ngôn ngữ và phiên bản. Nếu dùng exporter được cấu hình trực tiếp trong code, hãy kiểm tra cấu hình code và biến môi trường nào có độ ưu tiên cao hơn.

## 7. Phân biệt OTLP với giao thức Jaeger legacy

Jaeger v1 từng phổ biến với các giao thức riêng như Jaeger Thrift qua Agent UDP hoặc Collector HTTP. Một số cổng legacy thường gặp:

| Cổng legacy | Cách dùng trước đây | Lưu ý |
|---|---|---|
| `6831/UDP` | Jaeger Thrift compact qua Agent | Không phải OTLP/gRPC |
| `6832/UDP` | Jaeger Thrift binary qua Agent | Giao thức legacy |
| `14250/TCP` | Jaeger gRPC model API trong các triển khai v1 | Không phải OTLP/gRPC TraceService |
| `14268/TCP` | Jaeger Collector HTTP Thrift endpoint, thường có `/api/traces` | Không phải OTLP/HTTP `/v1/traces` |

Không dùng các cổng này như thể chúng là cổng OTLP. Cùng là gRPC hoặc HTTP không có nghĩa payload và path tương thích: Jaeger model API và OTLP TraceService là các hợp đồng API khác nhau.

Jaeger v2 được xây dựng trên OpenTelemetry Collector và thường được cấu hình nhận OTLP. Nếu bản phân phối có thêm receiver legacy, receiver đó phải hiện diện trong build và được khai báo rõ trong cấu hình. Không giả định cổng Jaeger v1 tự được mở trong Jaeger v2.

## 8. Mã trạng thái và phản hồi khi gửi OTLP/HTTP

Khi gọi OTLP/HTTP, cần phân biệt lỗi transport, lỗi HTTP và partial success:

- `200 OK`: request được chấp nhận ở tầng HTTP và server trả response OTLP. Điều này không đảm bảo mọi span trong request đều được lưu nếu response có `partialSuccess`.
- `400 Bad Request`: payload, encoding hoặc request không hợp lệ; kiểm tra Content-Type và OTLP schema.
- `404 Not Found`: thường gợi ý sai path hoặc route; kiểm tra `/v1/traces` và proxy rewrite.
- `415 Unsupported Media Type`: Content-Type hoặc encoding không được endpoint hỗ trợ.
- `429 Too Many Requests`: receiver hoặc thành phần phía trước đang giới hạn tải; client nên tuân thủ retry/backoff theo hợp đồng.
- `5xx`: lỗi server, pipeline hoặc dependency phía sau; xem log receiver/exporter/storage.

Với OTLP, response có thể báo số span bị từ chối trong trường `partialSuccess`. Client cần kiểm tra response theo SDK/protocol thay vì chỉ nhìn HTTP status. Với gRPC, kiểm tra gRPC status và nội dung response tương ứng. Retry vô hạn hoặc retry không có backoff có thể làm sự cố quá tải nặng hơn.

## 9. Chẩn đoán khi Jaeger không nhận được trace

### Bước 1: xác định client thực sự đang dùng giao thức nào

Kiểm tra exporter của SDK, biến `OTEL_EXPORTER_OTLP_PROTOCOL`, endpoint và log ứng dụng. Không suy luận giao thức chỉ từ tên port. Nếu ứng dụng dùng Jaeger client cũ, xác minh nó có gửi OTLP hay giao thức Jaeger legacy.

### Bước 2: kiểm tra listener receiver

Đọc cấu hình Jaeger v2, xác nhận receiver `otlp` được khai báo và có trong traces pipeline. Kiểm tra endpoint bind và port thực tế. Receiver có thể không hoạt động nếu component không có trong image hoặc cấu hình không được nạp.

### Bước 3: kiểm tra Service và đường mạng

Trong Kubernetes, kiểm tra Service selector, EndpointSlice, `port`, `targetPort`, NetworkPolicy và DNS. Trong Docker Compose, dùng hostname service và port container, không dùng `localhost` từ một container khác. Nếu đi qua Ingress/gateway, xác nhận nó hỗ trợ giao thức đã chọn và không rewrite path sai.

### Bước 4: kiểm tra path và Content-Type

Với HTTP, xác nhận request dùng `POST /v1/traces` và Content-Type phù hợp với encoding. Với gRPC, xác nhận client dùng OTLP TraceService/Export trên HTTP/2. Đừng gửi HTTP JSON vào cổng gRPC hoặc gửi OTLP protobuf vào Jaeger Thrift endpoint.

### Bước 5: kiểm tra pipeline sau receiver

Receiver nhận request không có nghĩa trace đã xuất hiện trong UI. Kiểm tra processor, sampling, exporter, storage và query service. Nếu pipeline lọc span hoặc storage exporter lỗi, dữ liệu có thể không được lưu dù kết nối receiver thành công.

### Bước 6: dùng triệu chứng để khoanh vùng

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Connection refused | Receiver chưa lắng nghe, sai port, Pod chưa sẵn sàng hoặc Service không có endpoint |
| Timeout | NetworkPolicy, firewall, route, gateway hoặc backend quá tải |
| HTTP 404 | Sai path, proxy rewrite hoặc gọi nhầm endpoint |
| HTTP 415 | Content-Type không khớp encoding |
| HTTP 400 | Payload không đúng OTLP schema hoặc JSON mapping |
| gRPC protocol error | Gọi sai port, không dùng HTTP/2 hoặc TLS/plaintext không khớp |
| Request thành công nhưng không thấy trace | Sampling, processor, exporter, storage, retention hoặc time range |
| Chỉ một phần span được nhận | Partial success, giới hạn tải, processor hoặc lỗi exporter |

## 10. Thực hành kiểm tra hai giao thức

Giả sử Jaeger v2 chạy trong Docker hoặc Kubernetes và đã bật cả hai listener OTLP. Thực hiện theo từng bước:

1. Xác nhận receiver cấu hình gRPC ở `4317` và HTTP ở `4318`, đồng thời Service/container expose đúng các port.
2. Gửi một trace thử bằng OpenTelemetry SDK với `OTEL_EXPORTER_OTLP_PROTOCOL=grpc` và endpoint port `4317`.
3. Xác nhận trace xuất hiện trong Jaeger UI hoặc Query API.
4. Đổi SDK sang `http/protobuf`, endpoint port `4318`, gửi một request khác và xác nhận trace xuất hiện.
5. Nếu cần kiểm tra JSON, dùng một OTLP JSON payload hợp lệ và gửi POST đến `/v1/traces` với `Content-Type: application/json`.
6. Quan sát log ứng dụng, receiver và storage exporter để xác định request được nhận, xử lý và ghi thành công.

Không thay đổi đồng thời protocol, port, path và payload trong một lần thử nếu đang chẩn đoán lỗi. Giữ ba yếu tố cố định và thay một yếu tố giúp xác định chính xác phần cấu hình không khớp.

## 11. Nguyên tắc cần nhớ

- OTLP/gRPC thường dùng TCP `4317`, HTTP/2 và protobuf; client gọi RPC Export, không tự thêm `/v1/traces`.
- OTLP/HTTP thường dùng TCP `4318`, POST `/v1/traces` và Content-Type tương ứng với encoding.
- `application/x-protobuf` dùng payload protobuf binary; `application/json` phải tuân theo OTLP JSON mapping.
- Endpoint chung và traces endpoint riêng có quy tắc tạo path khác nhau; tránh thiếu hoặc lặp `/v1/traces`.
- Jaeger v2 receiver phải được bật trong cấu hình và được đưa vào traces pipeline; Kubernetes Service phải ánh xạ đúng `port` và `targetPort`.
- Ingress/gateway cần hỗ trợ HTTP/2/gRPC nếu chuyển tiếp OTLP/gRPC.
- Cổng và path Jaeger v1 legacy không tương đương OTLP chỉ vì cùng dùng TCP, HTTP hoặc gRPC.
- Receiver chấp nhận request chưa chứng minh span đã được lưu; kiểm tra tiếp processor, exporter, storage và query.

Khi chọn giao thức, hãy bắt đầu từ exporter của ứng dụng, xác nhận listener và port ở Jaeger v2, rồi đối chiếu path cùng Content-Type. Nếu bốn yếu tố khớp nhau và đường mạng thông suốt, mới tiếp tục điều tra pipeline và storage khi trace chưa xuất hiện. Cách kiểm tra có thứ tự giúp tránh nhầm lỗi giao thức với lỗi sampling, xử lý hoặc lưu trữ.
