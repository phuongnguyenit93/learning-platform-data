# Phân biệt nền tảng truy vết Jaeger với OpenTelemetry API, SDK và Collector

## Mục tiêu và bối cảnh

Trong hệ thống phân tán, một yêu cầu của người dùng thường đi qua nhiều thành phần: API gateway, dịch vụ nghiệp vụ, hàng đợi, worker và cơ sở dữ liệu. Log của từng thành phần cho biết điều gì đã xảy ra tại một điểm, còn distributed tracing liên kết các thao tác đó thành một hành trình có quan hệ nhân quả. Nhờ trace, đội vận hành có thể xác định dịch vụ nào làm tăng độ trễ, lời gọi nào thất bại và lỗi bắt đầu ở đâu.

Jaeger là nền tảng backend dành cho distributed tracing. Jaeger tiếp nhận trace, ghi dữ liệu vào storage, cung cấp API truy vấn và giao diện để xem trace, span cùng quan hệ giữa các dịch vụ. Jaeger v2 sử dụng framework OpenTelemetry Collector làm nền tảng thực thi pipeline. Tuy nhiên, điều đó không làm cho Jaeger, OpenTelemetry API, OpenTelemetry SDK và OpenTelemetry Collector trở thành cùng một thành phần.

Bài học này tập trung vào ranh giới trách nhiệm giữa bốn thành phần, cách dữ liệu đi từ ứng dụng đến Jaeger, và cách vận dụng kiến thức đó khi phân tích span, sampling, triển khai Kubernetes hoặc điều tra trace bị thiếu.

## Bốn thành phần giải quyết bốn vấn đề khác nhau

| Thành phần | Vị trí và trách nhiệm chính | Câu hỏi mà thành phần trả lời |
|---|---|---|
| OpenTelemetry API | Giao diện instrument trong mã ứng dụng | Ứng dụng tạo span và truyền context bằng cách nào? |
| OpenTelemetry SDK | Phần triển khai API chạy trong tiến trình ứng dụng | Span được lấy mẫu, xử lý và xuất đi như thế nào? |
| OpenTelemetry Collector | Tiến trình nhận, xử lý và chuyển tiếp telemetry | Dữ liệu được thu thập, biến đổi, định tuyến và gửi đến đâu? |
| Jaeger v2 | Backend truy vết gồm pipeline tiếp nhận, storage, query API và UI | Trace đã được lưu ở đâu, có hành trình ra sao và dịch vụ nào liên quan? |

### OpenTelemetry API: hợp đồng để tạo telemetry

OpenTelemetry API cung cấp các kiểu và thao tác mà thư viện instrument sử dụng để tạo telemetry. Với tracing, các khái niệm quan trọng gồm `TracerProvider`, `Tracer`, `Span`, `Context` và propagator. Mã ứng dụng có thể tạo span thủ công hoặc dùng instrumentation tự động của framework và thư viện.

API là lớp trừu tượng. Nó định nghĩa cách ứng dụng yêu cầu tạo span, gắn thuộc tính, ghi event, đặt trạng thái và truyền context. Bản thân API không phải một dịch vụ mạng, không mở cổng OTLP và không lưu trace vào cơ sở dữ liệu. Nếu chưa có SDK được cấu hình, API có thể hoạt động với implementation mặc định không ghi dữ liệu hoặc với implementation được ứng dụng cung cấp.

Ví dụ, một đoạn mã nghiệp vụ có thể tạo span tên `checkout.validate_cart`, thêm thuộc tính `cart.item_count`, rồi kết thúc span khi kiểm tra giỏ hàng hoàn tất. API cho đoạn mã đó một giao diện ổn định, không buộc nó phụ thuộc vào Jaeger hay một nhà cung cấp backend cụ thể.

### OpenTelemetry SDK: hiện thực hóa API và xuất span

SDK là phần triển khai theo từng ngôn ngữ của OpenTelemetry API. SDK cung cấp vòng đời cho tracer và span, quản lý resource, sampler, span processor và exporter. Trong ứng dụng, SDK thường được khởi tạo một lần khi tiến trình bắt đầu.

Các nhiệm vụ chính của SDK gồm:

- Tạo span khi mã ứng dụng hoặc instrumentation gọi API.
- Gắn thông tin resource như `service.name`, phiên bản dịch vụ, môi trường và thông tin runtime.
- Quyết định giữ hay loại span theo sampling policy.
- Chuyển span qua span processor, thường dùng `BatchSpanProcessor` để gom dữ liệu trước khi xuất.
- Gửi dữ liệu qua exporter, thường là OTLP exporter khi tích hợp với Collector hoặc Jaeger v2.

SDK chạy cùng tiến trình ứng dụng. Vì thế, cấu hình sampler, endpoint, credential và hành vi flush khi ứng dụng dừng đều ảnh hưởng trực tiếp đến việc span có rời khỏi tiến trình hay không. Khi dùng batch processor, ứng dụng cần gọi thao tác shutdown/flush đúng cách để các span đang chờ được gửi trước khi tiến trình kết thúc.

### OpenTelemetry Collector: pipeline trung gian cho telemetry

OpenTelemetry Collector là tiến trình độc lập, có thể chạy cạnh ứng dụng, trên mỗi node hoặc thành một cụm gateway. Collector có kiến trúc pipeline gồm các loại component:

- **Receiver** nhận dữ liệu từ OTLP, Jaeger, Zipkin hoặc giao thức được hỗ trợ khác.
- **Processor** xử lý dữ liệu sau khi nhận, ví dụ giới hạn bộ nhớ, gom batch, thêm hoặc xóa thuộc tính, lọc span hay lấy mẫu ở phía tail.
- **Exporter** gửi dữ liệu đến một backend hoặc hệ thống tiếp theo, chẳng hạn Jaeger, một Collector khác, Kafka hoặc dịch vụ telemetry.
- **Connector** nối các pipeline với nhau, có thể chuyển đổi hoặc tạo tín hiệu mới từ dữ liệu đầu vào.
- **Extension** bổ sung chức năng vận hành như health check hoặc các dịch vụ hỗ trợ.

Collector có thể nhận trace, metric và log tùy component được đóng gói và cấu hình. Nó phù hợp khi cần chuẩn hóa dữ liệu, bổ sung metadata Kubernetes, che thuộc tính nhạy cảm, định tuyến đến nhiều đích, gom lưu lượng hoặc thực hiện tail sampling. Collector không tự instrument mã nghiệp vụ: nếu ứng dụng không tạo span hoặc không gửi dữ liệu đến Collector, Collector không thể tự dựng lại đầy đủ hành trình của request.

### Jaeger v2: backend truy vết và môi trường chạy pipeline

Jaeger cung cấp các năng lực đặc thù cho tracing:

- Tiếp nhận span từ ứng dụng hoặc từ Collector khác.
- Ghi trace vào storage backend.
- Cung cấp API truy vấn và Jaeger UI để tìm kiếm, xem timeline, span, tag và quan hệ giữa các dịch vụ.
- Hỗ trợ các cách triển khai như all-in-one, collector, query và ingester.
- Hỗ trợ các chiến lược sampling, gồm cấu hình remote sampling và tail sampling thông qua các component tương ứng.

Điểm kiến trúc quan trọng của Jaeger v2 là binary Jaeger được xây dựng trên OpenTelemetry Collector framework. Bản phân phối này bao gồm component chuẩn của Collector, một số component từ `opentelemetry-collector-contrib` và component riêng của Jaeger. Các component riêng tiêu biểu gồm `jaeger_storage` extension, `jaeger_storage_exporter` và `jaeger_query` extension.

`jaeger_storage` khai báo các backend lưu trace để những phần khác của Jaeger cùng sử dụng. `jaeger_storage_exporter` ghi span từ pipeline vào backend đã khai báo. `jaeger_query` mở API truy vấn và giao diện Jaeger UI, đồng thời tham chiếu đến storage đã cấu hình. Cách tổ chức này giải thích vì sao Jaeger v2 dùng cú pháp cấu hình kiểu OpenTelemetry Collector nhưng vẫn có khả năng lưu trữ và truy vấn chuyên biệt của Jaeger.

Vì Jaeger v2 đã là một bản phân phối Collector tùy biến, một hệ thống đơn giản có thể gửi OTLP trực tiếp đến Jaeger. Khi cần xử lý telemetry chung cho nhiều backend hoặc nhiều loại tín hiệu, có thể đặt một OpenTelemetry Collector độc lập phía trước Jaeger. Hai cách bố trí này đều hợp lệ; lựa chọn phụ thuộc vào yêu cầu xử lý, mở rộng, bảo mật và vận hành.

## OTLP là giao thức kết nối, không phải một trong bốn thành phần

OpenTelemetry Protocol (OTLP) định nghĩa cách mã hóa và truyền telemetry giữa SDK, Collector và backend. OTLP hỗ trợ truyền qua gRPC hoặc HTTP. Trong cấu hình mặc định thường gặp của Jaeger v2, cổng gRPC là `4317` và cổng HTTP là `4318`.

Phân biệt các khái niệm sau giúp tránh cấu hình sai:

- API định nghĩa cách mã ứng dụng tạo span.
- SDK thực thi API và quản lý việc xuất span.
- OTLP là giao thức mà exporter và receiver dùng để trao đổi dữ liệu.
- Collector là tiến trình có receiver, processor và exporter.
- Jaeger là backend tracing, đồng thời Jaeger v2 dùng framework Collector để thực hiện pipeline.

Khi dùng OTLP/HTTP, exporter gửi trace đến endpoint OTLP traces, thường có đường dẫn `/v1/traces` nếu endpoint được cấu hình ở mức URL đầy đủ. Khi dùng OTLP/gRPC, client kết nối đến endpoint gRPC của receiver. Cần cấu hình đúng cặp giao thức và cổng ở cả phía gửi lẫn phía nhận; chỉ mở cổng TCP không bảo đảm hai bên đang nói cùng giao thức.

## Luồng dữ liệu từ ứng dụng đến Jaeger

Một kiến trúc phổ biến có thể được mô tả như sau:

```mermaid
flowchart LR
    APP[Ứng dụng và instrumentation] --> API[OpenTelemetry API]
    API --> SDK[OpenTelemetry SDK]
    SDK -->|OTLP gRPC hoặc HTTP| COL[OpenTelemetry Collector tùy chọn]
    COL -->|OTLP| JREC[Jaeger v2 OTLP receiver]
    SDK -->|OTLP trực tiếp nếu không có Collector riêng| JREC
    JREC --> PROC[Pipeline processors]
    PROC --> EXP[Jaeger storage exporter]
    EXP --> STORE[(Trace storage)]
    STORE --> QUERY[Jaeger query API]
    QUERY --> UI[Jaeger UI]
```

Luồng trên có hai lựa chọn đầu vào Jaeger: ứng dụng gửi trực tiếp hoặc gửi qua Collector độc lập. Không cần cấu hình cả hai đường cho cùng một bản span nếu không có mục đích rõ ràng, vì điều đó có thể làm dữ liệu bị nhân đôi.

Ví dụ, một request thanh toán đi qua `api-gateway`, `checkout-service`, `inventory-service` và `payment-service`. SDK tại mỗi tiến trình tạo span cho thao tác nhận request, gọi dịch vụ khác, truy vấn cơ sở dữ liệu hoặc phát thông điệp. Context propagation mang `trace_id` và quan hệ cha-con qua ranh giới dịch vụ. Jaeger nhận các span có cùng trace ID, lưu chúng và ghép lại thành một trace để người vận hành xem toàn bộ thời gian xử lý.

## Đọc mô hình Trace và Span

Một **trace** biểu diễn toàn bộ hành trình của một thao tác phân tán. Một trace gồm nhiều **span**, mỗi span đại diện cho một đơn vị công việc có thời điểm bắt đầu, thời điểm kết thúc và ngữ cảnh riêng.

| Trường | Ý nghĩa khi phân tích |
|---|---|
| `trace_id` | Định danh trace; các span thuộc cùng hành trình dùng cùng trace ID. |
| `span_id` | Định danh duy nhất của một span trong trace. |
| `parent_span_id` | Liên kết span con với span cha; span gốc không có parent. |
| `name` | Tên thao tác, nên ổn định và có ý nghĩa nghiệp vụ hoặc kỹ thuật. |
| `start_time` và `end_time` | Xác định thời lượng và vị trí span trên timeline. |
| `kind` | Phân biệt `CLIENT`, `SERVER`, `INTERNAL`, `PRODUCER` và `CONSUMER`. |
| `attributes` | Các cặp key-value mô tả request, dịch vụ, tài nguyên hoặc kết quả. |
| `events` | Sự kiện có timestamp xảy ra trong vòng đời span. |
| `status` | Kết quả của thao tác, thường là `Unset`, `Ok` hoặc `Error`. |
| `links` | Liên kết đến span khác khi quan hệ không phù hợp với cây parent-child đơn giản. |

`Resource` mô tả thực thể phát ra telemetry, ví dụ `service.name=payment-service`, `service.version=2.4.1`, `deployment.environment.name=production` hoặc thuộc tính Kubernetes. Resource thường gắn với các span do cùng một tiến trình phát ra. Trường `service.name` đặc biệt quan trọng vì Jaeger dùng nó để nhóm dữ liệu theo dịch vụ và cho phép người dùng lọc trace.

Các span `CLIENT` và `SERVER` thường mô tả hai đầu của một lời gọi đồng bộ giữa dịch vụ. Span `PRODUCER` và `CONSUMER` thường mô tả công việc bất đồng bộ qua message broker. Span `INTERNAL` mô tả thao tác bên trong một tiến trình. Khi phân tích, hãy kiểm tra loại span cùng quan hệ context để hiểu đúng thời gian chờ mạng, thời gian xử lý và độ trễ hàng đợi.

### Ví dụ đọc một trace

Giả sử trace thanh toán có cấu trúc sau:

```text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
|
+-- api-gateway       SERVER   0 ms -------------------------- 420 ms
    |
    +-- checkout       SERVER      15 ms ---------------- 390 ms
        |
        +-- inventory CLIENT       40 ms ---- 95 ms
        |   +-- inventory SERVER   48 ms --- 88 ms
        |
        +-- payment    CLIENT      110 ms ---------------- 350 ms
            +-- payment SERVER     118 ms --------------- 342 ms
                +-- db query      CLIENT  160 ms -- 310 ms
```

Nếu `payment` mất nhiều thời gian hơn các dịch vụ còn lại, hãy mở span con để xác định thời gian nằm ở lời gọi mạng, xử lý bên trong `payment-service` hay truy vấn cơ sở dữ liệu. Không nên kết luận chỉ từ tổng thời lượng của span cha: thời lượng cha bao gồm cả thời gian chờ các span con và những đoạn xử lý không được instrument riêng.

## Sampling: quyết định trace nào được giữ lại

Sampling kiểm soát lượng trace được ghi nhận và chi phí phát sinh ở ứng dụng, Collector, mạng và storage. Có hai cách ra quyết định chính.

### Head-based sampling

Head-based sampling quyết định ngay khi trace bắt đầu, thường trong SDK. Ví dụ, sampler có thể giữ lại một tỷ lệ nhỏ trace theo xác suất hoặc tuân theo quyết định của span cha. Ưu điểm là giảm công việc ngay tại ứng dụng và giảm lượng dữ liệu phải truyền. Nhược điểm là quyết định được đưa ra trước khi biết trace có lỗi hoặc có độ trễ bất thường hay không. Nếu trace bị loại ở SDK, các span của trace đó thường không được xuất đến backend.

### Tail-based sampling

Tail-based sampling quyết định sau khi Collector đã nhận được các span của trace. Chính sách có thể ưu tiên trace có span lỗi, thời lượng dài hoặc thuộc dịch vụ cần quan sát kỹ. Cách này hữu ích khi cần giữ lại các trường hợp bất thường mà head sampling có thể bỏ qua.

Tail sampling cần giữ các span trong bộ nhớ trong một khoảng thời gian để chờ trace hoàn chỉnh. Vì vậy, pipeline phải bảo đảm các span cùng trace được định tuyến đến cùng một sampler instance; triển khai nhiều Collector thường cần cơ chế phân phối theo `trace_id`. Cách này tiêu thụ thêm bộ nhớ, tăng độ trễ quyết định và đòi hỏi sizing cẩn thận. Nếu Collector nhận thiếu span do lỗi mạng hoặc cấu hình, quyết định tail sampling cũng dựa trên trace không đầy đủ.

### Remote và adaptive sampling trong Jaeger

Remote sampling cho phép SDK lấy cấu hình sampling tập trung từ backend Jaeger. Nhờ đó, đội vận hành có thể quản lý tỷ lệ hoặc chính sách theo dịch vụ và endpoint mà không cần thay đổi cấu hình từng ứng dụng. Jaeger v2 có `remote_sampling` extension để phục vụ API này; chiến lược có thể lấy từ file hoặc từ cơ chế adaptive sampling.

Adaptive sampling quan sát lưu lượng trace và tính xác suất sampling theo dịch vụ hoặc endpoint để hướng đến mục tiêu throughput. Đây là công cụ điều tiết lượng dữ liệu, không thay thế việc instrument đúng hoặc bảo đảm mọi lỗi đều được giữ lại. Khi chọn sampling, cần xác định mục tiêu điều tra, ngân sách storage, tải hệ thống và khả năng chịu mất mẫu.

## Storage, query và khả năng mở rộng

Jaeger phân tách đường ghi và đường đọc. Collector nhận span và ghi vào storage; query service đọc storage để phục vụ API và UI. Khi cần mở rộng, có thể tách vai trò collector và query để tăng năng lực ingest hoặc truy vấn độc lập. Jaeger cũng hỗ trợ mô hình có Kafka ở giữa: collector ghi span vào Kafka, ingester đọc từ Kafka rồi ghi vào storage. Kafka đóng vai trò hàng đợi bền vững giúp hấp thụ đột biến lưu lượng và tách thời điểm ingest khỏi thời điểm ghi storage.

All-in-one rất thuận tiện cho học tập và thử nghiệm. Cấu hình mặc định dùng in-memory storage nên dữ liệu mất khi tiến trình khởi động lại và không phù hợp làm nơi lưu trace production. Môi trường production cần storage bền vững, chính sách retention, dung lượng đủ cho lưu lượng đỉnh và cơ chế sao lưu/khôi phục phù hợp. Các backend phân tán thường gặp gồm Elasticsearch, OpenSearch và Cassandra; cần kiểm tra tài liệu phiên bản Jaeger đang triển khai để xác nhận backend, chế độ ghi và giới hạn hỗ trợ.

Một chi tiết quan trọng khi thiết kế độ bền dữ liệu là thời điểm pipeline xác nhận đã nhận span. `batch` processor tiêu chuẩn có thể trả về thành công ngay sau khi chuyển batch sang xử lý nền, trước khi storage ghi xong. Tương tự, queue của `jaeger_storage_exporter` nếu không bật `wait_for_result` có thể xác nhận ngay khi batch được đưa vào queue. Nếu yêu cầu pipeline phải truyền lỗi ghi storage ngược về phía gửi, cần thiết kế theo hướng xác nhận sau khi ghi hoàn tất; cấu hình queue của exporter có `wait_for_result: true`, và không dùng `batch` processor tiêu chuẩn trong đường ghi đó. Có thể dùng batch tích hợp trong queue exporter theo hướng dẫn durability của Jaeger. Hãy kiểm tra kỹ cấu hình và hành vi của backend trước khi tuyên bố hệ thống bảo đảm không mất trace.

## Ví dụ cấu hình Jaeger v2 tối giản

Ví dụ sau minh họa cấu trúc pipeline nhận OTLP, gom batch và ghi trace vào in-memory storage. Đây là cấu hình học tập; dữ liệu trong memory không tồn tại sau khi tiến trình dừng.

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
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_memory

extensions:
  jaeger_storage:
    backends:
      dev_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: dev_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Jaeger v2 đọc cấu hình YAML kiểu OpenTelemetry Collector qua tham số `--config`. Trong ví dụ, receiver OTLP nhận trace qua gRPC hoặc HTTP; pipeline traces chuyển dữ liệu qua `batch`; exporter ghi vào backend `dev_memory`. `jaeger_query` dùng cùng tên backend để phục vụ truy vấn và UI. Tên backend ở exporter và query phải khớp với tên đã khai báo trong `jaeger_storage`.

Có thể chạy bản all-in-one để thử giao diện và gửi trace đến hai cổng OTLP:

```bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Mở `http://localhost:16686` để truy cập Jaeger UI. Cấu hình all-in-one đóng gói collector, query và storage tạm thời trong một tiến trình. Khi cần chạy cấu hình YAML riêng, mount file vào container và truyền đường dẫn bằng `--config /path/to/config.yaml`. Không sử dụng ví dụ in-memory này làm cấu hình production.

## Triển khai Jaeger v2 trên Kubernetes

Trên Kubernetes, nên xác định rõ luồng dữ liệu, vai trò workload và nơi lưu trữ trước khi tạo Deployment hoặc Service.

1. **Ứng dụng:** cấu hình SDK với `service.name`, endpoint OTLP, giao thức, TLS nếu cần và sampling policy. Dùng propagator nhất quán giữa các dịch vụ để trace context đi qua HTTP hoặc message broker.
2. **Collector tùy chọn:** triển khai OpenTelemetry Collector dạng DaemonSet/agent khi cần thu metadata node hoặc pod gần workload; dùng gateway Deployment khi cần xử lý tập trung, định tuyến, tail sampling hoặc gửi đến nhiều backend.
3. **Jaeger v2:** triển khai all-in-one cho môi trường thử nghiệm; với production, cân nhắc tách collector và query hoặc dùng mô hình Kafka/ingester khi lưu lượng và yêu cầu độ bền đòi hỏi điều đó.
4. **Storage:** đặt backend bền vững ngoài vòng đời Pod Jaeger, cấu hình credential qua Secret, network policy, retention và capacity. In-memory storage chỉ phù hợp cho kiểm thử ngắn hạn.
5. **Kết nối mạng:** cung cấp OTLP gRPC `4317` hoặc OTLP HTTP `4318` cho các workload cần gửi trace; giới hạn truy cập UI/query theo chính sách nội bộ. Không cần public các cổng ingest hoặc query ra Internet nếu kiến trúc không yêu cầu.
6. **Vận hành:** cấu hình readiness/liveness/startup probe, resource requests/limits, autoscaling theo tải, log và metric của Collector/Jaeger. Theo dõi hàng đợi, lỗi export, dung lượng storage và độ trễ ghi.

Jaeger v2 có thể được quản lý trên Kubernetes bằng OpenTelemetry Operator hoặc Helm chart Jaeger v2. Cần kiểm tra phiên bản Operator/chart và trạng thái hỗ trợ tại thời điểm triển khai; chart trên nhánh phát triển có thể thay đổi. Với workload cần mở rộng độc lập, tách collector và query giúp scale đường ghi và đường đọc theo đặc điểm tải riêng.

Một sơ đồ triển khai tham khảo:

```mermaid
flowchart TB
    subgraph K8S[Kubernetes cluster]
        subgraph APPNS[Application namespace]
            SVC1[checkout Pod + OTel SDK]
            SVC2[payment Pod + OTel SDK]
        end
        subgraph OBSNS[Observability namespace]
            AGENT[OTel Collector DaemonSet]
            GW[OTel Collector gateway]
            JCOL[Jaeger v2 collector]
            JQUERY[Jaeger v2 query + UI]
        end
    end
    SVC1 --> AGENT
    SVC2 --> AGENT
    AGENT --> GW
    GW --> JCOL
    JCOL --> DB[(Persistent trace storage)]
    JQUERY --> DB
```

Đây là mô hình minh họa cho hệ thống cần Collector riêng. Với hệ thống nhỏ hơn, ứng dụng có thể gửi OTLP trực tiếp đến Jaeger v2 và bỏ qua các tầng Collector độc lập. Khi bật tail sampling, cần bảo đảm các span cùng trace được gom về đúng sampler instance hoặc cùng shard trước khi quyết định.

## Phân tích quan hệ dịch vụ và tìm nguyên nhân chậm

Jaeger UI cho phép tìm trace theo dịch vụ, operation, thời gian, tag hoặc trạng thái. Khi mở một trace, hãy đọc từ span gốc xuống các span con, so sánh thời lượng và xác định các khoảng chờ. Khi xem quan hệ dịch vụ, hãy kiểm tra `service.name`, span kind và context propagation để chắc chắn hai đầu của lời gọi được gắn đúng.

Một quy trình phân tích có thể thực hiện như sau:

1. Chọn một trace có độ trễ cao hoặc có span trạng thái `Error`.
2. Xác định span gốc, dịch vụ khởi tạo và tổng thời gian request.
3. Tìm span con có thời lượng lớn hoặc có khoảng chờ bất thường; mở sâu hơn để phân biệt thời gian xử lý, gọi mạng và truy vấn storage.
4. Đối chiếu span `CLIENT` với `SERVER` tương ứng. Nếu chỉ thấy một phía, kiểm tra context propagation, sampling và việc export ở dịch vụ còn lại.
5. Xem attributes, events, status và exception event để tìm lỗi cụ thể; tránh đưa token, thông tin định danh cá nhân hoặc dữ liệu nhạy cảm vào span attributes.
6. So sánh nhiều trace cùng operation để xác định vấn đề có tính hệ thống hay chỉ xuất hiện ở một request.

Service dependency graph cho biết các dịch vụ nào giao tiếp với nhau và hỗ trợ tìm điểm phụ thuộc quan trọng. Nếu cần Service Performance Monitoring (SPM), cần cấu hình đường tạo span metrics và metrics backend tương ứng; chỉ có trace storage không tự động đồng nghĩa đã có đầy đủ biểu đồ metric hiệu năng.

## Chẩn đoán khi trace hoặc span bị thiếu

Trace không xuất hiện trong Jaeger có thể do span chưa được tạo, bị sampling loại, không được export, bị chặn trên đường truyền, bị pipeline loại hoặc không ghi được vào storage. Nên kiểm tra lần lượt từ nguồn phát đến nơi truy vấn.

| Triệu chứng | Điểm cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không thấy trace nào từ một dịch vụ | SDK đã khởi tạo chưa, `service.name`, sampler, endpoint OTLP, shutdown/flush | Xác nhận SDK/exporter đang hoạt động; thử gửi một trace kiểm soát và xem log ứng dụng. |
| Chỉ thấy một phần dịch vụ trong trace | Propagator, header `traceparent`, parent span ID, sampler riêng của từng dịch vụ | Đồng nhất W3C Trace Context hoặc propagator đã chọn; kiểm tra việc truyền context qua HTTP và message broker. |
| Collector không nhận dữ liệu | DNS/Service, cổng, gRPC so với HTTP, TLS/mTLS, receiver có bật trong pipeline | Kiểm tra endpoint và giao thức hai đầu; xem log receiver và metric nhận dữ liệu. |
| Collector nhận nhưng Jaeger không có span | Processor filter/tail sampling, exporter đích, queue đầy, lỗi retry hoặc backend từ chối ghi | Kiểm tra cấu hình pipeline, log export, back-pressure và sức khỏe storage. |
| Trace xuất hiện nhưng thiếu span ngẫu nhiên | Head sampling, tail sampling timeout, phân phối trace sai shard, giới hạn bộ nhớ hoặc lỗi export | Kiểm tra sampling decision và định tuyến theo trace ID; xem dropped spans và lỗi queue. |
| Span có timestamp hoặc thứ tự khó hiểu | Đồng hồ giữa các node lệch, parent-child sai hoặc context bị mất | Đồng bộ thời gian hệ thống; kiểm tra clock skew adjustment và quan hệ span. |
| Không tìm thấy trace dù ingest thành công | Khoảng thời gian tìm kiếm, bộ lọc service/tag, retention hoặc query trỏ sai storage | Nới time range, xác nhận `service.name`, kiểm tra retention và backend mà query đang đọc. |

Một quy trình điều tra thực tế:

1. Tạo request kiểm thử với một định danh có thể tìm lại; ghi nhận thời gian và trace ID nếu client hiển thị được.
2. Xác nhận span được tạo ở ứng dụng và SDK không loại nó theo sampling policy.
3. Kiểm tra log hoặc metric ở receiver để biết Collector/Jaeger có nhận request OTLP hay không.
4. Kiểm tra từng processor để tìm rule filter, tail sampling decision, memory limiter hoặc batch đang ảnh hưởng dữ liệu.
5. Kiểm tra exporter và storage: lỗi kết nối, queue overflow, retry, từ chối ghi, disk/capacity và retention.
6. Kiểm tra query/UI đang đọc đúng storage và dùng đúng khoảng thời gian, service, operation.

Không nên khắc phục bằng cách tắt toàn bộ sampling hoặc tăng vô hạn bộ nhớ. Trước tiên hãy xác định tầng làm mất span, sau đó thay đổi đúng policy hoặc capacity và đo lại bằng trace kiểm thử.

## Các quyết định kiến trúc thường gặp

| Nhu cầu | Thành phần nên đảm nhiệm |
|---|---|
| Instrument mã ứng dụng theo cách độc lập backend | OpenTelemetry API và instrumentation libraries |
| Chọn sampler, batch span và export từ tiến trình ứng dụng | OpenTelemetry SDK |
| Nhận nhiều giao thức, bổ sung metadata, lọc hoặc định tuyến telemetry | OpenTelemetry Collector |
| Lưu trace, tìm kiếm và xem timeline/service dependency | Jaeger v2 cùng storage backend |
| Xử lý tập trung trước khi ghi trace, dùng nhiều backend hoặc nhiều loại tín hiệu | Collector độc lập phía trước Jaeger v2 |
| Thử nghiệm nhanh một backend tracing | Jaeger v2 all-in-one với in-memory storage |
| Vận hành production với lưu lượng lớn | Jaeger v2 cùng storage bền vững; cân nhắc tách vai trò và Kafka theo yêu cầu tải/độ bền |

Không có yêu cầu bắt buộc phải chạy một OpenTelemetry Collector riêng trước Jaeger v2. Hãy thêm tầng đó khi cần chức năng trung gian, chính sách quản trị telemetry hoặc khả năng tái sử dụng pipeline. Ngược lại, không nên xem Jaeger UI là công cụ instrument: nếu thiếu span hoặc context từ ứng dụng, backend không thể tự tái tạo thông tin đã không được phát ra.

## Những điểm cần nhớ khi làm việc với Jaeger v2

- OpenTelemetry API và SDK nằm trong ứng dụng; Collector là tiến trình xử lý telemetry; Jaeger là backend tracing.
- OTLP là giao thức truyền dữ liệu giữa các thành phần, thường dùng gRPC `4317` hoặc HTTP `4318`.
- Jaeger v2 dùng framework và cấu trúc pipeline của OpenTelemetry Collector, đồng thời bổ sung storage extension/exporter và query extension của Jaeger.
- Span chỉ ghép thành trace hoàn chỉnh khi trace context được truyền chính xác qua các dịch vụ và các span cần thiết được giữ lại.
- Head sampling giảm dữ liệu ngay từ SDK; tail sampling quyết định sau khi nhận span và cần gom các span cùng trace.
- All-in-one với in-memory storage thích hợp cho học tập; production cần storage bền vững, capacity, retention và cấu hình độ bền phù hợp.
- Khi điều tra trace mất, kiểm tra theo thứ tự: instrumentation/SDK, context propagation, transport, Collector pipeline, exporter/storage rồi query/UI.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): vai trò collector/query/ingester, lựa chọn kiến trúc và các component Jaeger v2.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu trúc YAML, `jaeger_storage`, `jaeger_query` và `jaeger_storage_exporter`.
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): head sampling, tail sampling và remote sampling.
- [Jaeger v2 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): các backend lưu trace và retention.
- [Jaeger v2 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/): triển khai bằng OpenTelemetry Operator hoặc Helm chart.
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): hành vi xác nhận của pipeline, exporter queue và cách thiết kế đường ghi bền vững.
- [OpenTelemetry Collector – Architecture](https://opentelemetry.io/docs/collector/architecture/): receiver, processor, exporter và pipeline.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): mô hình trace, span và context propagation.
- [OTLP Specification](https://opentelemetry.io/docs/specs/otlp/): giao thức trao đổi telemetry qua gRPC và HTTP.
