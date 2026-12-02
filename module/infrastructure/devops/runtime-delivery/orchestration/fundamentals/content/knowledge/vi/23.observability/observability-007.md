# Kết nối dấu vết yêu cầu qua nhiều bản sao và dịch vụ

## Vì sao cần kết nối dấu vết phân tán?

Trong Kubernetes, một request thường đi qua nhiều thành phần trước khi trả kết quả: Ingress hoặc Gateway, Service, một Pod API, một Pod xử lý nghiệp vụ, database, cache hoặc message broker. Mỗi lần request đến một Service, scheduler và kube-proxy/dataplane có thể đưa kết nối đến một Pod khác. Các replica có thể chạy trên nhiều node và được thay thế trong suốt vòng đời hệ thống.

Khi người dùng báo một request chậm hoặc thất bại, log riêng của từng Pod thường không đủ để tái dựng toàn bộ hành trình. Một request có thể đi qua `orders-api` ở Pod A, gọi `inventory-api` ở Pod C, phát message vào queue rồi được `fulfillment-worker` ở Pod B xử lý. Nếu mỗi dịch vụ tự tạo một mã theo dõi độc lập, đội vận hành khó biết các sự kiện đó thuộc cùng một giao dịch.

**Distributed tracing (truy vết phân tán)** kết nối các thao tác liên quan thành một trace. Trace gồm nhiều span; mỗi span mô tả một công việc trong một khoảng thời gian, chẳng hạn nhận HTTP request, gọi dịch vụ khác, truy vấn database hoặc xử lý một message. Các span mang cùng Trace ID và có quan hệ cha-con hoặc liên kết, giúp người vận hành nhìn thấy đường đi và thời gian tiêu tốn ở từng bước.

Kết nối trace không phụ thuộc request luôn đến cùng một replica. Điều cần giữ xuyên suốt là trace context được truyền từ thành phần này sang thành phần khác, còn mỗi dịch vụ tạo span mới cho công việc mà nó thực hiện. Backend tracing ghép các span theo Trace ID để dựng lại hành trình.

## Trace, span và context

Ba khái niệm nền tảng:

- **Trace:** toàn bộ hành trình của một request hoặc một công việc logic xuyên qua nhiều dịch vụ và tiến trình. Một trace có Trace ID duy nhất trong phạm vi hành trình đó.
- **Span:** một đơn vị công việc có thời điểm bắt đầu, kết thúc, tên, thuộc tính, trạng thái và quan hệ với span khác. Mỗi span có Span ID riêng.
- **Trace context:** thông tin được truyền qua ranh giới tiến trình để dịch vụ tiếp theo có thể tiếp tục trace hiện tại. Context thường gồm Trace ID, Span ID cha và cờ lấy mẫu; có thể có thêm trạng thái/baggage.

Một span thường chứa:

| Trường | Ý nghĩa |
|---|---|
| Trace ID | Định danh trace, dùng để gom các span của cùng hành trình |
| Span ID | Định danh span hiện tại |
| Parent Span ID | Span cha đã tạo ra công việc hiện tại; span gốc không có parent |
| Name | Tên thao tác, ví dụ `GET /orders/{orderId}` hoặc `SELECT orders` |
| Start/End time | Thời điểm bắt đầu và kết thúc span |
| Attributes | Thuộc tính như HTTP method, route, status code, service hoặc database operation |
| Events | Sự kiện xảy ra trong span, ví dụ exception hoặc một mốc xử lý |
| Status | Kết quả span, thường là unset, ok hoặc error theo API tracing |
| Links | Liên kết đến span context khác, hữu ích cho fan-in hoặc xử lý bất đồng bộ |

Ví dụ một request tạo đơn hàng có thể có các span sau:

| Span | Service/instance | Parent | Thời gian minh họa |
|---|---|---|---:|
| `POST /orders` | `orders-api` / Pod A | Root | 420 ms |
| `validate order` | `orders-api` / Pod A | `POST /orders` | 12 ms |
| `GET /inventory/{sku}` | `inventory-api` / Pod C | `POST /orders` | 85 ms |
| `INSERT order` | Database client trong `orders-api` | `POST /orders` | 24 ms |
| `publish order.created` | `orders-api` / Pod A | `POST /orders` | 8 ms |
| `consume order.created` | `fulfillment-worker` / Pod B | Linked hoặc parent theo mô hình message | 190 ms |

Các số liệu chỉ minh họa quan hệ giữa thao tác, không phải tổng thời gian cộng đơn giản. Span con có thể chạy song song, một span có thể bao gồm thời gian chờ network, và xử lý message có thể diễn ra sau khi request HTTP đã kết thúc.

## Điều gì giúp trace đi qua nhiều replica?

Kubernetes Service phân phối kết nối đến các endpoint phù hợp; nó không tự tạo quan hệ trace giữa các request. Một request đến Pod A có thể được Pod A chuyển tiếp đến Pod C, rồi một request khác đến cùng dịch vụ có thể được xử lý bởi Pod D. Nếu mỗi lần gọi HTTP/gRPC đều mang trace context, Pod C và Pod D vẫn có thể tạo span thuộc đúng trace.

Backend tracing không yêu cầu các replica chia sẻ bộ nhớ trace. Mỗi tiến trình ghi span của mình qua SDK/exporter đến collector hoặc backend. Các span có cùng Trace ID được ghép lại ở backend, kể cả khi chúng được xuất từ nhiều Pod và node khác nhau.

Để điều này hoạt động ổn định, cần:

1. Mỗi service có instrumentation tạo span cho inbound và outbound operation.
2. Context được inject vào request/message trước khi rời tiến trình.
3. Dịch vụ nhận extract context từ header hoặc metadata rồi tạo span con.
4. Các replica dùng cấu hình propagator tương thích.
5. Span từ mọi Pod được export đến cùng hệ thống tracing hoặc các backend có thể truy vấn thống nhất.
6. Resource attributes phân biệt service, namespace, môi trường và instance.

Nếu một dịch vụ không truyền context, trace thường bị tách thành nhiều trace độc lập. Nếu dịch vụ có truyền nhưng proxy xóa header, mối quan hệ có thể bị đứt ở ranh giới proxy. Nếu span được gửi đến backend khác nhau hoặc bị drop, trace có thể thiếu một đoạn dù ứng dụng vẫn chạy.

## W3C Trace Context: định dạng truyền phổ biến

W3C Trace Context định nghĩa cách truyền context qua HTTP bằng các header chính:

- `traceparent`: chứa version, Trace ID, Parent ID và trace flags.
- `tracestate`: mang trạng thái bổ sung của vendor tracing khi cần tương tác giữa các hệ thống.

Một giá trị `traceparent` phiên bản 00 có dạng:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các phần được phân tách bằng dấu gạch ngang:

| Phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Version | `00` | Phiên bản định dạng Trace Context |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | 16 byte, biểu diễn bằng 32 ký tự hex |
| Parent ID | `00f067aa0ba902b7` | 8 byte, biểu diễn bằng 16 ký tự hex; là Span ID của thao tác gửi context |
| Trace flags | `01` | Bit flags; bit sampled được biểu diễn trong byte này |

Header ví dụ cho biết request đang tiếp tục một trace đã tồn tại. Dịch vụ nhận không nên dùng nguyên Parent ID làm Span ID của mình; nó tạo Span ID mới và đặt Parent ID thành span từ xa đã truyền đến.

`tracestate` là phần tùy chọn, cho phép tracing vendor truyền thông tin bổ sung. Ứng dụng không nên tự chỉnh sửa giá trị này nếu không hiểu quy tắc của propagator. `baggage` là một header riêng để truyền các cặp key/value phục vụ ngữ cảnh nghiệp vụ đã được cho phép; nó không thay thế `traceparent`.

## Inject và extract trace context

Hai thao tác cốt lõi của propagation:

- **Inject:** ghi context hiện tại vào carrier, ví dụ HTTP headers hoặc message headers, trước khi gửi đi.
- **Extract:** đọc context từ carrier khi nhận request/message và đặt nó vào execution context để span tiếp theo kế thừa quan hệ.

Pseudocode minh họa:

```text
# Service A đang xử lý một span hiện tại
outgoing_headers = {}
propagator.inject(current_context, outgoing_headers)
http_client.send(url, headers=outgoing_headers)

# Service B nhận request
remote_context = propagator.extract(incoming_headers)
with tracer.start_span("handle request", parent=remote_context):
    handle_business_logic()
```

Trong ứng dụng thực tế, OpenTelemetry instrumentation cho HTTP client/server hoặc gRPC thường thực hiện phần lớn inject/extract tự động nếu SDK, propagator và instrumentation được cấu hình đúng. Nếu tự viết middleware, cần dùng API context của thư viện thay vì tự ghép chuỗi Trace ID hoặc tự đặt Parent ID.

Không tạo một Trace ID mới ở mỗi service khi đã nhận được context hợp lệ. Cũng không dùng Trace ID làm mã xác thực, session token hoặc bằng chứng người gửi đáng tin cậy. Trace context là metadata quan sát; nó có thể đến từ client bên ngoài và phải được xử lý như dữ liệu đầu vào.

## Kết nối trace qua HTTP và gRPC

### HTTP giữa các service

Với HTTP, client instrumentation tạo client span, inject context vào header và gửi request. Server instrumentation extract header, tạo server span có parent là span từ xa. Các thao tác nội bộ của server có thể tạo span con.

Ví dụ chuỗi request:

```text
Browser / API client
  -> Ingress / Gateway
  -> orders-api Pod A
  -> inventory-api Pod C
  -> pricing-api Pod D
```

Gateway có thể tạo span riêng cho thao tác nhận/chuyển tiếp request. Nếu Gateway hoặc service mesh đã instrument tracing, cần thống nhất cách truyền context để tránh tạo hai chuỗi root không liên quan hoặc duplicate span cho cùng một thao tác. Cần kiểm tra proxy có giữ `traceparent`/`tracestate` khi forward request không.

Không nên đặt tên span bằng URL đầy đủ chứa order ID hoặc user ID. Dùng route template như `GET /orders/{orderId}` để tránh cardinality cao và lộ dữ liệu. ID cụ thể có thể được thêm làm attribute chỉ khi thực sự cần, đã đánh giá quyền riêng tư và có chính sách retention phù hợp.

### gRPC

gRPC truyền metadata cùng RPC. OpenTelemetry instrumentation có thể ánh xạ trace context vào metadata để client và server tiếp tục cùng trace. Với interceptor tự viết, phải inject/extract đúng metadata và giữ context qua goroutine, callback hoặc async task.

Một lỗi thường gặp là tạo goroutine mới nhưng không truyền execution context. Span trong goroutine có thể trở thành root mới hoặc không còn quan hệ cha-con. Hãy truyền context rõ ràng qua API của framework và không giữ context của request lâu hơn vòng đời công việc.

## Kết nối trace qua queue và xử lý bất đồng bộ

Không phải mọi công việc đều diễn ra trong một chuỗi HTTP đồng bộ. Một API có thể publish message rồi trả response; worker tiêu thụ message sau vài giây hoặc vài phút. Trace context cần đi theo message để nối được producer với consumer.

Mẫu cơ bản:

1. Producer tạo span cho thao tác publish.
2. Producer inject trace context vào message headers/attributes theo định dạng được hệ thống hỗ trợ.
3. Broker lưu message cùng metadata.
4. Consumer extract context khi nhận message.
5. Consumer tạo span cho thao tác xử lý message.
6. Consumer ghi kết quả, acknowledge hoặc retry; các thao tác này được thể hiện bằng span/event/attribute phù hợp.

```mermaid
sequenceDiagram
    participant API as orders-api Pod A
    participant Q as Message broker
    participant W as fulfillment-worker Pod B
    API->>API: Start publish span
    API->>Q: Publish message + trace context
    Q-->>W: Deliver message + headers
    W->>W: Extract context, start process span
    W->>W: Process order and persist result
    W-->>Q: Acknowledge message
```

Với message headers, dùng cơ chế inject/extract của OpenTelemetry hoặc thư viện messaging instrumentation. Không chỉ lưu Trace ID dạng text mà bỏ Parent ID và flags; thiếu context đầy đủ sẽ làm quan hệ span khó dựng chính xác.

### Retry và redelivery

Message có thể được gửi lại vì consumer crash, timeout hoặc broker không nhận acknowledgment. Mỗi lần xử lý cần được quan sát như một lần thử riêng. Có thể tạo span cho mỗi delivery attempt, gắn thuộc tính retry count, message operation và trạng thái kết quả. Không nên giữ một span mở trong suốt thời gian message nằm trong queue nếu khoảng chờ có thể kéo dài nhiều giờ; span producer và consumer tách biệt, còn context hoặc link nối chúng.

Nếu consumer nhận lại cùng message, trace có thể chứa nhiều attempt. Cần dùng message ID hoặc business key đã được bảo vệ để đối chiếu, nhưng không đưa dữ liệu nhạy cảm vào attribute. Trace không thay thế idempotency của consumer và không bảo đảm message chỉ được xử lý một lần.

### Fan-out và fan-in

Một request có thể gọi nhiều service song song (fan-out). Các span con có chung parent và cùng Trace ID, giúp thấy nhánh nào chậm nhất. Khi nhiều message hoặc nhiều upstream context được gom vào một batch (fan-in), một span không thể có nhiều parent theo mô hình cây đơn giản. Có thể tạo span với một parent chính và thêm **span links** đến các context khác, tùy semantics của công việc.

Với batch consumer, span link giúp thể hiện rằng một lần xử lý tổng hợp liên quan đến nhiều message gốc. Không nên tùy tiện chọn một message làm parent nếu điều đó làm sai ý nghĩa quan hệ; hãy dùng link theo mô hình tracing của instrumentation.

## Truyền context qua nhiều replica và service mesh

Service trong Kubernetes có thể có nhiều endpoint. Mỗi request mới có thể đến một replica khác nhau; trace context vẫn đi theo request chứ không phụ thuộc tên Pod.

Các thành phần cần kiểm tra:

- **Ingress/Gateway:** có nhận và forward `traceparent`, `tracestate` hoặc metadata tương ứng không?
- **Service mesh sidecar/ambient proxy:** có tạo span và propagate context không; có bị trùng với application instrumentation không?
- **Service client:** HTTP/gRPC client có instrumentation hoặc middleware propagation không?
- **Replica:** tất cả image/version có cùng propagator và exporter config không?
- **Collector:** có nhận span từ tất cả namespace/node và export đến cùng backend không?
- **Backend:** có thể truy vấn toàn trace qua Trace ID và có quyền xem dữ liệu từ các tenant/namespace liên quan không?

Khi một service được scale từ hai lên hai mươi replica, không cần cấu hình một trace store dùng chung giữa các Pod. Mỗi replica gửi span của mình đến telemetry pipeline. Backend hợp nhất theo Trace ID và thời gian/quan hệ parent. Điều quan trọng là không làm mất context và không drop span quá mức do queue/exporter/collector quá tải.

### Đặt tên service và instance đúng cách

Resource attributes giúp phân biệt dịch vụ logic với bản sao đang chạy:

| Attribute | Ví dụ | Mục đích |
|---|---|---|
| `service.name` | `orders-api` | Tên logic ổn định của dịch vụ |
| `service.namespace` | `commerce` | Nhóm dịch vụ hoặc domain |
| `service.instance.id` | Pod UID | Phân biệt một instance cụ thể |
| `deployment.environment.name` | `production` | Phân biệt môi trường |
| `k8s.namespace.name` | `production` | Namespace Kubernetes |
| `k8s.pod.name` | `orders-api-7c9d...` | Pod phát sinh telemetry |
| `k8s.node.name` | `worker-zone-a-03` | Node chạy workload |

`service.name` nên ổn định qua các replica và rollout; không đặt bằng Pod name vì mỗi Pod sẽ bị xem như một service riêng. Pod UID hoặc một định danh instance duy nhất phù hợp hơn cho `service.instance.id`.

## Cấu hình OpenTelemetry trong workload Kubernetes

OpenTelemetry gồm API/SDK trong ứng dụng và các thành phần nhận/chuyển telemetry. SDK tạo span, quản lý context và export dữ liệu. Collector nhận, xử lý theo pipeline rồi gửi đến backend tracing. Việc dùng Collector giúp tách cấu hình backend, batching, retry, filtering và bảo mật khỏi từng ứng dụng.

Ví dụ cấu hình biến môi trường cho ứng dụng:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: OTEL_SERVICE_NAME
    value: orders-api
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://otel-collector.observability.svc.cluster.local:4318
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_PROPAGATORS
    value: tracecontext,baggage
  - name: OTEL_TRACES_SAMPLER
    value: parentbased_traceidratio
  - name: OTEL_TRACES_SAMPLER_ARG
    value: "0.10"
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.namespace=commerce,deployment.environment.name=production,k8s.namespace.name=$(POD_NAMESPACE),k8s.pod.name=$(POD_NAME),service.instance.id=$(POD_UID)
```

Đây là phần `env` minh họa để đưa vào container spec. Ứng dụng vẫn cần OpenTelemetry SDK và instrumentation phù hợp với ngôn ngữ/framework; chỉ đặt biến môi trường không tự tạo span nếu ứng dụng chưa được instrument hoặc chưa dùng agent tương thích.

Endpoint `4318` trong ví dụ là OTLP over HTTP. Nếu dùng OTLP/gRPC, thường dùng cổng `4317` và cấu hình protocol tương ứng. Endpoint và TLS/authentication phải khớp với Collector Service thực tế. Không gửi telemetry production qua HTTP không mã hóa trên mạng không tin cậy.

## OpenTelemetry Collector trong cluster

Collector có thể triển khai theo hai mô hình:

- **Agent:** chạy dạng DaemonSet trên mỗi node hoặc sidecar/gateway tùy kiến trúc. Ứng dụng gửi telemetry đến Collector gần node; agent xử lý batching và chuyển tiếp.
- **Gateway:** chạy dạng Deployment/Service tập trung. Nhiều agent hoặc ứng dụng gửi telemetry đến gateway để xử lý, lọc và export đến backend.

Một số hệ thống kết hợp agent và gateway. Agent giúp giảm cấu hình endpoint từng node; gateway tập trung xác thực, tail sampling, routing và export. Cần tính capacity, HA và buffering để Collector không trở thành điểm mất telemetry.

Ví dụ pipeline OTLP đơn giản:

```yaml
receivers:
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
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp:
    endpoint: tracing-backend.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Đây là cấu hình tối giản để minh họa luồng. `tls.insecure: true` chỉ phù hợp cho môi trường thử nghiệm hoặc mạng nội bộ đã được kiểm soát; production cần TLS xác thực server, và có thể cần authentication extension/headers theo backend. Cần kiểm tra phiên bản OpenTelemetry Collector và component distribution đang dùng vì danh sách exporter/processor thay đổi theo bản phát hành.

Collector nên có resource requests/limits, readiness/liveness phù hợp, HPA hoặc capacity plan nếu chạy gateway, và dashboard cho accepted/refused spans, export failures, queue size, memory limiter và retry. Nếu Collector drop spans khi quá tải, trace có thể thiếu span dù ứng dụng đã tạo chúng.

## Sampling: cân bằng chi phí và khả năng điều tra

Nếu ghi mọi span của mọi request, lượng telemetry có thể rất lớn. Sampling chọn một phần trace để lưu. Có hai cách tiếp cận phổ biến:

- **Head-based sampling:** quyết định ở đầu trace, thường dựa trên tỷ lệ hoặc thuộc tính có sẵn lúc request bắt đầu. Các dịch vụ con kế thừa sampling decision qua trace flags nếu dùng parent-based sampler.
- **Tail-based sampling:** quyết định sau khi Collector đã quan sát nhiều hoặc toàn bộ span của trace, có thể giữ trace lỗi/chậm và loại bớt trace bình thường. Cách này cần bộ nhớ, thời gian chờ và routing nhất quán theo Trace ID.

Ví dụ `parentbased_traceidratio` với tỷ lệ `0.10` thường lấy mẫu khoảng 10% trace gốc theo quyết định dựa trên Trace ID; các span con tôn trọng quyết định của parent. Cần cấu hình nhất quán giữa các service. Nếu một service tự quyết định sample độc lập, trace có thể chỉ còn một phần span.

Tail sampling hữu ích khi muốn giữ trace có lỗi hoặc latency cao mà không lưu mọi request. Tuy nhiên, tất cả span của cùng trace cần đến cùng tail-sampling decision point trong cửa sổ phù hợp. Khi scale Collector gateway theo nhiều replica, cần routing theo Trace ID hoặc một cơ chế đảm bảo cùng trace đến đúng collector; nếu không, một phần span có thể được quyết định ở collector khác và trace bị phân mảnh.

Sampling không được dùng để che giấu lỗi. Nên theo dõi sampling rate thực tế, số span bị drop và coverage của trace. Các giao dịch quan trọng có thể cần policy riêng, nhưng tránh đặt sampling rule dựa trên dữ liệu nhạy cảm hoặc attribute cardinality cao.

## Kết hợp trace với log và metric

Trace giải thích một request đã đi qua những thao tác nào và thời gian ở từng bước. Log cung cấp thông điệp chi tiết tại thời điểm xảy ra sự kiện. Metric cho biết xu hướng tổng thể theo thời gian và giúp phát hiện bất thường.

Để chuyển từ trace sang log:

- Ghi `trace_id` và `span_id` vào structured log khi có context hiện hành.
- Dùng cùng định dạng ID ở mọi service và collector.
- Thêm service name, environment, Pod/instance và timestamp.
- Không ghi token, authorization header, password, raw payload hoặc PII không cần thiết.
- Trong backend, tạo liên kết từ span đến log bằng trace/span ID.

Để chuyển từ metric sang trace:

- Theo dõi request rate, error rate, latency histogram và saturation theo service/route.
- Dùng exemplar nếu hệ thống metrics/backend hỗ trợ để liên kết một mẫu metric với Trace ID.
- Từ metric có thể mở trace đại diện cho khoảng thời gian hoặc bucket latency bất thường.
- Không đưa Trace ID hoặc Span ID làm label metric vì số lượng giá trị gần như không giới hạn, làm bùng nổ cardinality và chi phí.

Một cách đặt tên span và metric tốt là dùng route template hoặc operation ổn định. Ví dụ `GET /orders/{orderId}` thay vì `GET /orders/948203`, để tránh mỗi order tạo một series/operation name khác nhau.

## Truyền trace context qua ranh giới tin cậy

Trace context là dữ liệu đầu vào có thể do client hoặc hệ thống bên ngoài cung cấp. Không dùng nó làm danh tính, quyền truy cập hoặc dữ liệu xác thực. Baggage có thể được propagate sang nhiều dịch vụ, vì vậy nếu chứa email, access token, customer secret hoặc thông tin nhạy cảm, dữ liệu có thể lan rộng qua log và telemetry backend.

Nguyên tắc bảo vệ:

- Chỉ propagate baggage keys được allowlist và có mục đích quan sát rõ ràng.
- Không đưa credential, session token, API key hoặc nội dung request nhạy cảm vào baggage/span attributes.
- Giới hạn kích thước header và số lượng baggage item.
- Ở ingress từ Internet, có thể chọn bỏ hoặc chuẩn hóa baggage không tin cậy; vẫn có thể tạo root span nội bộ mới và lưu context bên ngoài như link nếu cần.
- Bảo vệ OTLP endpoint bằng network policy, TLS và authentication phù hợp.
- Giới hạn quyền truy cập trace backend theo tenant/namespace và chính sách dữ liệu.
- Đặt retention và sampling phù hợp với yêu cầu riêng tư, tuân thủ và chi phí.

Không nên tin `tracestate` hoặc baggage để quyết định routing, tenant authorization hay business entitlement. Những quyết định đó phải dựa trên cơ chế xác thực/ủy quyền riêng.

## Chẩn đoán trace bị đứt hoặc thiếu span

Khi backend chỉ hiển thị một phần trace, điều tra theo ranh giới nơi context có thể bị mất:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Mỗi service có Trace ID khác nhau | Không inject/extract, propagator không thống nhất hoặc header bị xóa | Kiểm tra `traceparent` ở request vào/ra và instrumentation |
| Trace dừng tại Ingress/Gateway | Proxy không forward header hoặc tạo trace mới sai cách | Kiểm tra cấu hình propagation và gateway spans |
| Chỉ một số replica xuất hiện | Một số image thiếu SDK/agent hoặc exporter config khác | So sánh version, env, resource attributes và logs theo Pod UID |
| Span có nhưng không có parent | Context không được gắn vào execution context hoặc async task | Kiểm tra thread/goroutine/callback và context propagation |
| Trace queue không nối producer-consumer | Message headers không lưu hoặc consumer không extract | Kiểm tra inject/extract trên broker headers và messaging instrumentation |
| Trace thiếu span ngẫu nhiên | Sampling không nhất quán, Collector drop hoặc exporter queue đầy | Kiểm tra sampled flag, Collector metrics, retry và drop counters |
| Trace có span nhưng thời gian bất thường | Clock skew giữa node hoặc timestamp sai | Kiểm tra NTP/chrony và đồng hồ hệ thống |
| Nhiều span lặp cho cùng request | Instrumentation trùng giữa app, agent và service mesh | Kiểm tra auto-instrumentation, middleware và proxy config |
| Backend không tìm thấy trace | Exporter endpoint/auth/TLS lỗi hoặc trace bị lưu ở tenant khác | Kiểm tra exporter logs, Collector pipeline và backend tenant |

### Quy trình kiểm tra từng chặng

1. Gửi một request kiểm thử có Trace ID hoặc `traceparent` đã biết.
2. Kiểm tra ingress/gateway nhận header và tạo/tiếp tục trace đúng.
3. Kiểm tra Pod nhận request có server span với Trace ID mong đợi.
4. Kiểm tra outbound request có `traceparent` mới, Parent ID tương ứng span client.
5. Kiểm tra service đích extract context và tạo server span con.
6. Nếu có queue, kiểm tra message metadata và span consumer.
7. Kiểm tra Collector nhận span, không bị refused/dropped và export thành công.
8. Tìm trace trong backend theo ID; đối chiếu service name, instance ID, timestamps và sampling.

Không nên chỉ kiểm tra log của một Pod. Một trace có thể đi qua nhiều namespace, node hoặc service account. Hãy dùng Trace ID để lọc span/log tương ứng và dùng Pod UID/instance attributes để xác định replica cụ thể.

## Ví dụ kiểm thử propagation qua hai replica

Giả sử `orders-api` có ba replica và gọi `inventory-api` có hai replica. Một request vào `orders-api` Pod A gọi `inventory-api` Pod C. Request tiếp theo có thể được Service gửi đến Pod B và gọi `inventory-api` Pod D. Hai request độc lập có Trace ID khác nhau, nhưng trong mỗi request, các span phải chia sẻ Trace ID tương ứng.

Kịch bản kiểm thử:

1. Gửi request có `traceparent` hợp lệ vào Gateway.
2. Xác nhận Gateway và `orders-api` span có cùng Trace ID.
3. Xác nhận `orders-api` client span có Parent ID liên quan đến server span.
4. Xác nhận `inventory-api` server span có cùng Trace ID và parent là client span đã gọi nó.
5. Lặp lại nhiều lần để request được phân phối đến các replica khác nhau.
6. Kiểm tra service name giữ ổn định, còn `service.instance.id` và `k8s.pod.name` phân biệt Pod.
7. Tạo một lỗi có kiểm soát ở `inventory-api` và xác nhận span/error event thể hiện lỗi tại đúng chặng.

Trace backend có thể hiển thị một waterfall tương tự:

```text
Trace 4bf92f...e4736
orders-api Pod A     [---------- POST /orders ----------]
  validate           [--]
  inventory-api C       [----- GET /inventory/{sku} -----]
  database query                [--]
  publish event                    [-]
fulfillment-worker B                     [------ process message ------]
```

Trong ví dụ, worker xử lý message có thể bắt đầu sau khi HTTP request kết thúc. Vì vậy, giao diện trace có thể hiển thị khoảng thời gian dài hoặc một nhánh bất đồng bộ; đó không nhất thiết là request HTTP bị giữ mở.

## Các nguyên nhân khiến trace khó đọc

- **Tên span không ổn định:** dùng URL chứa ID, SQL đầy đủ hoặc tên message động khiến việc nhóm trace khó và tăng cardinality.
- **Thiếu resource attributes:** không biết span đến từ service, môi trường, namespace hoặc replica nào.
- **Instrumentation chồng lặp:** auto-instrumentation và middleware thủ công cùng tạo span cho một thao tác.
- **Context mất trong background task:** task được đưa vào thread pool/goroutine nhưng không mang context phù hợp.
- **Trace quá dài:** giữ một span mở suốt thời gian queue chờ nhiều giờ làm khó quan sát; tách producer/consumer spans và liên kết bằng context/link.
- **Sampling không đồng nhất:** một service giữ span, service khác loại bỏ span con.
- **Clock skew:** timestamp giữa node không đồng bộ làm waterfall hiển thị thứ tự hoặc duration khó hiểu.
- **Collector quá tải:** queue đầy, memory limiter drop, export retry hoặc network lỗi làm mất span.
- **Baggage quá lớn:** header phình to, proxy từ chối request hoặc dữ liệu không cần thiết lan truyền.

## Checklist triển khai distributed tracing

| Hạng mục | Điều kiện cần đạt |
|---|---|
| Instrumentation | Inbound/outbound HTTP, gRPC và messaging có span phù hợp |
| Propagation | W3C Trace Context hoặc chuẩn thống nhất được inject/extract xuyên service |
| Async context | Thread, goroutine, callback và queue consumer giữ đúng context hoặc span links |
| Naming | `service.name` ổn định; span name có cardinality thấp |
| Resource attributes | Có environment, namespace, Pod và instance identity |
| Export | SDK export OTLP đến Collector; lỗi exporter được quan sát |
| Collector | Có memory limit, batch, retry/queue phù hợp, HA và capacity |
| Sampling | Parent-based hoặc tail sampling được thiết kế nhất quán |
| Logs | Structured logs có trace_id/span_id và không lộ secret |
| Metrics | Có liên kết exemplar nếu hỗ trợ; không dùng Trace ID làm metric label |
| Security | TLS/auth, network restrictions, baggage allowlist và quyền backend |
| Validation | Kiểm thử qua nhiều replica, service, retry và queue |

## Quy trình đưa tracing vào một dịch vụ mới

1. Chọn service name ổn định và resource attributes cần thiết.
2. Cài OpenTelemetry SDK/agent và instrumentation cho framework.
3. Cấu hình propagator chung, ưu tiên W3C Trace Context khi các dịch vụ hỗ trợ.
4. Bật server/client spans cho HTTP hoặc gRPC và kiểm tra header/metadata.
5. Với queue, inject context vào message và extract ở consumer; chọn parent/link phù hợp cho batch/fan-in.
6. Cấu hình OTLP exporter đến Collector trong cluster.
7. Kiểm tra TLS, authentication, network policy, memory limit và batch/export queue của Collector.
8. Chọn sampling rate ban đầu, sau đó điều chỉnh theo lưu lượng và yêu cầu điều tra.
9. Thêm trace_id/span_id vào structured logs và exemplar nếu hệ thống metrics hỗ trợ.
10. Kiểm thử một trace qua nhiều replica và dependency trước khi mở rộng toàn bộ traffic.
11. Theo dõi số span nhận, export failure, drop, sampling và chi phí lưu trữ.

## Những hiểu lầm thường gặp

- **Service routing tự kết nối trace:** Kubernetes Service chỉ định tuyến kết nối; ứng dụng/proxy phải truyền trace context.
- **Các replica cần dùng chung bộ nhớ trace:** mỗi replica export span riêng; backend ghép theo Trace ID.
- **Chỉ truyền Trace ID là đủ:** cần context đầy đủ để giữ quan hệ parent, flags và trạng thái propagation.
- **Trace ID là thông tin xác thực:** trace context không chứng minh danh tính hoặc quyền của caller.
- **Trace hoàn chỉnh nghĩa là mọi log đều được ghi:** tracing, logging và metrics là các tín hiệu khác nhau; sampling và retention có thể làm thiếu dữ liệu.
- **Job queue phải giữ span mở đến lúc xử lý:** nên tách producer/consumer spans và dùng context/link để thể hiện quan hệ bất đồng bộ.
- **Lưu Trace ID làm label metric là tiện lợi:** cardinality tăng rất nhanh và có thể làm hệ thống metrics quá tải.
- **Collector không thể làm mất trace:** Collector có queue, memory limit và exporter; quá tải hoặc lỗi mạng có thể drop telemetry.

## Câu hỏi tự kiểm tra

- Trace khác span ở điểm nào? Vì sao một trace có nhiều span từ nhiều Pod?
- Trace ID, Span ID và Parent Span ID được dùng để làm gì?
- `traceparent` chứa những thành phần nào?
- Inject và extract context diễn ra ở thời điểm nào của HTTP request?
- Vì sao một request có thể tiếp tục cùng trace dù được Service gửi đến replica khác?
- Cần truyền trace context qua message queue bằng cách nào?
- Khi fan-in nhiều message, span link giúp thể hiện quan hệ ra sao?
- Head-based sampling khác tail-based sampling như thế nào?
- Vì sao `service.name` nên ổn định và `service.instance.id` nên phân biệt từng Pod?
- Làm thế nào liên kết trace với structured log mà không làm tăng cardinality của metric?
- Khi trace bị đứt tại Gateway, cần kiểm tra những header hoặc instrumentation nào?
- Vì sao không được đưa credential hoặc PII vào baggage?

Kết nối dấu vết yêu cầu qua nhiều bản sao và dịch vụ dựa trên việc giữ trace context xuyên qua mọi ranh giới xử lý. W3C Trace Context cung cấp định dạng truyền phổ biến; OpenTelemetry SDK tạo span và inject/extract context; Collector nhận và chuyển telemetry đến backend. Khi cấu hình đúng cho HTTP, gRPC, queue, retry và fan-out, đội vận hành có thể theo dõi một hành trình qua nhiều Pod mà không phụ thuộc request đến replica nào, đồng thời liên kết trace với log và metric để tìm đúng chặng gây chậm hoặc lỗi.
