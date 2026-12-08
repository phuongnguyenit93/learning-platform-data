# Sai cổng, sai giao thức OTLP, sai đường dẫn và lỗi kiểu nội dung

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn chẩn đoán các lỗi khiến ứng dụng không gửi được trace tới Jaeger v2 hoặc gửi thành công ở tầng mạng nhưng dữ liệu không xuất hiện khi truy vấn. Các nguyên nhân thường gặp là client gọi nhầm cổng, dùng gRPC với listener HTTP hoặc ngược lại, ingress làm mất đường dẫn OTLP, Content-Type không khớp payload, body không theo schema OTLP, hay Kubernetes Service chuyển traffic tới sai targetPort.

Jaeger v2 tiếp nhận trace theo mô hình OpenTelemetry Collector. Hai transport OTLP phổ biến là gRPC và HTTP/protobuf hoặc HTTP/JSON. Chúng dùng contract, framing, header và cách định tuyến khác nhau. Cổng 4317 cho OTLP/gRPC và 4318 cho OTLP/HTTP là giá trị mặc định thường gặp trong OpenTelemetry, không phải cam kết rằng mọi deployment Jaeger v2 đều mở sẵn hai cổng này. Listener, Service, Ingress, TLS và pipeline phải được kiểm tra theo cấu hình đang chạy.

## 1. Phân loại lỗi trước khi thay đổi cấu hình

Một request OTLP đi qua nhiều ranh giới:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | DNS, TCP, TLS
          v
Service / Load Balancer / Ingress
          |
          | port, protocol, path, headers
          v
Jaeger v2 OTLP receiver
          |
          | decode, validate, partial success
          v
Traces pipeline
          |
          | processors, queue, exporter
          v
Storage backend
          |
          | indexing / refresh
          v
Jaeger Query API
~~~

Không nên kết luận “Jaeger không nhận trace” chỉ từ việc UI không tìm thấy dữ liệu. Hãy xác định request dừng ở tầng nào:

| Tầng | Dấu hiệu lỗi | Câu hỏi cần kiểm tra |
|---|---|---|
| DNS/TCP | NXDOMAIN, connection refused, timeout | Hostname và port có tới đúng endpoint không? |
| TLS | Handshake failure, certificate error | Client dùng đúng scheme, CA, hostname và mTLS không? |
| Protocol | HTTP gửi vào gRPC port hoặc gRPC gửi vào HTTP port | Listener và client có cùng transport không? |
| Route | 404 hoặc 405 | Đường dẫn và method có đúng OTLP endpoint không? |
| Content | 400, 415 hoặc decode error | Content-Type và payload encoding có khớp không? |
| Receiver/pipeline | Partial success, rejected spans, processor drop | Receiver có chấp nhận đủ span và pipeline có xử lý tiếp không? |
| Export/storage | Retry, timeout, bulk item failure | Exporter và backend có ghi được không? |
| Query | Trace chưa tìm thấy hoặc chỉ mục chưa cập nhật | Dữ liệu đã persist và query-visible chưa? |

Mã lỗi là manh mối, không phải bằng chứng duy nhất. Proxy, ingress, service mesh và receiver có thể trả các status khác nhau cho cùng một nguyên nhân. Luôn đối chiếu response với access log, receiver log và metrics tại cùng thời điểm.

## 2. Xác định đúng transport OTLP

OTLP có hai transport phổ biến:

| Đặc điểm | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Transport | gRPC trên HTTP/2 | HTTP request/response |
| Cổng mặc định thường gặp | 4317 | 4318 |
| Gửi trace | TraceService Export RPC | POST tới /v1/traces |
| Content type | application/grpc | application/x-protobuf hoặc application/json |
| Payload | gRPC framed protobuf message | OTLP protobuf bytes hoặc OTLP JSON mapping |
| Kiểm tra | grpcurl/client gRPC tương thích | curl hoặc HTTP client |

Cổng có thể được đổi trong receiver config, container port, Kubernetes Service, load balancer hoặc ingress. Không chỉ nhìn cổng public; cần đối chiếu toàn bộ ánh xạ từ client tới listener trong pod.

Một lỗi thường gặp là đặt endpoint HTTP vào cấu hình exporter gRPC. Ví dụ, client gRPC trỏ tới cổng 4318 có thể báo lỗi protocol hoặc HTTP status không mong đợi. Ngược lại, gửi HTTP POST tới cổng 4317 không biến request đó thành OTLP/gRPC.

Kiểm tra cấu hình SDK/Collector để biết transport thực tế. Với OpenTelemetry SDK, endpoint gRPC và HTTP có thể được cấu hình qua biến môi trường hoặc code; tên biến, cách diễn giải endpoint và đường dẫn phụ thuộc SDK/ngôn ngữ. Đừng sao chép cấu hình của Java sang Go, .NET hoặc Python mà không xác minh tài liệu SDK tương ứng.

## 3. Kiểm tra listener trong Jaeger v2

Jaeger v2 dùng component receiver của OpenTelemetry Collector. Receiver OTLP chỉ hoạt động nếu được cấu hình, có trong distribution và được nối vào traces pipeline. Một đoạn cấu hình minh họa cho listener cả hai transport:

~~~yaml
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
      exporters: [<storage-exporter>]
~~~

Đây là fragment để giải thích listener và pipeline, không phải file Jaeger v2 hoàn chỉnh. Tên exporter phải là component có trong distribution và cấu hình storage thực tế. Nếu receiver không được liệt kê trong pipeline traces, listener có thể không được khởi tạo hoặc dữ liệu không đi theo đường xử lý mong muốn.

Kiểm tra:

- OTLP receiver có được khai báo không?
- Cả grpc và http protocol có được bật không?
- Endpoint bind vào địa chỉ nào?
- Receiver có nằm trong service.pipelines.traces.receivers không?
- Processor và exporter có hợp lệ với Jaeger v2 distribution không?
- Log startup có báo unknown component, invalid config hoặc bind error không?
- Port có bị process khác chiếm không?

Nếu endpoint bind vào 127.0.0.1 bên trong container, Service bên ngoài pod thường không thể truy cập listener đó. Với traffic từ pod khác, thường cần bind vào địa chỉ có thể nhận traffic từ network pod, ví dụ 0.0.0.0, đồng thời áp dụng NetworkPolicy phù hợp.

## 4. Đối chiếu cổng container, Service và Ingress

Trong Kubernetes, ba cổng có vai trò khác nhau:

- **Container listener port:** cổng process thực sự bind trong pod.
- **Service port:** cổng ổn định mà workload khác gọi.
- **targetPort:** cổng đích trong container mà Service chuyển tới.

Ví dụ ánh xạ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp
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
~~~

Selector và targetPort trong ví dụ chỉ mang tính minh họa. Nếu pod dùng label khác, Service có thể không có endpoint. Nếu targetPort trỏ sai cổng, kết nối có thể bị từ chối hoặc timeout dù Service tồn tại.

Các lệnh kiểm tra:

~~~bash
kubectl -n <namespace> get svc jaeger-otlp -o yaml
kubectl -n <namespace> get endpointslices -l kubernetes.io/service-name=jaeger-otlp
kubectl -n <namespace> get pods -l app=jaeger -o wide
kubectl -n <namespace> describe pod <jaeger-pod>
~~~

Xác nhận Service có EndpointSlice chứa pod Ready, selector khớp label và port name/targetPort đúng listener. Nếu pod chưa Ready, Service thông thường có thể không gửi traffic tới pod đó.

Với Ingress hoặc Gateway, kiểm tra thêm:

- Backend service và service port được chọn có đúng không?
- Ingress có giữ nguyên path /v1/traces không?
- Rewrite rule có xóa hoặc thêm prefix ngoài ý muốn không?
- Gateway có hỗ trợ HTTP/2 và gRPC cho route gRPC không?
- Timeout và body size limit có phù hợp payload không?
- TLS được terminate ở đâu và backend dùng HTTP hay HTTPS?
- NetworkPolicy hoặc service mesh có chặn port/protocol không?

Một hostname có thể phục vụ cả UI và OTLP qua các route khác nhau. Không giả định route UI tự động proxy được OTLP. Nếu dùng path prefix, phải cấu hình client endpoint và gateway rewrite nhất quán.

## 5. Đường dẫn OTLP/HTTP phải chính xác

Với OTLP/HTTP trace, route chuẩn thường là:

~~~text
POST /v1/traces
~~~

Đây là route nhận trace. Gửi GET tới route này không phải cách kiểm tra ingest; gửi POST tới root hoặc /api/traces của Jaeger Query cũng không phải OTLP write endpoint.

Một số nhầm lẫn thường gặp:

| Client gọi | Vấn đề |
|---|---|
| POST / | Sai route OTLP |
| POST /api/traces | Nhầm Query API với ingest |
| GET /v1/traces | Sai HTTP method |
| POST /v1/metrics | Sai signal; đây không phải trace endpoint |
| POST /prefix/v1/traces khi receiver không có prefix | Path không khớp |
| POST /v1/traces khi gateway rewrite thành /traces | Receiver nhận sai path |

Nếu endpoint được cấu hình với base URL có path prefix, kiểm tra cách SDK nối signal path. Một số SDK tự thêm /v1/traces; nếu người vận hành cũng thêm đường dẫn vào base URL, có thể tạo đường dẫn lặp như /v1/traces/v1/traces. Ngược lại, gateway có thể xóa prefix mà client đã gửi.

Khi nhận 404, kiểm tra access log của ingress và receiver để biết request đã tới thành phần nào và path cuối cùng là gì. Nếu ingress trả 404 thì receiver có thể chưa nhìn thấy request. Nếu receiver trả 404, kiểm tra route và component đang expose.

## 6. Content-Type phải khớp payload

OTLP/HTTP hỗ trợ payload protobuf hoặc JSON mapping. Header phải mô tả đúng bytes được gửi:

| Payload body | Content-Type phù hợp |
|---|---|
| OTLP protobuf binary | application/x-protobuf |
| OTLP JSON mapping | application/json |

Một số client còn gửi Content-Encoding như gzip. Khi bật compression, server/gateway phải hỗ trợ và giải nén đúng. Không gửi protobuf binary nhưng khai báo application/json; cũng không gửi JSON text nhưng khai báo application/x-protobuf.

Ví dụ HTTP/JSON request:

~~~bash
curl -i -X POST "http://jaeger-otlp:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-otlp.json
~~~

Tệp trace-otlp.json phải theo OTLP JSON mapping, không phải JSON tùy ý hoặc định dạng document nội bộ của Jaeger. Ví dụ cấu trúc tối giản:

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
          "scope": { "name": "checkout-instrumentation" },
          "spans": [
            {
              "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
              "spanId": "00f067aa0ba902b7",
              "name": "POST /orders",
              "kind": "SPAN_KIND_SERVER",
              "startTimeUnixNano": "1733652930120000000",
              "endTimeUnixNano": "1733652930220000000"
            }
          ]
        }
      ]
    }
  ]
}
~~~

Đây là ví dụ minh họa JSON mapping. Trong kiểm thử thực tế, dùng payload được sinh bởi OpenTelemetry SDK hoặc encoder đã biết hợp lệ. Kiểm tra Trace ID/Span ID đúng độ dài và hexadecimal, timestamp đúng định dạng, enum hợp lệ và cấu trúc resourceSpans/scopeSpans/spans.

## 7. Phân biệt HTTP status và gRPC status

Mã lỗi giúp khoanh vùng nguyên nhân:

| Kết quả | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| HTTP 404 | Sai path, route hoặc backend service | Kiểm tra /v1/traces và rewrite |
| HTTP 405 | Sai method, thường không phải POST | Dùng POST cho OTLP/HTTP traces |
| HTTP 400 | JSON/protobuf không hợp lệ hoặc field sai schema | Kiểm tra OTLP payload và encoding |
| HTTP 401/403 | Authentication/authorization | Kiểm tra credential và policy |
| HTTP 413 | Body vượt giới hạn proxy/receiver | Giảm batch hoặc tăng limit có kiểm soát |
| HTTP 415 | Content-Type không được hỗ trợ hoặc không khớp body | Đối chiếu media type với encoding |
| HTTP 429 | Rate limit hoặc backpressure | Giảm tốc độ, retry có backoff |
| HTTP 5xx | Receiver, gateway hoặc downstream lỗi | Đối chiếu logs và metrics từng tầng |
| gRPC UNAVAILABLE | Endpoint không tới được, transport/TLS hoặc service tạm unavailable | Kiểm tra DNS, port, HTTP/2, TLS và health |
| gRPC UNIMPLEMENTED | Service/method không được expose hoặc gọi sai protocol | Kiểm tra OTLP TraceService và listener |
| gRPC INVALID_ARGUMENT | Request hoặc field không hợp lệ | Kiểm tra protobuf/schema |
| gRPC RESOURCE_EXHAUSTED | Giới hạn tài nguyên, message size hoặc quota | Kiểm tra queue, limit và batch |
| gRPC DEADLINE_EXCEEDED | Request vượt deadline | Đo latency, timeout và tình trạng downstream |

Status có thể được tạo bởi ingress hoặc service mesh thay vì Jaeger receiver. So sánh response header, proxy access log và pod log để xác định nguồn. Với OTLP, cũng kiểm tra phần partial success trong response: một HTTP/gRPC request có thể được chấp nhận một phần và báo số span bị từ chối.

## 8. Không nhầm OTLP với API truy vấn hoặc giao thức Jaeger cũ

Jaeger có nhiều API và giao thức lịch sử. Query API phục vụ tìm kiếm/đọc trace; OTLP là đường ingest telemetry theo OpenTelemetry. Không gửi OTLP payload tới Query API và không dùng response của Query API để đánh giá receiver.

Các cổng Jaeger cũ như Thrift hoặc collector gRPC riêng có thể xuất hiện trong tài liệu và deployment cũ. Không mặc định những receiver đó được bật hoặc có mặt trong Jaeger v2 distribution. Nếu client vẫn dùng giao thức cũ, xác minh receiver tương ứng có được build, cấu hình và expose hay không. Ưu tiên OTLP cho tích hợp mới khi kiến trúc hỗ trợ.

Cũng không nhầm:

- OTLP/gRPC với HTTP/JSON.
- OTLP HTTP endpoint /v1/traces với Query route /api/traces.
- Jaeger UI port với OTLP receiver port.
- Port public của ingress với listener port trong pod.
- HTTP 200 với bằng chứng tất cả span đã được persist.

## 9. Kiểm tra TLS, HTTP/2 và xác thực

Nếu client dùng HTTPS nhưng backend listener chỉ nhận plaintext, TLS handshake sẽ thất bại. Nếu TLS terminate tại ingress, cần xác định kết nối ingress-to-pod là HTTP hay HTTPS. Với gRPC, proxy phải hỗ trợ HTTP/2 end-to-end hoặc cấu hình translation đúng; chỉ mở TCP port không đảm bảo gRPC hoạt động.

Kiểm tra:

- Scheme client dùng là http hay https.
- CA chain có tin cậy certificate của endpoint không?
- SAN/CN của certificate có khớp hostname client gọi không?
- mTLS có yêu cầu client certificate không?
- Gateway có forward gRPC trailers và HTTP/2 không?
- Authentication header có được giữ qua proxy không?
- Secret có được mount và đọc bởi đúng container không?

Không tắt TLS verification như giải pháp production. Nếu cần khoanh vùng, chỉ thực hiện kiểm thử tạm thời trong môi trường cô lập và quay lại cấu hình xác thực đúng. Không ghi token, certificate private key hoặc header Authorization vào log.

## 10. Phân biệt receiver nhận span với storage ghi span

Ngay cả khi endpoint trả success, vẫn cần xác minh các bước sau receiver:

1. Receiver decode payload và xác nhận span.
2. Traces pipeline nhận dữ liệu.
3. Processor không loại span ngoài dự kiến.
4. Batch/queue có chỗ chứa và không drop.
5. Exporter gửi dữ liệu tới storage.
6. Storage xác nhận ghi, bao gồm kết quả từng item nếu dùng bulk API.
7. Backend cập nhật index/search để Query có thể tìm thấy trace.

Các chỉ số nên đối chiếu gồm receiver accepted/refused spans, processor filtered/dropped spans, queue size, exporter sent/failed spans, retry count, storage write latency và backend rejection. Tên metric cụ thể phụ thuộc Collector component và Jaeger v2 distribution đang chạy.

Nếu receiver trả partial success, đọc rejected span count và error message. Nếu exporter retry liên tục, kiểm tra storage credentials, mapping, connection pool và backend capacity. Nếu storage write đã thành công nhưng Query chưa thấy trace, đo indexing/refresh delay trước khi kết luận mất dữ liệu.

## 11. Quy trình chẩn đoán theo thứ tự

Thực hiện từ client tới backend để tránh sửa sai tầng:

1. Ghi lại endpoint đầy đủ, transport, hostname, port, path, scheme và Content-Type của client.
2. Xác minh SDK đang dùng OTLP/gRPC hay OTLP/HTTP; không dựa vào tên biến môi trường một cách phỏng đoán.
3. Kiểm tra Jaeger v2 config: receiver có bật protocol tương ứng và được nối vào traces pipeline không?
4. Kiểm tra listener bind address và port trong pod.
5. Kiểm tra Kubernetes Service selector, EndpointSlice, port và targetPort.
6. Kiểm tra ingress/gateway rewrite, HTTP/2, TLS, body size và timeout.
7. Gửi một trace thử nghiệm nhỏ bằng client hoặc payload OTLP đã biết hợp lệ.
8. Đối chiếu receiver logs, accepted/refused spans và partial success.
9. Theo dõi processor, queue và exporter metrics/logs.
10. Kiểm tra storage acknowledgement và backend errors.
11. Đợi visibility delay phù hợp rồi tìm bằng Trace ID qua Query API.
12. Ghi lại endpoint và protocol đã xác minh để cập nhật cấu hình SDK/gateway.

Mỗi lần chỉ thay đổi một nhóm cấu hình. Nếu đồng thời đổi port, path, TLS và payload, sẽ khó xác định nguyên nhân thực sự.

## 12. Ví dụ kiểm tra OTLP/HTTP và OTLP/gRPC

Với HTTP/JSON, dùng payload OTLP JSON đã biết hợp lệ:

~~~bash
curl -v -X POST "http://jaeger-otlp:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-otlp.json
~~~

Với HTTP/protobuf, gửi bytes protobuf và khai báo media type tương ứng:

~~~bash
curl -v -X POST "http://jaeger-otlp:4318/v1/traces" \
  -H "Content-Type: application/x-protobuf" \
  --data-binary @trace-otlp.pb
~~~

Với gRPC, dùng client tương thích OTLP TraceService. Ví dụ hình thức gọi bằng grpcurl:

~~~bash
grpcurl -plaintext \
  -d @ \
  jaeger-otlp:4317 \
  opentelemetry.proto.collector.trace.v1.TraceService/Export \
  < trace-request.json
~~~

Lệnh grpcurl cần proto descriptor phù hợp; reflection có thể bị tắt. Tùy môi trường, cần cung cấp proto files hoặc descriptor set. Cờ plaintext chỉ phù hợp endpoint gRPC không TLS trong môi trường kiểm thử; với production hãy cấu hình TLS và xác thực đúng.

Một phép kiểm tra TCP đơn thuần chỉ chứng minh port có thể mở, không chứng minh OTLP service/method, path hoặc payload đúng. Luôn gửi một request OTLP thực tế và kiểm tra response cùng logs/metrics.

## 13. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Client gRPC trỏ vào HTTP port | Protocol error hoặc request bị proxy xử lý sai | Dùng đúng endpoint/transport |
| Client HTTP trỏ vào gRPC port | HTTP status hoặc connection error | Gửi OTLP HTTP tới listener HTTP |
| Bỏ mất /v1/traces | 404 hoặc route không được nhận | Sửa endpoint hoặc ingress rewrite |
| Dùng /api/traces để ingest | Nhầm Query API với OTLP receiver | Dùng OTLP receiver endpoint |
| Content-Type không khớp bytes | 400/415 hoặc decode error | Chọn application/json hoặc application/x-protobuf đúng body |
| Gửi JSON Jaeger tùy ý | Receiver không hiểu schema | Dùng OTLP JSON mapping |
| Service targetPort sai | Connection refused/timeout | Đối chiếu listener và targetPort |
| Receiver chỉ bind localhost | Pod khác không truy cập được | Bind địa chỉ phù hợp và giới hạn bằng network policy |
| Ingress không hỗ trợ gRPC/HTTP2 | gRPC unavailable hoặc lỗi protocol | Cấu hình route gRPC/HTTP2 đúng |
| Dùng cổng Jaeger cũ theo tài liệu cũ | Không có receiver lắng nghe | Xác minh component có trong Jaeger v2 distribution |
| Chỉ kiểm tra HTTP 200 | Bỏ qua partial success hoặc storage failure | Kiểm tra rejected spans, exporter và Query |
| Retry liên tục không backoff | Tạo retry storm và queue đầy | Dùng exponential backoff, jitter và retry budget |

## 14. Checklist xử lý lỗi cổng, giao thức và nội dung

- [ ] Đã xác định client dùng OTLP/gRPC hay OTLP/HTTP.
- [ ] Port client gọi khớp listener đang bật; không mặc định 4317/4318 luôn mở.
- [ ] Receiver OTLP được nối vào traces pipeline của Jaeger v2.
- [ ] Listener bind vào địa chỉ có thể nhận traffic từ nguồn gọi.
- [ ] Container port, Service port và targetPort được đối chiếu chính xác.
- [ ] Service selector có EndpointSlice trỏ tới pod Ready.
- [ ] Ingress/gateway giữ đúng /v1/traces và method POST.
- [ ] Gateway hỗ trợ HTTP/2/gRPC nếu dùng OTLP/gRPC.
- [ ] TLS, CA, hostname, mTLS và authentication khớp hai đầu.
- [ ] Content-Type khớp payload protobuf hoặc JSON mapping.
- [ ] Payload theo OTLP schema, không phải JSON document tùy ý.
- [ ] Compression và body size limit được kiểm tra nếu có sử dụng.
- [ ] HTTP/gRPC status được đối chiếu với proxy và receiver logs.
- [ ] Partial success và rejected span count được kiểm tra.
- [ ] Processor, queue, exporter và storage write được xác minh riêng.
- [ ] Query visibility delay được phân biệt với lỗi ingest.
- [ ] Đã gửi trace thử nghiệm và truy vấn lại bằng Trace ID.
- [ ] Endpoint, protocol và route đã xác minh được ghi lại cho client/gateway.

Khi chẩn đoán OTLP trong Jaeger v2, hãy lần lượt xác minh transport, listener, cổng, Service mapping, đường dẫn, Content-Type và payload trước khi điều tra storage. Một kết nối TCP thành công hoặc một HTTP response thành công chưa đủ chứng minh trace đã được lưu và truy vấn được. Bằng chứng hoàn chỉnh phải nối được từ request OTLP hợp lệ, receiver acceptance, pipeline/exporter success tới storage acknowledgement và kết quả tìm thấy trace qua Query API.
