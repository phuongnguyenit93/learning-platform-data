# Nền tảng OpenTelemetry Collector bên trong Jaeger v2

## Mục tiêu và bối cảnh

Jaeger v2 được xây dựng trên framework của OpenTelemetry Collector. Vì vậy, cấu hình Jaeger v2 sử dụng mô hình component và pipeline quen thuộc của Collector: receiver tiếp nhận telemetry, processor xử lý dữ liệu, exporter chuyển dữ liệu đến đích, còn extension bổ sung dịch vụ hỗ trợ cho tiến trình. Jaeger bổ sung các component riêng để lưu trace, cung cấp API truy vấn và giao diện Jaeger UI.

Hiểu lớp nền tảng này giúp người vận hành đọc cấu hình Jaeger v2 theo luồng xử lý thực tế, xác định component nào chịu trách nhiệm khi ingest hoặc query thất bại, và biết khi nào cần một OpenTelemetry Collector độc lập ở phía trước Jaeger. Đây là kiến thức kiến trúc cho module `OBSERVABILITY_TRACING_TOOLING_JAEGER`: Jaeger v2 nhận trace qua OpenTelemetry/OTLP, quản lý pipeline xử lý, storage và truy vấn để hỗ trợ phân tích span, sampling, quan hệ dịch vụ, triển khai Kubernetes và chẩn đoán mất dữ liệu.

## Jaeger v2 kế thừa điều gì từ OpenTelemetry Collector?

OpenTelemetry Collector là một tiến trình thu thập, xử lý và chuyển tiếp telemetry. Collector được tổ chức quanh các component có vòng đời rõ ràng và các pipeline theo loại tín hiệu. Jaeger v2 dùng framework đó làm nền tảng chạy, đồng thời đóng gói các component cần thiết cho chức năng backend tracing của Jaeger.

Framework Collector đảm nhiệm các phần nền tảng như:

- Đọc cấu hình và tạo các component được khai báo.
- Quản lý vòng đời khởi động, chạy và dừng component.
- Kết nối receiver, processor, exporter và connector thành pipeline.
- Chuyển dữ liệu telemetry qua các component theo thứ tự đã cấu hình.
- Cung cấp cơ chế vận hành và telemetry nội bộ của tiến trình Collector.

Jaeger đảm nhiệm các phần chuyên biệt cho tracing như tiếp nhận trace, lưu trace vào storage, truy vấn trace và cung cấp Jaeger UI. Trong Jaeger v2, các chức năng này được tích hợp vào mô hình component của Collector. Nhờ vậy, một tiến trình Jaeger có thể vừa chạy pipeline nhận OTLP, vừa dùng exporter lưu trace và extension cung cấp API truy vấn.

Điểm cần phân biệt là **Jaeger v2 là một bản phân phối Collector được tùy biến cho backend tracing**. Nó không đồng nghĩa với việc mọi bản phân phối OpenTelemetry Collector đều có đầy đủ component Jaeger, và cũng không có nghĩa Jaeger v2 tự động chứa mọi component trong hệ sinh thái Collector Contrib. Một component chỉ dùng được nếu binary đang chạy đã được đóng gói component đó.

## Mô hình component của Collector

Collector chia pipeline thành các loại component với trách nhiệm khác nhau. Mỗi loại có một vị trí trong luồng dữ liệu hoặc trong vòng đời tiến trình.

| Component | Vai trò | Ví dụ trong kiến trúc Jaeger v2 |
|---|---|---|
| Receiver | Nhận telemetry từ ứng dụng hoặc hệ thống khác và đưa vào pipeline | `otlp` nhận trace qua OTLP/gRPC hoặc OTLP/HTTP |
| Processor | Biến đổi, lọc, giới hạn hoặc lấy mẫu dữ liệu trong pipeline | `memory_limiter`, `attributes`, `filter`, `tail_sampling`, `batch` nếu được đóng gói |
| Exporter | Gửi telemetry ra khỏi pipeline đến một backend hoặc hệ thống khác | `jaeger_storage_exporter` ghi span vào storage mà Jaeger quản lý |
| Connector | Nối hai pipeline; hoạt động như exporter ở pipeline nguồn và receiver ở pipeline đích | Dùng khi cần chuyển dữ liệu giữa các pipeline hoặc tạo tín hiệu dẫn xuất |
| Extension | Bổ sung dịch vụ hoặc chức năng cho tiến trình, không nằm giữa từng batch span | `jaeger_storage`, `jaeger_query` và các extension vận hành phù hợp |

### Receiver: điểm vào của dữ liệu

Receiver là nơi pipeline nhận telemetry. Receiver có thể lắng nghe một endpoint mạng như OTLP/gRPC hoặc OTLP/HTTP, đọc dữ liệu từ một nguồn khác hoặc nhận dữ liệu được đẩy từ component nội bộ. Receiver chỉ có tác dụng khi được khai báo và được tham chiếu trong pipeline tương ứng.

Với ứng dụng instrument bằng OpenTelemetry SDK, luồng phổ biến là SDK export span bằng OTLP đến receiver `otlp` của Jaeger v2. Receiver có thể bật cả hai giao thức hoặc chỉ bật giao thức mà ứng dụng sử dụng. Cổng mặc định thường gặp là `4317` cho gRPC và `4318` cho HTTP; endpoint thực tế có thể được thay đổi trong cấu hình.

Receiver không quyết định trace sẽ được lưu vào backend nào. Nó chỉ đưa dữ liệu vào pipeline; các processor và exporter tiếp theo quyết định dữ liệu được xử lý và chuyển đi đâu.

### Processor: xử lý span trước khi lưu

Processor nhận dữ liệu từ receiver hoặc component trước nó, áp dụng chính sách rồi chuyển kết quả đến component tiếp theo. Thứ tự processor trong danh sách cấu hình có ý nghĩa vì mỗi processor nhìn thấy dữ liệu đã được component trước xử lý.

Một số mục đích thường gặp:

- Giới hạn bộ nhớ và bảo vệ tiến trình trước lưu lượng tăng đột biến.
- Chuẩn hóa hoặc bổ sung thuộc tính resource/span, chẳng hạn metadata Kubernetes.
- Xóa hoặc biến đổi thuộc tính nhạy cảm trước khi dữ liệu rời khỏi ranh giới tin cậy.
- Lọc span không cần thiết theo điều kiện đã xác định.
- Thực hiện tail sampling để giữ trace dựa trên thông tin thu được sau khi span đến Collector.
- Gom batch để giảm overhead khi export.

Ví dụ, một pipeline có thể giới hạn bộ nhớ trước, áp dụng quy tắc sampling hoặc lọc, sau đó gom batch trước khi ghi dữ liệu. Khi dùng tail sampling, cần định tuyến span cùng `trace_id` đến cùng sampler instance hoặc cùng shard; nếu các span của một trace đi đến nhiều instance, quyết định sampling có thể dựa trên trace không đầy đủ. Khi thay đổi thứ tự processor, hãy đánh giá lại cả tính đúng đắn lẫn hành vi khi quá tải.

### Exporter: điểm ra của dữ liệu

Exporter chuyển dữ liệu đã qua processor đến backend hoặc hệ thống tiếp theo. Với Jaeger v2, `jaeger_storage_exporter` là component ghi span vào backend được khai báo trong extension storage của Jaeger.

Exporter cũng có thể gửi telemetry đến một hệ thống khác nếu binary có component tương ứng. Tuy nhiên, exporter chỉ tồn tại trong bản phân phối khi nó được đóng gói; việc thêm tên component vào YAML không cài đặt component mới vào binary.

Đường ghi storage cần được thiết kế theo yêu cầu độ bền. Một batch có thể được đưa vào hàng đợi trước khi thao tác ghi backend hoàn tất. Nếu yêu cầu xác nhận ingest phải phản ánh kết quả ghi storage, cần hiểu chính xác hành vi queue, retry và cơ chế chờ kết quả của exporter đang dùng. Không nên mặc định rằng một phản hồi thành công từ receiver đồng nghĩa trace đã được ghi bền vững vào storage.

### Connector: nối các pipeline

Connector kết nối hai pipeline Collector. Ở pipeline nguồn, nó nhận dữ liệu như một exporter; ở pipeline đích, nó cung cấp dữ liệu như một receiver. Connector hữu ích khi cần tách xử lý theo mục đích hoặc chuyển đổi dữ liệu giữa các pipeline mà không cần một dịch vụ mạng trung gian.

Connector không thay thế receiver OTLP hay Jaeger storage exporter trong luồng ghi trace cơ bản. Nếu chỉ cần nhận OTLP và lưu trace, một pipeline traces đơn giản thường đủ. Chỉ thêm connector khi có yêu cầu rõ ràng về việc nối pipeline hoặc tạo tín hiệu dẫn xuất.

### Extension: chức năng gắn với vòng đời tiến trình

Extension bổ sung dịch vụ cho Collector, ví dụ health check, profiling, authentication hoặc chức năng đặc thù của bản phân phối. Extension không nằm trong chuỗi xử lý từng span như processor. Một extension cần được khai báo trong phần `extensions` và thường phải được bật trong `service.extensions` để framework khởi động nó.

Trong Jaeger v2, các extension riêng đóng vai trò quan trọng:

- **`jaeger_storage`:** khai báo backend lưu trace và cấu hình truy cập backend. Các component Jaeger khác tham chiếu backend thông qua tên đã đặt ở đây.
- **`jaeger_query`:** cung cấp API truy vấn và Jaeger UI, sử dụng backend trace được cấu hình trong storage extension.
- **Extension cho remote sampling:** khi được binary hỗ trợ và bật trong cấu hình, cung cấp API để SDK lấy chính sách sampling tập trung.

Tên backend là bí danh cấu hình. Exporter và query phải tham chiếu cùng backend đã khai báo; nếu tên không khớp, đường ghi hoặc đường đọc có thể không khởi động được hoặc không truy cập đúng dữ liệu.

## Pipeline trong Collector framework

Pipeline là đường xử lý telemetry theo một signal type. Collector có thể tổ chức pipeline cho traces, metrics hoặc logs tùy component và bản phân phối. Jaeger tập trung vào tracing; việc một tiến trình có thể chạy framework Collector không có nghĩa Jaeger tự động trở thành metrics backend hoặc log backend đầy đủ.

Một pipeline traces thường gồm ba danh sách:

1. `receivers`: các nguồn đưa span vào pipeline.
2. `processors`: các bước xử lý span theo thứ tự khai báo.
3. `exporters`: các đích nhận dữ liệu sau xử lý.

Sơ đồ luồng cơ bản:

```mermaid
flowchart LR
    SDK[OpenTelemetry SDK] -->|OTLP| R[Receiver]
    R --> P1[Processor 1]
    P1 --> P2[Processor 2]
    P2 --> P3[Processor 3]
    P3 --> E[Jaeger storage exporter]
    E --> DB[(Trace storage)]
    DB --> Q[Jaeger query extension]
    Q --> UI[Jaeger UI / Query API]
```

Một cấu hình component không tự động có nghĩa component đã chạy. Framework cần biết component nào thuộc pipeline, extension nào phải khởi động và component có tồn tại trong binary hay không. Phần `service` liên kết các khai báo rời rạc thành graph thực thi.

### Cách đọc tên component và instance

Trong cấu hình Collector, tên component thường có dạng `type` hoặc `type/name`. Phần trước dấu `/` là loại component; phần sau là tên instance tùy chọn. Ví dụ `otlp` và `otlp/edge` cùng chỉ loại receiver OTLP nhưng là hai instance cấu hình khác nhau.

Pipeline tham chiếu đến đúng định danh instance đã khai báo. Nếu khai báo `otlp/edge` nhưng pipeline tham chiếu `otlp`, framework không tự suy ra hai tên là một. Cần giữ nhất quán giữa các khóa trong phần receiver/processor/exporter và các tham chiếu trong `service.pipelines`.

## Cấu hình Jaeger v2 theo mô hình Collector

Ví dụ sau nhận trace qua OTLP, xử lý bằng batch processor và ghi vào in-memory storage. Đây là cấu hình minh họa cho môi trường học tập; dữ liệu trong memory không bền vững qua lần khởi động lại.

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
    trace_storage: demo_store

extensions:
  jaeger_storage:
    backends:
      demo_store:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: demo_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đọc cấu hình theo từng lớp:

- `receivers.otlp` khai báo receiver nhận trace. Hai protocol được bật ở endpoint riêng.
- `processors.batch` khai báo bước gom span trước khi export.
- `exporters.jaeger_storage_exporter` ghi span vào backend có bí danh `demo_store`.
- `extensions.jaeger_storage` khai báo backend `demo_store` với kiểu memory.
- `extensions.jaeger_query` cấu hình query đọc trace từ chính backend `demo_store`.
- `service.extensions` yêu cầu framework khởi động hai extension.
- `service.pipelines.traces` nối receiver, processor và exporter thành đường xử lý traces.

Tên `demo_store` ở exporter và query phải trùng với tên backend trong `jaeger_storage`. Nếu exporter ghi vào backend A nhưng query đọc backend B, dữ liệu có thể được ingest mà người dùng không tìm thấy trong UI.

Ví dụ trên có `batch` processor để minh họa cấu trúc pipeline. Khi thiết kế yêu cầu durability nghiêm ngặt, cần xem xét cơ chế xác nhận và queue của exporter; processor batch tiêu chuẩn có thể xác nhận sau khi đưa dữ liệu sang xử lý nền, trước khi storage hoàn tất ghi. Hãy áp dụng hướng dẫn durability của phiên bản Jaeger đang chạy thay vì sao chép cấu hình học tập vào production.

## Vòng đời thực thi của một cấu hình

Khi Jaeger v2 khởi động với file cấu hình, framework Collector đọc cấu hình, xác định component và instance, tạo component từ các factory có trong binary, rồi kết nối chúng thành pipeline và extension. Sau khi cấu hình được chấp nhận, tiến trình khởi động các dịch vụ và receiver cần thiết. Khi dừng, framework điều phối việc đóng component để chúng có cơ hội flush hoặc giải phóng tài nguyên theo hành vi hỗ trợ.

Có thể hình dung vòng đời ở mức khái quát như sau:

```mermaid
flowchart TD
    A[Đọc file cấu hình] --> B[Phân tích component và instance]
    B --> C{Component có trong binary?}
    C -->|Không| X[Khởi động thất bại: unknown component]
    C -->|Có| D[Kiểm tra tham chiếu và pipeline]
    D --> E{Cấu hình hợp lệ?}
    E -->|Không| Y[Khởi động thất bại: lỗi cấu hình]
    E -->|Có| F[Tạo component và kết nối pipeline]
    F --> G[Khởi động extension và receiver]
    G --> H[Nhận và xử lý telemetry]
    H --> I[Dừng có điều phối / flush]
```

Đây là mô hình khái quát để đọc lỗi, không phải mô tả mọi chi tiết nội bộ của từng phiên bản framework. Thứ tự chính xác và khả năng graceful shutdown phụ thuộc component cùng phiên bản được đóng gói.

## Component riêng của Jaeger trong kiến trúc

Collector cung cấp framework xử lý telemetry tổng quát. Jaeger bổ sung các component giúp pipeline trở thành backend truy vết.

| Thành phần Jaeger | Nơi tham gia | Trách nhiệm |
|---|---|---|
| `jaeger_storage` | Extension | Định nghĩa backend trace và cấu hình kết nối/lưu trữ. |
| `jaeger_storage_exporter` | Exporter trong traces pipeline | Ghi span đã qua xử lý vào backend được chọn. |
| `jaeger_query` | Extension | Phục vụ Query API và Jaeger UI từ backend trace. |
| Remote sampling extension tương ứng | Extension, nếu bản phân phối hỗ trợ và cấu hình bật | Phục vụ cấu hình sampling tập trung cho SDK. |

Nhờ tách storage khỏi query và ingest, Jaeger có thể sử dụng cùng một backend cho đường ghi và đường đọc. Trong triển khai mở rộng, vai trò collector và query có thể chạy thành các workload riêng, nhưng chúng vẫn phải dùng cấu hình storage tương thích và truy cập cùng dữ liệu cần thiết.

## Jaeger v2 và OpenTelemetry Collector độc lập

Một câu hỏi thường gặp là đã có Jaeger v2 thì có cần triển khai thêm OpenTelemetry Collector riêng hay không. Câu trả lời phụ thuộc vào chức năng trung gian mà hệ thống cần.

| Tiêu chí | Jaeger v2 nhận OTLP trực tiếp | Collector độc lập phía trước Jaeger |
|---|---|---|
| Sơ đồ triển khai | Ứng dụng → Jaeger v2 | Ứng dụng → Collector → Jaeger v2 |
| Thành phần xử lý | Pipeline tích hợp trong Jaeger | Pipeline trung gian độc lập, sau đó Jaeger tiếp tục ingest |
| Phù hợp khi | Luồng nhận và lưu trace tương đối đơn giản | Cần chuẩn hóa, enrich, filter, tail sampling, định tuyến hoặc gửi nhiều backend |
| Vận hành | Ít tầng và ít hop mạng hơn | Thêm workload, cấu hình, queue và điểm cần giám sát |
| Mở rộng | Scale Jaeger theo năng lực ingest/query/storage | Có thể scale tầng xử lý telemetry độc lập với backend Jaeger |

Collector độc lập có thể chạy dạng agent/DaemonSet gần ứng dụng hoặc gateway Deployment tập trung. Agent phù hợp với thu thập gần workload và metadata node/pod; gateway phù hợp với xử lý tập trung, routing hoặc tail sampling. Nếu có tail sampling, cần phân phối span theo `trace_id` để tất cả span của một trace được xử lý cùng nhau.

Không nên thêm một Collector chỉ vì Jaeger v2 sử dụng Collector framework. Jaeger v2 đã có pipeline tiếp nhận và xử lý bên trong. Thêm tầng riêng khi nó giải quyết một nhu cầu vận hành cụ thể như che dữ liệu, enrichment, buffering, fan-out hoặc quản lý chính sách telemetry chung cho nhiều backend.

## Mở rộng component và giới hạn của bản phân phối

Framework Collector được thiết kế theo component factory. Một binary được xây dựng từ danh sách component đã chọn. Bởi vậy, tài liệu về Collector có thể mô tả một receiver hoặc exporter mà binary Jaeger v2 cụ thể không chứa.

Khi cần component mới:

1. Xác định loại component, signal type và phiên bản tương thích với framework mà Jaeger v2 đang dùng.
2. Kiểm tra component có nằm trong bản phân phối Jaeger hiện tại hay không.
3. Nếu không có, đánh giá khả năng dùng một OpenTelemetry Collector distribution khác ở phía trước hoặc xây dựng bản phân phối tùy chỉnh theo cơ chế builder được hỗ trợ.
4. Kiểm tra tương thích giữa component, cấu hình, storage và phiên bản Collector framework.
5. Triển khai thử ở môi trường kiểm thử, xác minh pipeline khởi động, nhận dữ liệu, xử lý lỗi và dừng có kiểm soát.

Không thể cài thêm component chỉ bằng cách thêm một block YAML. Nếu framework không tìm thấy factory tương ứng, cấu hình sẽ thất bại khi tạo component. Trong môi trường production, cần quản lý image và phiên bản binary như một phần của thay đổi kiến trúc.

## Chẩn đoán lỗi cấu hình và pipeline

Khi Jaeger v2 không khởi động hoặc trace không xuất hiện, hãy kiểm tra theo lớp component thay vì thay đổi nhiều phần cùng lúc.

| Triệu chứng | Lớp cần kiểm tra | Nguyên nhân thường gặp |
|---|---|---|
| `unknown component` hoặc không tìm thấy factory | Component registry/binary | Component chưa được đóng gói trong image hoặc sai tên type. |
| Receiver không lắng nghe endpoint | Receiver và service pipeline | Receiver chưa được tham chiếu trong pipeline, protocol chưa bật hoặc bind endpoint sai. |
| Pipeline báo thiếu component | Tham chiếu trong `service.pipelines` | Tên instance không khớp với khóa khai báo component. |
| Span đến receiver nhưng không tới exporter | Processor chain | Filter loại span, sampling quyết định drop, hoặc processor báo lỗi. |
| Exporter không khởi tạo được | Exporter và storage extension | Sai bí danh backend, backend chưa khai báo hoặc component không có trong binary. |
| Ingest có vẻ thành công nhưng UI không tìm thấy trace | Storage và query extension | Query trỏ sang backend khác, time range sai hoặc dữ liệu đã hết retention. |
| Query API/UI không sẵn sàng | Extension và endpoint query | `jaeger_query` chưa được bật, cấu hình storage sai hoặc cổng/service chưa được công bố. |
| Dữ liệu mất khi restart | Storage backend | Dùng in-memory storage hoặc volume/backend không bền vững. |
| Dữ liệu giảm khi tải tăng | Receiver, processor, exporter và backend | Queue đầy, memory limit, back-pressure, retry hoặc storage quá tải. |

### Quy trình điều tra theo đường đi dữ liệu

1. **Kiểm tra cấu hình và binary:** xác nhận component type có trong image, tên instance nhất quán và YAML đúng cấu trúc.
2. **Kiểm tra receiver:** xác nhận cổng, protocol, TLS, DNS/Service và log nhận OTLP.
3. **Kiểm tra pipeline:** xác nhận pipeline `traces` tham chiếu đúng receiver, processor và exporter; đọc từng policy filter/sampling.
4. **Kiểm tra storage exporter:** xem lỗi ghi, retry, queue, back-pressure và backend alias.
5. **Kiểm tra storage:** xác nhận backend còn hoạt động, đủ dung lượng và dữ liệu chưa hết retention.
6. **Kiểm tra query:** xác nhận `jaeger_query` đọc đúng backend, UI/API truy cập đúng endpoint và time range phù hợp.
7. **Gửi trace kiểm soát:** tạo một request có thể nhận diện, theo dõi qua log/metric của từng tầng rồi tìm trace trong Jaeger.

Nếu cần định vị tầng làm rơi dữ liệu, hãy so sánh số span được receiver nhận, số span sau processor và số span exporter ghi thành công. Các metric nội bộ của Collector/Jaeger, log component và health check có thể hỗ trợ xác định điểm nghẽn. Tên metric cụ thể có thể thay đổi theo phiên bản, nên cần xem telemetry được phát ra từ image đang chạy.

## Triển khai trên Kubernetes

Trong Kubernetes, mô hình component của Jaeger v2 không thay đổi: receiver, processor, exporter và extension vẫn được cấu hình trong tiến trình. Kubernetes cung cấp cách đóng gói, cấp mạng, cấu hình và lưu trữ cho tiến trình đó.

Một triển khai đơn giản có thể chạy Jaeger v2 như một workload nhận OTLP trực tiếp từ ứng dụng. Với hệ thống lớn hơn, có thể tách collector và query thành các workload để scale độc lập. Nếu có OpenTelemetry Collector riêng, nó có thể chạy dạng DaemonSet hoặc gateway Deployment tùy yêu cầu xử lý.

Các điểm cần xác định:

- **Config:** mount file cấu hình vào Pod hoặc quản lý qua cơ chế Operator/Helm được phiên bản sử dụng hỗ trợ. Thay đổi ConfigMap cần có chiến lược rollout để tiến trình nạp cấu hình mới.
- **Service:** chỉ expose các cổng OTLP mà ứng dụng cần; giới hạn quyền truy cập Query API/UI theo chính sách mạng nội bộ.
- **Storage:** dùng backend bền vững bên ngoài vòng đời Pod hoặc volume có đặc tính phù hợp. In-memory storage chỉ dành cho thử nghiệm.
- **Secrets:** lưu credential và TLS material trong Kubernetes Secret hoặc hệ thống quản lý bí mật tương ứng; không nhúng thông tin nhạy cảm vào YAML công khai.
- **Resources:** đặt CPU/memory requests và limits dựa trên lưu lượng, kích thước span, queue và processor được bật.
- **Health:** cấu hình readiness/liveness/startup probe dựa trên endpoint hỗ trợ của image; theo dõi log và telemetry nội bộ của Collector/Jaeger.
- **Scaling:** scale collector theo ingest và query theo tải đọc; nếu tail sampling, đảm bảo phân phối theo trace ID và đủ bộ nhớ cho cửa sổ chờ.

Sơ đồ tham khảo:

```mermaid
flowchart TB
    subgraph APPS[Application workloads]
        A1[checkout Pod / OTel SDK]
        A2[payment Pod / OTel SDK]
    end
    subgraph OBS[Observability namespace]
        OTEL[Optional OTel Collector agent/gateway]
        J[Jaeger v2 Collector pipeline]
        Q[Jaeger query extension / UI]
    end
    DB[(Persistent trace storage)]
    A1 -->|OTLP| OTEL
    A2 -->|OTLP| OTEL
    OTEL -->|OTLP| J
    A1 -. direct OTLP when no separate Collector .-> J
    A2 -. direct OTLP when no separate Collector .-> J
    J -->|jaeger_storage_exporter| DB
    Q --> DB
```

Đây là sơ đồ lựa chọn kiến trúc. Khi ứng dụng gửi trực tiếp đến Jaeger, bỏ tầng Collector độc lập; không cấu hình đồng thời hai đường gửi cho cùng một span nếu không có chủ đích, vì có thể tạo dữ liệu trùng.

## Những nguyên tắc cần giữ khi vận hành

- Đọc Jaeger v2 như một bản phân phối chạy trên Collector framework: cấu hình component và pipeline quyết định luồng xử lý.
- Receiver nhận dữ liệu; processor biến đổi hoặc quyết định giữ/bỏ; exporter chuyển dữ liệu; connector nối pipeline; extension cung cấp dịch vụ gắn với tiến trình.
- `jaeger_storage`, `jaeger_storage_exporter` và `jaeger_query` là các thành phần kết nối pipeline Collector với backend tracing của Jaeger.
- Một component chỉ dùng được khi binary đang chạy có factory của component đó.
- `service.pipelines` và `service.extensions` là nơi bật các component đã khai báo; chỉ có block cấu hình component chưa đủ để nó tham gia tiến trình.
- Ingest thành công không nhất thiết đồng nghĩa dữ liệu đã được ghi bền vững; cần hiểu queue, retry và xác nhận ghi storage.
- Jaeger v2 có thể nhận OTLP trực tiếp; thêm Collector riêng khi cần chính sách hoặc xử lý trung gian rõ ràng.
- Trên Kubernetes, phải kiểm tra đồng thời config, endpoint, storage, tài nguyên, health và khả năng phân phối trace khi tail sampling.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): kiến trúc Jaeger v2 và vai trò các tiến trình.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình component, storage, query và pipeline.
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): queue, xác nhận ghi và giới hạn durability.
- [OpenTelemetry Collector – Architecture](https://opentelemetry.io/docs/collector/architecture/): mô hình receiver, processor, exporter, connector và extension.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): cấu trúc cấu hình pipeline và service.
- [OpenTelemetry Collector – Components](https://opentelemetry.io/docs/collector/components/): phân loại component và cách sử dụng.
