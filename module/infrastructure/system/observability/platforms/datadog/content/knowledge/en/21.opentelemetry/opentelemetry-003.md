# Datadog Distribution of OpenTelemetry Collector và DDOT

Khi ứng dụng đã phát OpenTelemetry, đội vận hành cần chọn một đường nhận, xử lý và gửi telemetry tới Datadog. Collector nằm giữa ứng dụng và backend, nên quyết định này ảnh hưởng đến cấu hình pipeline, metadata, độ tin cậy, khả năng nâng cấp và phạm vi hỗ trợ.

Bài học thuộc chương **OpenTelemetry** của module Datadog, tập trung vào DDOT Collector và cách đặt nó trong kiến trúc quan sát. Bạn sẽ phân biệt distribution với protocol/SDK, đọc pipeline traces–metrics–logs và kiểm chứng dữ liệu từ ứng dụng tới Datadog.

Tài liệu sản phẩm thay đổi theo thời gian. Tại thời điểm đối chiếu **29/11/2026**, Datadog dùng DDOT cho bộ thành phần OpenTelemetry do Datadog xây dựng/hỗ trợ, đồng thời phân biệt DDOT Collector với Collector chạy cùng Datadog Agent.

## 1. DDOT là gì trong bối cảnh OpenTelemetry?

Datadog OpenTelemetry, viết tắt DDOT, là tập các thành phần OpenTelemetry do Datadog xây dựng và hỗ trợ. Có thể lựa chọn SDK và Collector từng phần; việc chọn DDOT Collector không bắt buộc ứng dụng phải thay sang DDOT SDK cùng lúc. [Nguồn: OpenTelemetry in Datadog](https://docs.datadoghq.com/opentelemetry/).

Trong các hướng dẫn dùng tên “Datadog Distribution of OpenTelemetry Collector”, trọng tâm là **distribution của Collector**: một binary/image đóng gói một tập components và tích hợp được chọn.

Phân biệt các khái niệm:

| Khái niệm | Vai trò |
| --- | --- |
| OpenTelemetry API/SDK | Tạo và xử lý telemetry trong ứng dụng |
| OTLP | Protocol truyền telemetry |
| OpenTelemetry Collector | Process nhận, xử lý và export dữ liệu |
| Collector distribution | Bản đóng gói Collector với tập components cụ thể |
| DDOT Collector | Bản Collector do Datadog xây dựng và duy trì |
| Datadog Exporter | Component gửi telemetry tới Datadog |
| Datadog Connector | Component tính trace metrics từ spans |

Không dùng OTLP và DDOT như hai từ đồng nghĩa. Một upstream SDK có thể gửi OTLP tới DDOT Collector; một DDOT SDK cũng có thể gửi tới upstream Collector trong các tổ hợp được hỗ trợ.

## 2. Phân biệt DDOT Collector với Agent's Collector

Tài liệu hiện tại mô tả các đường triển khai khác nhau:

| Đường | Đặc điểm |
| --- | --- |
| DDOT Collector | Collector triển khai bằng công cụ OpenTelemetry trên Kubernetes; hiện Preview |
| Agent's Collector | OpenTelemetry Collector chạy cùng Datadog Agent như process riêng |
| Agent OTLP endpoint | Agent nhận OTLP trực tiếp, không phải pipeline Collector do bạn cấu hình |
| Upstream Collector | Distribution upstream hoặc bản build khác của đội |
| Direct OTLP ingest | Gửi tới intake OTLP phù hợp, không có Collector ở giữa |

Datadog mô tả Agent's Collector là process riêng chạy cạnh Agent, trong khi Agent OTLP endpoint là khả năng nhận OTLP của Agent. [Nguồn: Send OpenTelemetry Data Through the Datadog Agent](https://docs.datadoghq.com/opentelemetry/setup/agent/).

DDOT Collector trong hướng dẫn hiện tại được xây dựng/hỗ trợ bởi Datadog và ở trạng thái Preview; đường triển khai được hướng dẫn là Kubernetes. [Nguồn: DDOT Collector](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/).

Vì thế, khi đọc một bài hướng dẫn cũ hoặc một manifest đang chạy, hãy ghi rõ:

```text
Tên image/binary:
Version:
Chạy độc lập hay cùng Agent:
Công cụ quản lý:
Nguồn cấu hình:
Đường OTLP từ ứng dụng:
Exporter đích:
```

Không chỉ ghi “đang dùng DDOT” rồi suy rằng mọi deployment có cùng cổng, chart values hoặc tính năng.

## 3. Đặt Collector ở đâu trong kiến trúc?

Một kiến trúc ứng dụng đơn giản:

```text
Ứng dụng đã instrument
  - traces
  - metrics
  - logs nếu SDK/đường logs đã cấu hình
         |
         | OTLP
         v
DDOT Collector
  receiver -> processors -> exporter
         |
         v
Datadog
```

Datadog Agent có thể chạy cùng hạ tầng để cung cấp những khả năng khác như integrations hoặc các tính năng cần Agent. Khuyến nghị chạy Agent không có nghĩa phải gửi cùng telemetry ứng dụng qua cả Agent và Collector. [Nguồn: DDOT architecture và Agent](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/).

Một mô hình cần vẽ rõ hơn khi triển khai Kubernetes:

```text
Application pod
     |
     v
Collector theo topology đã chọn
     |
     +--> Datadog Exporter --> Datadog

Datadog Agent
     +--> các integrations/features được giao riêng
```

Nếu một Collector theo node và một gateway cùng tồn tại, cần xác định mỗi tầng làm gì. Không tự thêm một tầng chỉ vì có sẵn chart; mỗi tầng thêm một điểm cấu hình, resource budget và đường chẩn đoán.

## 4. Distribution quyết định components có thể dùng

Cấu hình có nhắc một processor không có nghĩa binary đang chạy chứa processor đó.

DDOT có danh sách receivers, processors, exporters, connectors và extensions được đóng gói theo release. Datadog có phạm vi hỗ trợ khác nhau cho components được hỗ trợ, community và custom components. [Nguồn: Included components](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/#included-components), [Support levels](https://docs.datadoghq.com/opentelemetry/compatibility/#support-levels).

Trước khi chuyển một config upstream sang DDOT, kiểm kê:

| Nhóm | Ví dụ loại chức năng |
| --- | --- |
| Receiver | OTLP, Prometheus, file logs, host/kubelet data |
| Processor | Batch, memory control, resource attributes, transform/filter |
| Exporter | Datadog, OTLP tới một backend khác |
| Connector | Trace metrics hoặc routing giữa pipelines |
| Extension | Health, storage hoặc chức năng hỗ trợ theo bản build |

Đối chiếu với **release đang chọn**, không chỉ danh sách mới nhất trên website. Image DDOT và version upstream components không có cùng cách đánh số; xem release manifest thay vì suy từ con số giống nhau.

Nếu thiếu component, lựa chọn có thể là thay thiết kế, dùng distribution phù hợp hoặc build bản mở rộng theo hướng dẫn. Việc thêm component tùy chỉnh cũng cần đánh giá lại phạm vi hỗ trợ và quy trình nâng cấp.

## 5. Đọc cấu trúc pipeline chuẩn

Collector có các khối cấu hình riêng và chỉ dùng component khi nó được tham chiếu trong pipeline/service tương ứng. Thứ tự processors trong pipeline là một phần của hành vi xử lý. [Nguồn: OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/).

Mô hình:

```text
receivers:
  khai báo cách nhận dữ liệu

processors:
  khai báo các bước xử lý

connectors:
  nối/chuyển dữ liệu giữa pipelines

exporters:
  khai báo đích gửi

service.pipelines:
  lắp các components thành đường đi thực tế
```

Một receiver OTLP có thể nhận nhiều signals, nhưng mỗi signal vẫn cần pipeline phù hợp. Có trace trong Datadog chưa chứng minh metrics hoặc logs đã được nối đường gửi.

Tương tự, khai báo exporter mà quên đưa vào pipeline không tạo ra đường export. Khi điều tra, theo dõi từ receiver qua từng bước tới exporter cho **từng signal**.

## 6. Datadog Exporter và Connector làm hai việc khác nhau

Datadog Exporter gửi traces, metrics và logs tới Datadog. Datadog Connector tính trace metrics từ spans và đưa kết quả sang metrics pipeline. [Nguồn: Configure the Datadog Exporter and Connector](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/datadog_exporter/).

Có thể hình dung:

```text
OTLP traces
    |
    v
Traces pipeline
    +--> Datadog Exporter: spans
    |
    +--> Datadog Connector
              |
              v
         Trace metrics
              |
              v
         Metrics pipeline
              |
              v
         Datadog Exporter
```

Connector không gửi bản sao trace sang Datadog như một trace exporter thứ hai. Trong nhánh này, nó tạo dữ liệu metrics từ spans.

Nếu thêm sampling trước Connector, số spans mà Connector nhìn thấy có thể thay đổi. Cần thiết kế vị trí tính metrics theo mục tiêu, thay vì thêm sampling vào mọi pipeline rồi kỳ vọng số liệu requests/errors/latency giữ nguyên.

Một service có traces nhưng thiếu hoặc sai trace metrics cần kiểm tra Connector, spans đầu vào, semantic attributes và metrics pipeline, không chỉ API key.

## 7. Cấu hình minh họa cho ba signals

Ví dụ dưới đây mô tả **pipeline nhận OTLP ứng dụng**. Nó không thay thế toàn bộ manifest triển khai DDOT, cấu hình hostname/infrastructure hoặc RBAC của Kubernetes.

Các giá trị batch/memory là tham số lab để đọc cấu hình, không phải sizing chuẩn cho mọi workload:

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
    limit_mib: 256
    spike_limit_mib: 64

  batch:
    timeout: 5s
    send_batch_size: 100
    send_batch_max_size: 200

connectors:
  datadog/connector:
    traces:
      compute_top_level_by_span_kind: true
      peer_tags_aggregation: true
      compute_stats_by_span_kind: true

exporters:
  datadog:
    api:
      key: ${env:DD_API_KEY}
      site: ${env:DD_SITE}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog, datadog/connector]

    metrics:
      receivers: [otlp, datadog/connector]
      processors: [memory_limiter, batch]
      exporters: [datadog]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
```

Hướng dẫn DDOT Kubernetes dùng Connector trong traces/metrics pipelines và các tùy chọn tính stats phù hợp. [Nguồn: DDOT Kubernetes pipelines](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/kubernetes/).

Đọc cấu hình theo từng phần:

- `otlp` nhận HTTP hoặc gRPC theo cổng đã chọn.
- `memory_limiter` đặt ngưỡng xử lý trong Collector; không phải cam kết process không bao giờ vượt một mức RAM.
- `batch` gom dữ liệu trước khi gửi.
- `datadog/connector` nhận spans từ traces và đưa trace metrics sang metrics.
- `datadog` gửi tới site bằng API key được cấp qua môi trường.
- Pipeline logs chỉ nhận **OTLP logs**; nó chưa tail stdout/file.

Endpoint `0.0.0.0` lắng nghe trên các interfaces của Collector. Khi triển khai, giới hạn đường mạng theo topology dự kiến; đây không phải yêu cầu mở OTLP công khai ra Internet.

Không ghi API key trực tiếp vào file cấu hình dùng chung. Deployment cần cấp `DD_API_KEY`, `DD_SITE` và các metadata cần thiết theo hướng dẫn đã chọn.

## 8. Cấu hình SDK: protocol và endpoint phải khớp

Với SDK hỗ trợ các biến chuẩn tương ứng, một cấu hình định hướng:

```text
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=lab,service.version=otel-lab-v1
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://<COLLECTOR_HOST>:4318
```

Thay Collector host theo đường kết nối thực tế: node-local endpoint, Service hoặc gateway của topology đã chọn.

OTLP exporter có endpoint chung và endpoints theo signal; với HTTP, quy tắc thêm đường dẫn signal khác nhau giữa các loại biến. Ví dụ endpoint traces riêng cần xét đường dẫn `/v1/traces` theo cấu hình SDK. [Nguồn: OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

Các lỗi thường gặp:

| Sai lệch | Hệ quả cần kiểm tra |
| --- | --- |
| HTTP/protobuf gửi vào gRPC port | Lỗi protocol/kết nối |
| Endpoint bị thêm path hai lần | Gửi sai URL |
| SDK chỉ bật traces | Metrics/logs pipeline không có đầu vào |
| Host sai trong container | Ứng dụng gửi tới loopback của chính nó |
| Chưa flush khi process kết thúc | Batch cuối chưa tới Collector |
| Sai service/env/version | Dữ liệu tới nhưng khó tìm hoặc bị chia nhóm |

Cấu hình một receiver logs không tự làm logger hiện tại phát OTLP logs. Cần chọn SDK logging pipeline hoặc file/container log receiver phù hợp, rồi tránh gửi cùng event qua hai đường.

## 9. Kubernetes deployment cần nhiều hơn nội dung pipeline

Theo hướng dẫn hiện tại, DDOT Collector có thể được triển khai bằng OpenTelemetry Operator hoặc OpenTelemetry Collector Helm chart. Các ví dụ node-level có OTLP ports, metadata và quyền truy cập cần thiết cho phần thu được bật. [Nguồn: Install the DDOT Collector on Kubernetes](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/kubernetes/).

Trước khi triển khai, ghi:

```text
Collector image và version:
Operator/chart version:
Topology:
Namespace:
OTLP exposure:
ServiceAccount/RBAC:
Secret cấp API key/site:
Hostname/node identity:
Receivers hạ tầng được bật:
Resource requests/limits:
Nguồn cấu hình và cách cập nhật:
```

Với image, chọn tag đã kiểm chứng; không dùng `latest` làm bằng chứng có thể tái hiện.

Việc đổi image trong resource không tự cấu hình Secret, hostname, ports hoặc log mounts. Nếu thêm file/container log collection hoặc host metrics, kiểm tra thêm quyền đọc và metadata của chính phần đó.

Một cấu hình pipeline ứng dụng chỉ gồm OTLP có thể dùng để học đường dữ liệu, nhưng chưa xác nhận các dashboard host/container sẽ đầy đủ.

## 10. Metadata quyết định dữ liệu có liên kết được hay không

Các resource attributes quan trọng:

| Attribute OpenTelemetry | Ý nghĩa |
| --- | --- |
| `service.name` | Service tạo telemetry |
| `deployment.environment.name` | Môi trường triển khai |
| `service.version` | Phiên bản ứng dụng |
| Host/container/Kubernetes attributes | Liên kết về hạ tầng tương ứng |

Datadog ánh xạ các thuộc tính service/environment/version theo semantic conventions sang unified service tags. [Nguồn: OpenTelemetry metadata in Datadog](https://docs.datadoghq.com/opentelemetry/).

Không upsert cùng `service.name` cho mọi telemetry trong một Collector nhận dữ liệu nhiều service. Cách đó có thể xóa danh tính nguồn vốn đã đúng.

Hostname cũng cần nhất quán giữa Collector, Agent và các tầng node/gateway. Không gán hostname của gateway làm host ứng dụng chỉ vì gateway là nơi export cuối. [Nguồn: Hostname and Tagging](https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/).

Khi kiểm chứng, chọn một trace, metric và log của cùng service lab rồi đối chiếu tags. Có đủ ba tín hiệu trong ba màn hình khác nhau chưa chứng minh chúng có identity đúng để điều tra xuyên tín hiệu.

## 11. DDOT không tự làm mọi tính năng Datadog trở nên tương đương

Khả năng sử dụng một feature phụ thuộc tổ hợp SDK, route Collector/Agent, runtime và các thành phần liên quan.

Datadog có ma trận compatibility theo SDK và destination; một số features cần Agent chạy cùng. Dữ liệu OTLP tới được backend không đồng nghĩa mọi feature của Datadog SDK đều xuất hiện tự động. [Nguồn: Datadog and OpenTelemetry Compatibility](https://docs.datadoghq.com/opentelemetry/compatibility/).

Một bảng yêu cầu của đội có thể là:

| Nhu cầu | Bằng chứng cần xác nhận |
| --- | --- |
| Distributed traces | Parent–child và service chain đúng |
| Trace metrics | Requests/errors/latency trong phạm vi dự kiến |
| Logs correlation | Context IDs và identity đúng |
| Host/container correlation | Metadata và nguồn hạ tầng phù hợp |
| Profiling/debugging/DB features | Tổ hợp SDK/Agent/Collector nằm trong ma trận hỗ trợ |
| Export tới backend khác | Exporter và pipeline tương ứng đã được thử |

Không chọn Collector chỉ dựa vào việc nó có OTLP receiver. Cần xem những tính năng mà đội thực sự sử dụng và trách nhiệm vận hành từng tầng.

Tương tự, một component community có trong binary không tự mang cùng phạm vi hỗ trợ với component Datadog-supported.

## 12. Chuyển từ upstream Collector sang DDOT

Một lộ trình an toàn về mặt kỹ thuật:

1. Lưu image/config hiện tại và consumer phụ thuộc.
2. Liệt kê mọi component trong pipelines/extensions.
3. Đối chiếu chúng với DDOT release định dùng.
4. Bổ sung environment/Secret/hostname theo hướng dẫn DDOT.
5. Validate cấu hình bằng binary/image được chọn.
6. Chạy một phạm vi lab hoặc canary có dữ liệu kiểm soát.
7. So sánh signals, metadata và Collector health.
8. Mở rộng hoặc quay lại image/config trước dựa trên kết quả.

Hướng dẫn migration hiện mô tả chuyển image và giữ pipeline config khi các components phù hợp; exporter có thể giữ nguyên. Nó cũng có điều kiện cấp API key và hostname cho Collector, kể cả một số cấu hình pipeline không dùng Datadog Exporter. [Nguồn: Migrate to the DDOT Collector](https://docs.datadoghq.com/opentelemetry/migrate/upstream_to_ddot_collector/).

“Chỉ đổi image” vì vậy mô tả phần thay distribution, không loại bỏ bước kiểm tra trước chuyển đổi.

Không đổi đồng thời SDK, sampling, naming convention và Collector distribution nếu mục tiêu ban đầu là đánh giá DDOT. Khi nhiều lớp cùng đổi, khó giải thích nguyên nhân của dữ liệu thiếu hoặc metric thay đổi.

## 13. Theo dõi chính Collector như một service thu thập

Collector healthy không chỉ có nghĩa pod ở trạng thái Running.

Cần quan sát:

| Ranh giới | Bằng chứng |
| --- | --- |
| Receiver | Dữ liệu được nhận hoặc bị từ chối |
| Processors | Filter/drop, memory pressure hoặc lỗi xử lý |
| Exporter | Thành công, lỗi gửi, queue và retry nếu hỗ trợ/cấu hình |
| Process | CPU, memory, restart/OOM |
| Dữ liệu đích | Traces/metrics/logs đúng identity trong Datadog |

OpenTelemetry Collector có internal telemetry cho việc quan sát hoạt động của chính nó. Tên và cấu hình cụ thể cần được đối chiếu với release. [Nguồn: Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/).

Khi intake lỗi, đừng chỉ tăng batch size. Payload quá lớn, queue đầy, API/site sai hoặc network lỗi cần được tách riêng.

Collector cũng không phải bảo đảm giao dữ liệu đúng một lần. Hành vi retry, queue và persistence phụ thuộc exporter/cấu hình. Cần đánh giá mất dữ liệu hoặc gửi lặp theo workload, thay vì giả định thêm một Collector là tự có mọi cơ chế bền vững.

## 14. Tránh thu và gửi trùng khi Agent cùng tồn tại

Một số đường trùng phổ biến:

```text
Ứng dụng OTLP logs -> DDOT -> Datadog
Ứng dụng stdout -> Agent tail -> Datadog
```

Nếu đó là cùng log event, bạn có thể có hai bản dữ liệu ngoài chủ đích.

Các trường hợp khác:

- Collector và Agent cùng thu một bộ host/container metrics tương đương.
- SDK gửi traces qua hai exporters về cùng Datadog organization.
- Hai Collector instances cùng scrape một target mà chưa thiết kế HA/deduplication.
- Tail sampling/filter được đặt ở nhiều tầng làm tập dữ liệu khó giải thích.

Lập bảng trách nhiệm:

| Tín hiệu | Nguồn đo | Đường gửi chính | Đường không dùng hoặc có mục đích riêng |
| --- | --- | --- | --- |
| App traces | SDK đã chọn | DDOT Collector | Ghi rõ |
| App metrics | SDK đã chọn | DDOT Collector | Ghi rõ |
| App logs | OTLP hoặc file/container | Một đường đã chọn | Ghi rõ |
| Host/container metrics | Agent hoặc receiver phù hợp | Theo thiết kế | Ghi rõ |

Chỉ nhìn tổng log count hoặc biểu đồ metrics không đủ chứng minh không trùng. Dùng dữ liệu lab có định danh, biết số lần phát và kiểm tra cả đường thu.

## 15. Bài thực hành: xác nhận một đường DDOT

Chuẩn bị môi trường Kubernetes lab đáp ứng hướng dẫn DDOT hiện hành. Bài này không yêu cầu bật thêm mọi receiver hạ tầng; tập trung trước vào OTLP ứng dụng.

### Bước 1 — Chốt bản triển khai

Ghi image/version, Operator/chart, config và các environment variables cần thiết. So khớp components của pipeline với distribution.

Dùng cơ chế validate của image/binary hoặc deployment tooling được chọn. Cấu hình parse được chưa thay thế phép thử end-to-end.

### Bước 2 — Tạo telemetry có kiểm soát

Dùng một ứng dụng lab đã instrument để phát:

- Một trace có span con.
- Một metric với giá trị/đơn vị đã biết.
- Một log có context của trace, nếu đường logs đã cấu hình.

Gắn service `orders-api`, env `lab`, version `otel-lab-v1` và một mã run ở những tín hiệu phù hợp. Không dùng Trace ID hoặc mã run ngẫu nhiên làm metric tag.

### Bước 3 — Theo dõi dữ liệu đi qua Collector

Xác nhận receiver nhận đúng protocol. Kiểm tra lỗi processors/exporter và identity của Collector. Nếu không có dữ liệu đầu vào, quay lại SDK/network trước khi đổi exporter.

### Bước 4 — Kiểm chứng tại Datadog

| Signal | Điều cần xác nhận |
| --- | --- |
| Trace | Resource, service chain, parent–child và time range |
| Metric | Tên sau mapping, type, unit, tags và giá trị phù hợp |
| Log | Nội dung, service/env/version và correlation context |
| Trace metrics | Connector hoạt động và metrics pipeline có dữ liệu |
| Infrastructure | Metadata đúng nếu phần này thuộc phạm vi lab |

Không ghi PASS cho logs chỉ vì trace đã thấy. Cũng không đòi collector tự tạo logs từ logger chưa được nối đường thu.

### Bước 5 — Thử một lỗi có giới hạn

Trong cấu hình lab, chọn một lỗi như endpoint/protocol không khớp hoặc một component không có trong image, rồi quan sát dấu hiệu chẩn đoán.

Khôi phục trước khi thử tình huống tiếp theo. Không cần dùng API key thật sai trong log hoặc đưa secrets vào output để kiểm tra exporter.

### Bước 6 — Lưu kết quả và trạng thái cuối

```text
SDK và version:
Collector distribution/image/version:
Topology:
OTLP endpoint/protocol:
Components:
Signals đã kiểm chứng:
Metadata:
Collector health:
Consumer/dashboard cần theo dõi:
Giới hạn còn lại:
Cấu hình cuối:
```

## 16. Chẩn đoán nhanh và tự đánh giá

| Triệu chứng | Kiểm tra ưu tiên |
| --- | --- |
| Collector không start | Component không có, config schema hoặc env bắt buộc thiếu |
| App báo lỗi OTLP | Endpoint, protocol, DNS và network |
| Có trace nhưng thiếu trace metrics | Connector và metrics pipeline |
| Có metrics nhưng tags sai | Resource attributes và mapping |
| Có trace nhưng thiếu logs | Logger/exporter logs hoặc receiver file/container |
| Host identity khó khớp | Node/gateway metadata và Agent topology |
| Dữ liệu tăng sau khi thêm Agent | Đường thu/send trùng |
| Đổi image rồi dashboard lệch | Component/mapping/version và consumer phụ thuộc |
| Pod Running nhưng dữ liệu ngừng | Receiver/exporter/internal telemetry |
| Feature nâng cao thiếu | Compatibility của SDK + Collector + Agent |

Hãy giải thích: DDOT Collector khác OTLP receiver của Agent thế nào; vì sao SDK và Collector là hai lựa chọn riêng; Datadog Connector tạo gì; và điều kiện nào phải kiểm tra trước khi đổi distribution.

Bạn đã đạt mục tiêu khi vẽ được đường đi của từng signal, chỉ ra trách nhiệm của Collector/Agent và chứng minh dữ liệu đúng tới Datadog. Khi đó, DDOT trở thành một lựa chọn triển khai có thể đánh giá và vận hành, thay vì chỉ một image mới trong manifest.