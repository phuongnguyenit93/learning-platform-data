# Phân biệt biến môi trường của SDK với cách cấu hình Jaeger v1

Khi triển khai Jaeger, một nguồn nhầm lẫn phổ biến là đặt biến môi trường của ứng dụng vào container Jaeger server, hoặc dùng biến cấu hình server để điều khiển OpenTelemetry SDK. Hai nhóm cấu hình này có mục đích khác nhau. SDK chạy trong ứng dụng quyết định tên service, resource attributes, cách lấy mẫu và nơi export span. Jaeger backend quyết định receiver nào lắng nghe, pipeline xử lý ra sao, dữ liệu được lưu ở đâu và query service phục vụ người dùng thế nào.

Sự khác biệt càng quan trọng khi chuyển từ Jaeger v1 sang Jaeger v2. Các biến `JAEGER_*` thường gặp trong ứng dụng cũ thuộc hệ sinh thái Jaeger client, trong khi Jaeger v2 dùng cấu hình component theo mô hình OpenTelemetry Collector. Các biến `OTEL_*` là quy ước cấu hình OpenTelemetry SDK; chúng không tự cấu hình receiver, storage hay Query Service của Jaeger.

## 1. Ba lớp cấu hình cần tách biệt

Một hệ thống truy vết thường có ít nhất ba lớp cấu hình:

| Lớp | Nơi cấu hình | Trách nhiệm | Ví dụ |
|---|---|---|---|
| Instrumentation và SDK | Container/process của ứng dụng | Tạo span, đặt service/resource, propagation, sampling, export | `OTEL_SERVICE_NAME`, `OTEL_TRACES_SAMPLER` |
| Jaeger backend | Container/process Jaeger | Nhận OTLP, xử lý pipeline, ghi storage, phục vụ query | Jaeger v2 YAML, receiver `otlp`, storage exporter |
| Runtime/container/orchestration | Docker, Compose, Kubernetes | Truyền env, mount config, expose port, cấp secret và tài nguyên | `env`, ConfigMap, Secret, Service, volumeMount |

Biến môi trường chỉ là một phương tiện truyền cấu hình. Ý nghĩa của nó phụ thuộc vào chương trình đọc biến đó. Cùng một tên biến có thể không có tác dụng nếu binary không triển khai cơ chế đọc biến tương ứng.

Luồng dữ liệu điển hình:

```text
Ứng dụng
  OpenTelemetry SDK
  OTEL_* env: service, sampler, exporter, propagator
        |
        | OTLP gRPC / HTTP
        v
Jaeger v2
  receiver -> processors -> storage exporter
        |
        v
  Trace storage
        ^
        |
  Query service -> Jaeger UI / Query API
```

Đặt `OTEL_EXPORTER_OTLP_ENDPOINT` trong container ứng dụng có thể hướng SDK gửi span đến Jaeger. Đặt biến đó trong container Jaeger không làm receiver của Jaeger tự mở cổng hoặc thay đổi storage. Đầu nhận phải được khai báo trong cấu hình backend và được expose qua network phù hợp.

## 2. Biến môi trường chuẩn của OpenTelemetry SDK

OpenTelemetry định nghĩa một nhóm biến môi trường chuẩn để cấu hình SDK. SDK của từng ngôn ngữ cần hỗ trợ autoconfiguration hoặc cơ chế đọc biến tương ứng; mức độ hỗ trợ và cách khởi tạo có thể khác giữa Java, .NET, Go, Python, Node.js và các ngôn ngữ khác. Nếu ứng dụng cấu hình SDK bằng code, giá trị trong code có thể ghi đè hoặc khiến một số biến môi trường không được sử dụng.

### Định danh service và resource

Các biến thường dùng:

| Biến | Ý nghĩa |
|---|---|
| `OTEL_SERVICE_NAME` | Tên service gắn vào resource của telemetry |
| `OTEL_RESOURCE_ATTRIBUTES` | Các resource attribute bổ sung theo định dạng `key=value,key2=value2` |
| `OTEL_SERVICE_VERSION` | Không phải biến chuẩn độc lập phổ quát trong mọi SDK; thường đặt `service.version` qua resource attributes hoặc cấu hình SDK |

Ví dụ:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging,service.version=1.8.0
```

Các resource attribute mô tả thực thể tạo telemetry, ví dụ service, namespace, môi trường và phiên bản. Chúng không cấu hình tên service trong Jaeger server. Query service lấy thông tin service từ resource/span đã được gửi và lưu trữ.

### Endpoint và giao thức export

Các biến phổ biến:

| Biến | Ý nghĩa |
|---|---|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Endpoint OTLP mặc định cho các signal, nếu SDK hỗ trợ exporter tương ứng |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Endpoint riêng cho traces; có thể ghi đè endpoint chung |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Giao thức export, thường là `grpc` hoặc `http/protobuf` tùy SDK |
| `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL` | Giao thức riêng cho traces nếu SDK hỗ trợ cấu hình signal-specific |
| `OTEL_EXPORTER_OTLP_HEADERS` | Header bổ sung khi export, thường dùng cho gateway yêu cầu xác thực |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | Timeout export theo đơn vị và quy tắc của SDK/spec tương ứng |

Ví dụ ứng dụng gửi OTLP gRPC đến Jaeger v2 trong cùng mạng Docker hoặc Kubernetes:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

Nếu dùng OTLP/HTTP protobuf, endpoint và port phải khớp listener HTTP của receiver, thường là `4318` trong cấu hình mặc định phổ biến:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
```

Đối với OTLP/HTTP, quy tắc tạo URL cuối cùng phụ thuộc biến endpoint chung hay endpoint riêng cho traces. Endpoint chung thường được SDK nối thêm đường dẫn signal như `/v1/traces`; endpoint signal-specific thường được sử dụng như URL đầy đủ. Hãy kiểm tra tài liệu SDK của ngôn ngữ đang dùng để tránh tạo đường dẫn sai hoặc nối `/v1/traces` hai lần.

Tên DNS `jaeger-collector.observability.svc` và port trong ví dụ là minh họa. Thay bằng Service, namespace và listener thực tế. Nếu TLS được bật, dùng scheme và chứng chỉ phù hợp; không tắt xác minh TLS trong môi trường production chỉ để làm request thành công.

### Sampling và propagation

Một số biến thường dùng:

| Biến | Ý nghĩa |
|---|---|
| `OTEL_TRACES_SAMPLER` | Chọn sampler cho trace |
| `OTEL_TRACES_SAMPLER_ARG` | Tham số sampler, ví dụ tỷ lệ cho trace ID ratio sampler |
| `OTEL_PROPAGATORS` | Danh sách propagator dùng để inject/extract context |

Ví dụ:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
```

Ví dụ đặt sampler theo parent và lấy mẫu khoảng 10% ở root span theo sampler con. Quyết định thực tế phụ thuộc parent context và hỗ trợ của SDK. Các tên sampler được hỗ trợ có thể khác giữa phiên bản SDK; hãy xác minh trong tài liệu của ngôn ngữ. Sampling tại SDK quyết định dữ liệu nào được export; Jaeger không thể lưu trace đã bị SDK loại bỏ trước khi gửi.

### Batch và giới hạn export

Một số SDK hỗ trợ các biến `OTEL_BSP_*` để cấu hình BatchSpanProcessor, chẳng hạn:

| Biến | Tác động |
|---|---|
| `OTEL_BSP_SCHEDULE_DELAY` | Khoảng chờ trước khi gửi batch |
| `OTEL_BSP_MAX_QUEUE_SIZE` | Giới hạn số span trong queue |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | Số span tối đa trong một batch |
| `OTEL_BSP_EXPORT_TIMEOUT` | Thời gian tối đa cho một lần export |

Các giá trị này ảnh hưởng hành vi export ở phía ứng dụng. Chúng không điều khiển batch processor của Jaeger v2. Pipeline Collector có cấu hình processor riêng trong YAML backend.

## 3. Các biến `JAEGER_*` trong ứng dụng dùng Jaeger client cũ

Trước khi OpenTelemetry phổ biến, nhiều ứng dụng instrument bằng Jaeger client library. Các client đó thường đọc biến môi trường có tiền tố `JAEGER_` để cấu hình reporter, agent, sampler và service. Những biến này thuộc client SDK trong ứng dụng, không phải cấu hình chung cho mọi binary Jaeger.

Các biến legacy thường gặp gồm:

| Biến Jaeger client | Mục đích trước đây |
|---|---|
| `JAEGER_SERVICE_NAME` | Đặt tên service cho span |
| `JAEGER_AGENT_HOST` | Host của Jaeger Agent |
| `JAEGER_AGENT_PORT` | Cổng agent, thường dùng transport UDP legacy |
| `JAEGER_ENDPOINT` | Endpoint HTTP của collector để gửi batch span trong client hỗ trợ |
| `JAEGER_SAMPLER_TYPE` | Loại sampler của Jaeger client |
| `JAEGER_SAMPLER_PARAM` | Tham số sampler, ví dụ tỷ lệ lấy mẫu |
| `JAEGER_TAGS` | Tag mặc định gắn vào span/process theo client |
| `JAEGER_REPORTER_MAX_QUEUE_SIZE` | Giới hạn queue reporter ở client |
| `JAEGER_REPORTER_FLUSH_INTERVAL` | Chu kỳ flush reporter |

Không phải mọi Jaeger client library hay phiên bản đều hỗ trợ đầy đủ các biến trên. Một số biến chỉ áp dụng cho client cụ thể hoặc bị ảnh hưởng bởi cấu hình code. Hãy kiểm tra tài liệu của thư viện và phiên bản đã tích hợp.

### Agent và Collector trong Jaeger v1

Trong kiến trúc Jaeger v1 truyền thống, ứng dụng có thể gửi span đến Jaeger Agent chạy gần ứng dụng, thường qua UDP, rồi Agent chuyển tiếp đến Collector. Một số client có thể gửi trực tiếp đến HTTP collector endpoint bằng `JAEGER_ENDPOINT`. `JAEGER_AGENT_HOST` và `JAEGER_AGENT_PORT` vì thế mô tả đích của Jaeger client theo giao thức Agent legacy, không phải địa chỉ OTLP receiver bất kỳ.

Ví dụ cấu hình client Jaeger cũ:

```bash
JAEGER_SERVICE_NAME=order-service
JAEGER_AGENT_HOST=jaeger-agent.observability.svc
JAEGER_AGENT_PORT=6831
JAEGER_SAMPLER_TYPE=probabilistic
JAEGER_SAMPLER_PARAM=0.10
```

Đây là ví dụ cho ứng dụng dùng Jaeger client tương thích với các biến đó và một Agent v1 có listener tương ứng. Không đặt các biến này vào container Jaeger v2 rồi kỳ vọng chúng bật OTLP receiver hoặc tạo pipeline. Khi chuyển ứng dụng sang OpenTelemetry SDK, cần đổi cấu hình exporter và propagation theo giao thức mới.

## 4. Cấu hình server Jaeger v1 khác cấu hình SDK

Jaeger v1 có các binary hoặc mode như all-in-one, Agent, Collector và Query. Server được cấu hình bằng command-line flags, file cấu hình hoặc biến môi trường được binary/entrypoint hỗ trợ. Các thiết lập này điều khiển storage backend, listener, collector, query và thành phần server tương ứng.

Một số tên biến môi trường thường gặp trong cách đóng gói Jaeger v1 gồm:

| Biến ví dụ | Vai trò server thường gặp |
|---|---|
| `SPAN_STORAGE_TYPE` | Chọn loại storage span, ví dụ memory hoặc Elasticsearch tùy phiên bản/bản đóng gói |
| `ES_SERVER_URLS` | Endpoint Elasticsearch trong cấu hình storage tương ứng |
| `COLLECTOR_OTLP_ENABLED` | Bật/tắt tiếp nhận OTLP ở các bản Jaeger v1 hỗ trợ tùy chọn này |
| `QUERY_BASE_PATH` | Đặt base path cho Query UI/API trong cách triển khai hỗ trợ |

Đây là các ví dụ phụ thuộc phiên bản và cách đóng gói; không phải danh sách biến server ổn định dùng chung cho Jaeger v2. Tên biến, mặc định và khả năng hỗ trợ cần được xác nhận theo tài liệu Jaeger v1 đúng phiên bản. Đặc biệt, biến `SPAN_STORAGE_TYPE` không phải biến OpenTelemetry SDK và không đặt nơi ứng dụng để cấu hình sampler.

### Ví dụ cấu hình Jaeger v1 và nơi đặt biến

Trong một ví dụ all-in-one Jaeger v1 dùng memory storage, biến `SPAN_STORAGE_TYPE=memory` được truyền vào container server. Biến này chọn backend lưu span cho server. Ở phía ứng dụng, `JAEGER_SERVICE_NAME` hoặc các biến client khác được truyền vào container ứng dụng để client SDK đọc.

```text
Container ứng dụng                     Container Jaeger v1
-------------------                    -------------------
JAEGER_SERVICE_NAME=order-service       SPAN_STORAGE_TYPE=memory
JAEGER_AGENT_HOST=jaeger-agent          ES_SERVER_URLS=... (nếu dùng ES)
JAEGER_SAMPLER_TYPE=probabilistic       COLLECTOR_OTLP_ENABLED=... (nếu hỗ trợ)
       |                                         ^
       | Jaeger client protocol                  |
       +-----------------------------------------+
```

Nếu đặt `SPAN_STORAGE_TYPE` vào container ứng dụng, Jaeger client không vì thế chuyển storage của server. Nếu đặt `JAEGER_AGENT_HOST` vào container server, server không tự biết ứng dụng nào cần gửi đến đâu; biến này chủ yếu được client đọc.

## 5. Jaeger v2 dùng cấu hình component, không phải cấu hình server v1

Jaeger v2 được xây dựng trên OpenTelemetry Collector. Cấu hình server mô tả các component và pipeline: receiver tiếp nhận OTLP, processor xử lý span, exporter ghi storage, extension cung cấp query và storage backend. Tệp YAML được truyền vào tiến trình Jaeger v2 bằng tùy chọn cấu hình của binary, ví dụ `--config=/etc/jaeger/config.yaml`.

Ví dụ rút gọn về cấu hình backend v2:

```yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
  jaeger_query:
    storage:
      traces: local

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

Ví dụ trên minh họa ranh giới cấu hình; component có sẵn và schema chi tiết phụ thuộc bản Jaeger v2 được triển khai. Memory storage chỉ phù hợp thử nghiệm. Với backend production, cấu hình endpoint, xác thực, TLS, index/schema, retention và các extension cần thiết theo tài liệu backend.

Đặt các biến môi trường `OTEL_*` ở ứng dụng để SDK export đến receiver đã mở. Đặt cấu hình receiver, exporter, storage và query trong tệp cấu hình Jaeger v2. Nếu cần thay đổi endpoint theo môi trường, có thể dùng biến môi trường để cung cấp giá trị cho cấu hình nếu cơ chế substitution của bản Collector/Jaeger đang dùng hỗ trợ; biến vẫn phải được tham chiếu rõ trong YAML. Việc tồn tại biến trong container tự nó không làm thay đổi component.

## 6. Bảng chuyển đổi khi di trú từ Jaeger client sang OpenTelemetry

Di trú không phải lúc nào cũng là thay tên biến một-một. Giao thức truyền, mô hình sampling và resource attributes có thể khác nhau.

| Cấu hình Jaeger client cũ | Hướng cấu hình OpenTelemetry thường dùng | Lưu ý di trú |
|---|---|---|
| `JAEGER_SERVICE_NAME` | `OTEL_SERVICE_NAME` | Đặt service name ở resource; kiểm tra SDK có autoconfigure không |
| `JAEGER_TAGS` | `OTEL_RESOURCE_ATTRIBUTES` hoặc resource builder trong code | Chuẩn hóa key/value và phân biệt resource attribute với span attribute |
| `JAEGER_AGENT_HOST` + `JAEGER_AGENT_PORT` | `OTEL_EXPORTER_OTLP_ENDPOINT` + `OTEL_EXPORTER_OTLP_PROTOCOL` | Chuyển từ Agent protocol legacy sang OTLP endpoint; cần cấu hình receiver OTLP ở backend |
| `JAEGER_ENDPOINT` | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` hoặc endpoint chung | Kiểm tra HTTP path, protocol và TLS; không sao chép URL nếu khác giao thức |
| `JAEGER_SAMPLER_TYPE` | `OTEL_TRACES_SAMPLER` | Tên và hành vi sampler không hoàn toàn tương đương |
| `JAEGER_SAMPLER_PARAM` | `OTEL_TRACES_SAMPLER_ARG` | Ý nghĩa tham số phụ thuộc sampler được chọn |
| `JAEGER_REPORTER_MAX_QUEUE_SIZE` | `OTEL_BSP_MAX_QUEUE_SIZE` nếu SDK dùng BatchSpanProcessor | Không bảo đảm cùng ngữ nghĩa hoặc mặc định |
| `JAEGER_REPORTER_FLUSH_INTERVAL` | `OTEL_BSP_SCHEDULE_DELAY` nếu SDK hỗ trợ | Cần đo độ trễ và throughput sau khi chuyển |

Không thay thế cơ học biến `JAEGER_*` bằng `OTEL_*` trong mọi deployment. Hãy xác định chương trình nào đọc biến, transport hiện tại, nơi thực hiện sampling và SDK có hỗ trợ biến chuẩn tương ứng không. Một số ứng dụng cần thay instrumentation library hoặc cấu hình code trước khi biến môi trường mới có tác dụng.

### Các bước di trú có kiểm soát

1. Kiểm kê ứng dụng đang dùng Jaeger client library hay OpenTelemetry SDK; ghi rõ phiên bản và cách khởi tạo.
2. Xác định đích export hiện tại: Agent v1, Collector HTTP endpoint hay một gateway khác.
3. Cấu hình OTLP receiver và endpoint mạng ở Jaeger v2.
4. Cấu hình OpenTelemetry SDK để đặt service/resource, exporter, protocol, sampler và propagator.
5. Kiểm tra trace ID được truyền xuyên dịch vụ và các span xuất hiện trong cùng trace.
6. So sánh sampling, queue, batch, retry và độ trễ export trước/sau di trú.
7. Chuyển từng service theo nhóm nhỏ; theo dõi lỗi export và số span được nhận trước khi chuyển toàn bộ.
8. Loại bỏ biến Jaeger client cũ sau khi xác nhận không còn process nào sử dụng chúng.

## 7. Ví dụ đặt biến đúng nơi trong Docker Compose

Ví dụ sau minh họa hai service riêng: ứng dụng cấu hình OpenTelemetry SDK, còn Jaeger v2 nhận OTLP và phục vụ query. File cấu hình Jaeger được mount vào container backend.

```yaml
services:
  jaeger:
    image: jaegertracing/jaeger:2
    command: ["--config=/etc/jaeger/config.yaml"]
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    volumes:
      - ./jaeger.yaml:/etc/jaeger/config.yaml:ro

  order-service:
    image: example/order-service:dev
    environment:
      OTEL_SERVICE_NAME: order-service
      OTEL_RESOURCE_ATTRIBUTES: deployment.environment.name=local,service.version=dev
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
      OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4317
      OTEL_TRACES_SAMPLER: parentbased_traceidratio
      OTEL_TRACES_SAMPLER_ARG: "1.0"
      OTEL_PROPAGATORS: tracecontext,baggage
    depends_on:
      - jaeger
```

Ví dụ giả định ứng dụng có OpenTelemetry SDK hỗ trợ các biến trên, Jaeger YAML bật OTLP gRPC ở `0.0.0.0:4317`, và hai service ở cùng Compose network. `depends_on` chỉ điều khiển thứ tự khởi động container ở mức cơ bản; nó không bảo đảm Jaeger đã sẵn sàng nhận OTLP. Ứng dụng cần retry export hoặc chờ health check phù hợp. Tỷ lệ `1.0` chỉ thích hợp cho local test với lưu lượng nhỏ; không dùng mặc định này cho hệ thống production có lưu lượng lớn.

Trong Compose, ứng dụng dùng hostname service `jaeger` để kết nối nội bộ. Host port mapping `127.0.0.1:4317:4317` phục vụ truy cập từ host; container ứng dụng không cần dùng `localhost:4317` vì `localhost` bên trong container trỏ về chính container ứng dụng.

## 8. Ví dụ đặt biến đúng nơi trong Kubernetes

Trong Kubernetes, biến SDK nên nằm trong Pod template của ứng dụng. ConfigMap hoặc Secret dùng để cung cấp giá trị cấu hình theo môi trường. Service Jaeger expose receiver OTLP; container Jaeger đọc file cấu hình riêng.

Ví dụ phần cấu hình container ứng dụng:

```yaml
containers:
  - name: order-service
    image: example/order-service:1.8.0
    env:
      - name: OTEL_SERVICE_NAME
        value: order-service
      - name: OTEL_EXPORTER_OTLP_PROTOCOL
        value: grpc
      - name: OTEL_EXPORTER_OTLP_ENDPOINT
        value: http://jaeger-collector.observability.svc:4317
      - name: OTEL_TRACES_SAMPLER
        value: parentbased_traceidratio
      - name: OTEL_TRACES_SAMPLER_ARG
        value: "0.10"
      - name: OTEL_PROPAGATORS
        value: tracecontext,baggage
```

Service `jaeger-collector` cần trỏ đến Pod có OTLP receiver đang lắng nghe trên cổng tương ứng. Nếu dùng namespace khác, tên DNS và namespace phải được điều chỉnh. Không đặt các biến `OTEL_*` này trong Pod query chỉ vì đó là nơi có UI; chúng phải được đọc bởi SDK của ứng dụng tạo span.

Với Jaeger server, khai báo receiver trong YAML và mount cấu hình vào Pod. Các biến nhạy cảm như password hoặc token nên lấy từ Secret, sau đó tham chiếu bằng cơ chế cấu hình được hỗ trợ. Không đưa credential vào `OTEL_EXPORTER_OTLP_HEADERS` dưới dạng literal trong file manifest công khai hoặc repository.

## 9. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Ứng dụng không gửi span | SDK không đọc env, exporter chưa được khởi tạo hoặc sai endpoint | Xem log ứng dụng, SDK autoconfiguration và exporter error |
| Jaeger không mở cổng OTLP | Chỉ đặt `OTEL_EXPORTER_OTLP_ENDPOINT` mà chưa khai báo receiver | Kiểm tra Jaeger v2 YAML, listener và Kubernetes Service |
| Ứng dụng dùng `JAEGER_AGENT_HOST` nhưng Jaeger v2 không nhận | Client đang gửi protocol Agent legacy | Chuyển SDK/exporter sang OTLP hoặc dùng gateway tương thích có chủ đích |
| Trace xuất hiện dưới service name không mong muốn | `OTEL_SERVICE_NAME` thiếu, bị code override hoặc resource merge khác dự kiến | Xem resource attributes trong span và cấu hình SDK |
| Chỉ thấy một phần trace | Sampling, propagation hoặc export failure | Kiểm tra sampler, traceparent, queue và collector metrics |
| Jaeger v1 không dùng storage mong muốn | Đặt biến server sai binary/entrypoint hoặc sai phiên bản | Xem startup flags, log và tài liệu đúng bản Jaeger v1 |
| Jaeger v2 báo unknown component | Sao chép cấu hình component từ phiên bản/bản phân phối khác | Xác minh component được build vào image và schema YAML |
| OTLP/HTTP trả 404 | Endpoint path hoặc protocol không khớp | Kiểm tra `/v1/traces`, endpoint signal-specific và listener HTTP |
| OTLP/gRPC không kết nối được | Dùng sai port, DNS, TLS hoặc protocol | Kiểm tra endpoint gRPC, Service targetPort và chứng chỉ |

Khi điều tra, hãy kiểm tra nơi biến được khai báo, process nào đọc biến và log của chính process đó. Một biến xuất hiện trong `docker inspect` hoặc `kubectl describe` chỉ chứng minh runtime đã truyền biến vào container; không chứng minh ứng dụng hoặc Jaeger đã sử dụng nó.

## 10. Quy trình kiểm tra cấu hình từ SDK đến backend

1. **Kiểm tra ứng dụng.** Xác nhận OpenTelemetry SDK được khởi tạo, autoconfiguration được bật và các biến `OTEL_*` có trong đúng container.
2. **Kiểm tra resource.** Xem span có `service.name` và resource attributes như mong muốn không.
3. **Kiểm tra exporter.** Xác nhận endpoint, protocol, TLS, headers và timeout tương ứng với receiver.
4. **Kiểm tra propagation và sampling.** Xác minh trace context đi qua dịch vụ và sampler không loại request ngoài dự kiến.
5. **Kiểm tra Jaeger v2 receiver.** Đọc YAML, log khởi động, listener và Service/port mapping.
6. **Kiểm tra pipeline.** Xác nhận processor và exporter được kích hoạt, không lọc span ngoài chủ đích và storage ghi thành công.
7. **Kiểm tra query.** Tìm theo service, time range và trace ID để xác nhận dữ liệu đã lưu có thể đọc.
8. **Đối chiếu phiên bản.** Nếu còn Jaeger v1 hoặc Jaeger client legacy, kiểm tra chính xác biến nào thuộc client, biến nào thuộc server và binary nào hỗ trợ chúng.

## 11. Nguyên tắc cần nhớ

- `OTEL_*` chủ yếu cấu hình OpenTelemetry SDK trong ứng dụng: resource, exporter, protocol, sampler, propagator và batch processor.
- `JAEGER_*` trong nhiều ứng dụng cũ cấu hình Jaeger client library; không mặc định chúng điều khiển Jaeger server hoặc Jaeger v2.
- Biến server Jaeger v1 như `SPAN_STORAGE_TYPE` hoặc `ES_SERVER_URLS` phụ thuộc binary, phiên bản và cách đóng gói; chúng không phải biến SDK.
- Jaeger v2 dùng cấu hình Collector component/pipeline để khai báo receiver OTLP, processor, storage exporter, storage và query extension.
- Đặt endpoint export ở ứng dụng và cấu hình listener nhận ở backend; hai phía phải khớp protocol, host, port, TLS và network.
- Di trú từ Jaeger client sang OpenTelemetry cần kiểm tra hành vi sampling, resource, propagation, batching và retry; không chỉ đổi tên biến.
- Luôn xác minh process nào đọc biến và xem log/trace thực tế để xác nhận cấu hình có hiệu lực.

Khi hiểu rõ ranh giới giữa SDK, Jaeger server và runtime container, việc cấu hình trở nên dễ kiểm tra hơn. Ứng dụng chịu trách nhiệm tạo và gửi telemetry; Jaeger v2 chịu trách nhiệm nhận, xử lý, lưu và cung cấp dữ liệu; Docker/Kubernetes truyền cấu hình và kết nối các thành phần. Phân chia đúng các lớp này giúp tránh nhầm biến Jaeger v1 với biến OpenTelemetry, đồng thời làm cho quá trình di trú và chẩn đoán lỗi có căn cứ rõ ràng.
