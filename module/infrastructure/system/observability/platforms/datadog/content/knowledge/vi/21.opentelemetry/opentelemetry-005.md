# Xuất dữ liệu từ upstream Collector sang Datadog

## 1. Mục tiêu học tập

OpenTelemetry Collector có thể nhận telemetry từ ứng dụng, xử lý theo pipeline rồi xuất tới Datadog bằng component phù hợp. Trong kiến trúc này, ứng dụng giữ đường gửi OpenTelemetry, còn Collector chịu trách nhiệm tiếp nhận, chuyển đổi và vận chuyển theo cấu hình.

Điểm dễ nhầm là “đã chạy Collector” không có nghĩa binary có Datadog exporter, mọi signal đã có pipeline hoặc dữ liệu đã mang đúng định danh. Cần kiểm tra từng chặng từ ứng dụng tới kết quả trong Datadog.

Sau bài này, bạn có thể:

- Chọn distribution hoặc build Collector có các component cần thiết.
- Đọc cấu hình receiver, processor, exporter và pipeline theo từng signal.
- Dùng biến môi trường cho API key và site thay vì ghi secret vào cấu hình.
- Chọn endpoint phù hợp với topology cùng transport OTLP.
- Kiểm chứng service, env, version, loại metrics và log-trace correlation sau export.
- Điều tra lỗi nhận/gửi, giới hạn bộ nhớ và hành vi khi kết nối gián đoạn.

Cấu hình cần được xác nhận theo đúng version distribution và Datadog exporter đang sử dụng. Không coi một ví dụ lab là cấu hình production cho mọi tải, runtime hoặc tính năng Datadog.

## 2. Kiến trúc và trách nhiệm

```mermaid
flowchart LR
    A[Ứng dụng tạo telemetry] --> B[OTLP exporter của ứng dụng]
    B --> C[OTLP receiver trong Collector]
    C --> D[Processors theo signal]
    D --> E[Datadog exporter]
    E --> F[Datadog intake và sản phẩm liên quan]
```

Ở từng chặng:

| Thành phần | Trách nhiệm |
|---|---|
| Instrumentation/SDK ứng dụng | Tạo dữ liệu, context, resource và chọn dữ liệu theo cấu hình |
| OTLP exporter | Gửi signal tới endpoint Collector |
| Receiver | Nhận protocol/transport được bật |
| Processors | Xử lý dữ liệu theo thứ tự cấu hình |
| Datadog exporter | Ánh xạ và xuất dữ liệu theo khả năng component |
| Datadog | Nhận, phân tích, lưu và phục vụ tính năng theo điều kiện sản phẩm |

Datadog exporter không chỉ là một tên đích OTLP bất kỳ. Cần dùng schema cấu hình và cơ chế gửi của chính exporter đó. Một endpoint dành cho ứng dụng gửi OTLP vào Collector khác với site hoặc intake mà exporter sử dụng để gửi ra.

Collector cũng không tự instrument ứng dụng. Nếu nguồn không tạo span hoặc không gửi logs, một pipeline hợp lệ không tự phát sinh chúng.

## 3. Upstream core, contrib và distribution

OpenTelemetry Collector có nhiều distribution và cách build. Bộ component trong binary quyết định loại receiver, processor và exporter nào có thể dùng.

Trước khi cấu hình, ghi:

```text
Tên distribution và binary:
Version thực tế:
OTLP receiver có sẵn không:
Memory limiter và batch processor có sẵn không:
Datadog exporter có sẵn không:
Component nào được hỗ trợ cho từng signal:
```

Không mặc định binary upstream core có mọi component trong hệ sinh thái. Một distribution chứa các component contrib hoặc một custom build có thể được dùng khi có Datadog exporter cùng các thành phần cần thiết. Cần kiểm tra danh sách component của đúng artifact.

Có source code exporter trong một repository không chứng minh binary đang chạy đã chứa nó. Nếu khởi động báo unknown exporter type hoặc unknown component, kiểm tra distribution trước khi sửa API key hay network.

Khi nâng version, đối chiếu thay đổi schema và hành vi component. Không chỉ đổi image tag rồi giữ nguyên mọi giả định về mapping hoặc giới hạn.

## 4. Điều kiện đầu vào

Cần chuẩn bị:

- Ứng dụng có instrumentation/SDK và biết signal nào thực sự được gửi.
- Collector có các component cần dùng và tài nguyên phù hợp cho lab.
- Đường mạng ứng dụng tới receiver.
- API key Datadog phù hợp cho việc gửi dữ liệu của tổ chức.
- Site Datadog đúng với tổ chức đang dùng.
- Quyền truy cập để kiểm tra dữ liệu nhận được.
- Định danh service, môi trường và version được thống nhất.

Không nhầm API key dùng cho intake với application key dùng cho các thao tác API khác. Không đưa key vào source, log chẩn đoán hoặc ảnh cấu hình chia sẻ.

Trong kiến trúc này, Collector giữ thông tin xác thực gửi tới Datadog. Ứng dụng gửi tới receiver không cần được cấp cùng API key Datadog chỉ vì nó dùng OpenTelemetry. Nếu receiver có xác thực riêng, đó là lớp cấu hình khác cần thiết kế theo topology.

## 5. Cấu hình lab trên cùng máy

Ví dụ sau minh họa Collector nhận OTLP gRPC và HTTP trên loopback, xử lý memory limiter rồi batch, sau đó dùng Datadog exporter cho ba signal.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  datadog:
    api:
      site: ${env:DD_SITE}
      key: ${env:DD_API_KEY}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
```

Các giá trị bộ nhớ, batch và timeout chỉ để minh họa lab. Cần xác nhận schema cùng signal support của đúng version và điều chỉnh theo giới hạn process/container. Không coi `limit_mib` là bảo đảm tổng RSS tuyệt đối không bao giờ vượt giá trị đó.

Ví dụ không có cấu hình xác thực/TLS cho receiver vì chỉ minh họa kết nối loopback trên cùng máy. Khi ứng dụng ở máy, pod hoặc network khác, phải thiết kế listener và bảo vệ đường kết nối phù hợp; không chỉ sao chép bind rộng rồi coi là hoàn tất.

Nếu chưa dùng một signal, có thể bắt đầu bằng pipeline cần thiết trong lab và thêm từng phần khi có nguồn dữ liệu. Khai báo pipeline logs không làm stdout tự biến thành OTLP log records.

## 6. Vì sao khai báo component chưa đủ?

Trong mô hình cấu hình Collector, component được khai báo và component được tham chiếu trong pipeline là hai điều khác nhau. Một exporter khai báo ở `exporters` nhưng không được pipeline sử dụng không tự nhận dữ liệu.

Ví dụ cần kiểm tra:

```text
Traces có pipeline dùng OTLP receiver không?
Pipeline đó có tham chiếu Datadog exporter không?
Metrics và logs có pipeline riêng tương ứng không?
Tên instance component có khớp chính xác giữa khai báo và tham chiếu không?
```

Thứ tự processors cũng có ý nghĩa. Memory limiter được đặt sớm để tham gia kiểm soát áp lực theo cơ chế component; batch được đặt sau trong ví dụ để gom dữ liệu trước export. Thêm processor lọc hoặc sửa resource cần hiểu ảnh hưởng đến dữ liệu trước khi gửi.

Không dùng một kết quả traces thành công để đánh dấu metrics/logs đã hoạt động. Các pipeline cùng chạy trong một process nhưng có dữ liệu, lỗi và semantics riêng.

## 7. API key và site bằng biến môi trường

Ví dụ cấu hình dùng `${env:DD_SITE}` và `${env:DD_API_KEY}` để tham chiếu giá trị do môi trường chạy Collector cung cấp. Cần xác nhận cú pháp thay thế biến được version đang dùng hỗ trợ.

Hợp đồng cấu hình có thể được ghi như sau:

```text
DD_SITE: site của tổ chức, theo định dạng exporter yêu cầu.
DD_API_KEY: secret được cấp qua cơ chế quản lý secret của môi trường.
```

Một site dạng `datadoghq.com` là ví dụ về định dạng site, không phải lựa chọn mặc định cho mọi tổ chức. Không tự thêm scheme hoặc đường dẫn intake nếu trường cấu hình yêu cầu site theo schema khác.

Đảm bảo biến tồn tại trong chính process Collector. Đặt biến ở terminal này không chứng minh service manager, container hoặc process được khởi động từ nơi khác nhận nó.

Khi chẩn đoán, xác nhận sự hiện diện và nguồn secret theo cách cho phép, không in giá trị. Không đặt key thật vào lệnh minh họa, issue hoặc nội dung log. Thay key theo cơ chế quản lý secret nếu cần, đồng thời hiểu process có cần reload/restart theo cách triển khai không.

## 8. Ứng dụng phải gửi đúng receiver và transport

Với một SDK hỗ trợ các biến cấu hình tương ứng, ví dụ logic cho lab HTTP có thể là:

```text
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=checkout-42,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
```

Đây là ví dụ cho ứng dụng cùng máy với listener lab. Cần kiểm tra runtime/SDK dùng biến nào, cách cấu hình theo từng signal và ánh xạ environment của exporter hiện tại. Không coi snippet này là cách tự bật mọi instrumentation hoặc tự thu logs của mọi ngôn ngữ.

Nếu ứng dụng dùng gRPC, phải chọn transport và endpoint tương thích với receiver gRPC. Không chỉ đổi port trong khi exporter vẫn dùng protocol khác.

Các endpoint theo từng signal có thể có quy tắc path khác với endpoint chung theo SDK. Đọc cấu hình hiệu lực để tránh gửi tới đường dẫn sai. Một HTTP health check thành công cũng không chứng minh receiver đã nhận đúng payload OTLP.

## 9. Topology quyết định ý nghĩa của localhost

| Bố trí | Điều cần nhớ |
|---|---|
| Ứng dụng và Collector cùng host/network namespace | Loopback có thể phù hợp với bố trí đó |
| Hai container network riêng | Localhost của ứng dụng không tự là Collector |
| Collector sidecar | Phải xác nhận cách chia sẻ network thực tế |
| Collector gateway ở nơi khác | Dùng địa chỉ có thể route, thiết kế TLS/xác thực và giới hạn truy cập |

Nếu cần bind receiver ngoài loopback, chọn địa chỉ theo kiến trúc và chính sách mạng. `0.0.0.0` là lắng nghe trên các interface tương ứng, không phải một địa chỉ đích để ứng dụng dùng thay hostname Collector.

Kiểm tra cả hai chặng:

```text
Ứng dụng → Collector receiver.
Collector exporter → Datadog site/intake phù hợp.
```

Một chặng hoạt động không chứng minh chặng kia hoạt động. Proxy hoặc firewall của Collector gửi ra ngoài có thể khác hoàn toàn đường nội bộ ứng dụng gửi vào.

## 10. Định danh sau ánh xạ

Mục tiêu là profiles, traces, metrics và logs có thể được đối chiếu theo workload, dù không phải tất cả signal đều qua cùng Collector.

Với dữ liệu OpenTelemetry, kiểm tra resource thực tế:

| Ý nghĩa | Ví dụ nguồn cần xem | Kết quả cần xác nhận |
|---|---|---|
| Service logic | `service.name` | Dịch vụ xuất hiện dưới tên mong muốn |
| Version phần mềm | `service.version` | Có thể phân biệt artifact triển khai |
| Môi trường | Attribute theo semantic convention/version đang dùng | Env trong Datadog được ánh xạ đúng |
| Instance/host/container | Resource metadata phù hợp | Không gộp hoặc nhận diện sai tài nguyên |

Tên attribute môi trường có thể khác giữa các semantic convention hoặc quy tắc hỗ trợ. Không mặc định mọi alias đều được exporter nhận như nhau. Kiểm tra dữ liệu sau mapping.

Đặt `service.name` ở một span attribute không tự tương đương đặt resource service. Một processor ghi đè resource quá rộng có thể làm mọi ứng dụng dùng cùng tên.

Không dùng pod ID làm service name hoặc request ID làm version. Các thông tin đó có vai trò khác và có thể gây cardinality hoặc phép tổng hợp sai.

## 11. Host metadata và hạ tầng không tự có đầy đủ

Một Collector nhận OTLP ứng dụng chưa tự thu toàn bộ metrics host, container hoặc integration hệ thống. Nếu cần các nguồn đó, phải thiết kế receiver/integration thích hợp và hiểu thành phần nào đang sở hữu việc thu.

Có thể cần resource detection hoặc metadata enrichment theo component được hỗ trợ. Nhưng phải chọn đúng thực thể: host chạy Collector gateway có thể khác host chạy ứng dụng.

Nếu gắn hostname của gateway cho mọi dữ liệu nhận, bạn có thể làm telemetry của nhiều ứng dụng bị quy về sai tài nguyên. Nếu Agent khác đã thu cùng dữ liệu hạ tầng, cần tránh thu trùng và đối chiếu cách định danh.

Vì vậy, không thêm một processor phát hiện host theo thói quen mà chưa hiểu topology. Xác nhận metadata của một bản ghi từ từng nhóm workload trước khi mở rộng.

## 12. Kiểm chứng traces

Tạo một request lab có đường chạy biết trước: entry HTTP, một dependency và một trường hợp exception có kiểm soát.

Kiểm tra trong Datadog:

- Đúng service/env/version.
- Có quan hệ giữa entry và dependency theo semantics mong muốn.
- Operation/resource hoặc route có ý nghĩa, không chứa giá trị biến thiên không cần thiết.
- Duration và lỗi phù hợp với mốc ứng dụng.
- Stack/error attributes được giữ theo nguồn và mapping.
- Context qua các service hoặc async boundary quan trọng không bị tách hoặc nối nhầm.

Collector không tự sửa context đã mất trước khi dữ liệu đến nó. Nếu hai phần thành trace rời, kiểm tra instrumentation và propagator ở ứng dụng, không chỉ exporter.

Không đánh dấu toàn bộ coverage đạt chỉ vì một request có trace. JDBC, messaging, async và custom spans cần case riêng nếu chúng là yêu cầu của hệ thống.

## 13. Kiểm chứng metrics

Chọn một counter và một phép đo phân bố có giá trị biết trước trong lab. Kiểm tra không chỉ việc có điểm dữ liệu mà cả ý nghĩa:

```text
Tên metric sau mapping:
Đơn vị:
Loại và temporality nguồn:
Dimensions/resource:
Cách reset khi restart:
Aggregation/histogram:
Query đang dùng để xem:
```

Một giá trị milliseconds bị đọc như seconds hoặc một counter cumulative được xử lý sai có thể tạo biểu đồ trông hợp lệ nhưng sai kết luận.

Tập runtime metrics từ OpenTelemetry có thể khác nguồn đã dùng trước. Không mặc định dashboard cũ tiếp tục đúng mà không đổi truy vấn hoặc nguồn dữ liệu.

Kiểm soát attributes có cardinality cao như URL thô, user ID hoặc request ID. Nếu thêm processor sửa/lọc dimensions, xác định thông tin bị mất và tác động lên phép tổng hợp trước khi áp dụng toàn bộ.

## 14. Kiểm chứng logs và correlation

Pipeline logs chỉ có dữ liệu khi một nguồn thực sự gửi OTLP logs tới receiver. Logs stdout có thể được thu bằng một đường khác, nhưng đó là cấu hình riêng.

Kiểm tra một bản ghi lab:

- Nội dung, mức độ và timestamp có đúng không?
- Service/env/version có khớp traces không?
- Trường exception/stack có bị cắt hoặc nằm trong chuỗi chưa parse không?
- Trace/span identifiers có được đưa vào record theo cơ chế hỗ trợ không?
- Mapping và pipeline có giữ liên kết đúng không?

Không tự cắt ngắn hoặc đổi định dạng ID bằng chuỗi để ép correlation. Tạo nhiều request và một case async để xác nhận không dính context giữa các lần xử lý.

Một trace có thể không còn tìm được do chính sách thu/lưu dù log còn tồn tại. Ghi rõ giới hạn thay vì coi mọi trường hợp thiếu link là lỗi exporter.

## 15. Batch, memory limiter và áp lực tải

Batch giúp gom dữ liệu theo cơ chế processor và cấu hình, có thể giảm số thao tác gửi. Đổi lại, có thêm thời gian chờ và bộ nhớ trong pipeline. `timeout` không phải cam kết dữ liệu luôn hiển thị trước đúng thời hạn đó; còn network, exporter và backend.

Memory limiter tham gia kiểm soát áp lực bộ nhớ bằng cơ chế của Collector. Nó không tạo năng lực xử lý vô hạn, không thay giới hạn container và không bảo đảm mọi dữ liệu được giữ khi quá tải.

Cần theo dõi:

| Nhóm | Điều cần xem |
|---|---|
| Ingress | Signal và tốc độ dữ liệu vào |
| Process | CPU, bộ nhớ và giới hạn tài nguyên |
| Pipeline | Dữ liệu được xử lý, từ chối/drop hoặc lỗi theo khả năng telemetry nội bộ |
| Export | Kết quả gửi, thời gian, lỗi và backpressure |
| Ứng dụng | Exporter SDK có bị lỗi hoặc ảnh hưởng xử lý không |

Đừng tăng batch hoặc memory limit chỉ để làm lỗi tạm biến mất. Hiểu bottleneck, hạn mức process/container và nhu cầu dữ liệu trước.

## 16. Queue và retry phải theo schema exporter

Không sao chép các trường queue/retry của một exporter khác vào Datadog exporter rồi mặc định chúng được hỗ trợ. Mỗi component/version có schema và cơ chế riêng.

Trước khi dựa vào độ tin cậy, xác nhận:

```text
Có buffer/queue ở đâu?
Giới hạn theo bản ghi, request, bytes hay đơn vị khác?
Retry áp dụng với lỗi nào và trong bao lâu?
Có lưu bền qua restart không, nếu có thì cấu hình ở đâu?
Khi đầy hoặc hết thời hạn, dữ liệu bị xử lý thế nào?
```

Một pipeline có retry không đồng nghĩa exactly-once. Retry, restart hoặc phản hồi không rõ có thể tạo mất hoặc lặp dữ liệu theo tình huống. Không dùng số record nhìn thấy để suy ra tuyệt đối mọi lần thực thi.

Thử gián đoạn ngắn có kiểm soát trong lab nếu độ tin cậy là yêu cầu. Quan sát trạng thái, bộ nhớ, thời gian phục hồi và lượng dữ liệu; đừng thử bằng cách gây mất mạng rộng trên hệ thống dùng chung.

## 17. Sampling và filtering

Dữ liệu có thể bị chọn ở SDK, Collector hoặc backend. Ghi lại tất cả các lớp:

- Sampling ở ứng dụng.
- Processor lọc hoặc quyết định sampling nếu được dùng.
- Dữ liệu mất do quá tải hoặc lỗi gửi.
- Chính sách nhận và lưu của sản phẩm.

Collector không phục hồi spans chưa được ứng dụng gửi. Một tail-sampling pipeline còn cần dữ liệu của trace được tập hợp theo kiến trúc phù hợp, cùng thời gian và bộ nhớ đủ cho quyết định.

Không lọc error attributes hoặc stack chỉ vì chúng làm payload lớn mà chưa đánh giá tác động lên điều tra. Cũng không giữ mọi thuộc tính nhạy cảm chỉ để tránh mất bối cảnh. Chọn dữ liệu có mục tiêu và kiểm tra output sau xử lý.

Số trace truy vấn được không tự bằng tổng request. Dùng metrics hoặc nguồn đếm phù hợp để đánh giá throughput và tỷ lệ lỗi.

## 18. Xác nhận cấu hình và khởi động

Dùng cơ chế kiểm tra cấu hình của binary/version nếu có trước khi đưa vào môi trường thực thi. Nếu dùng lệnh khởi động, trỏ rõ file cấu hình và xác nhận process chạy đúng artifact.

Cần đọc thông tin khởi động để biết:

```text
Có component không được nhận diện không?
Có trường schema không hợp lệ không?
Biến môi trường cần thiết có được giải quyết không?
Listener có bind thành công không?
Pipeline nào thực sự được bật?
Có lỗi xác thực/kết nối khi export không?
```

Không in toàn bộ cấu hình đã nội suy nếu nó chứa key. Thông tin chẩn đoán có thể chứa payload hoặc metadata; chỉ tăng mức chi tiết trong phạm vi phù hợp và dọn sau khi đủ bằng chứng.

Telemetry nội bộ của Collector có thể giúp phân biệt nhận và gửi. Tên metric, endpoint và cấu hình thu nội bộ cần theo version, không dùng một tên hoặc port giả định cho mọi distribution.

## 19. Bảng chẩn đoán theo từng chặng

| Hiện tượng | Kiểm tra đầu tiên |
|---|---|
| Unknown component/exporter | Distribution/build có component và đúng tên instance không |
| Không bind được receiver | Địa chỉ, port đã bị dùng, quyền và network namespace |
| Ứng dụng báo gửi lỗi | Endpoint, transport, path, TLS và khả năng route |
| Receiver có dữ liệu nhưng exporter không gửi | Pipeline, processors, lỗi xử lý và cấu hình exporter |
| Lỗi xác thực/đích gửi | API key, site, quyền gửi, proxy và cấu hình hiệu lực |
| Traces có nhưng metrics/logs không | Nguồn có tạo/gửi signal và pipeline tương ứng không |
| Service/version sai | Resource nguồn, processors ghi đè và mapping |
| Một số dữ liệu biến mất | Sampling/filtering, memory pressure, lỗi gửi và retention |
| Metrics có nhưng giá trị khó hiểu | Unit, temporality, aggregation và query |
| Logs không nối trace | Context tại nguồn, trường ID, parsing và mapping |
| CPU/bộ nhớ Collector tăng | Tốc độ vào, payload, processors, batching và tốc độ xuất |

Kiểm tra bước cuối đã có bằng chứng rồi đi tiếp. Nếu chưa nhận được OTLP, đổi API key phía Datadog thường không giải quyết chặng ứng dụng tới receiver. Nếu receiver đã nhận, đừng chỉ sửa SDK mà bỏ qua exporter.

## 20. Bài thực hành từng signal

Dùng dữ liệu giả và workload nhỏ. Chạy một signal trước để thu hẹp vấn đề, sau đó thêm các signal còn lại nếu là mục tiêu.

Một trình tự:

1. Ghi version distribution và component, chọn đúng site và cấp secret theo cơ chế môi trường.
2. Kiểm tra cấu hình lab và khởi động Collector.
3. Gửi một request có trace từ ứng dụng cùng máy.
4. Xác nhận receiver, pipeline và dữ liệu trong Datadog theo service/env/version.
5. Thêm counter/histogram biết trước, kiểm tra mapping và đơn vị.
6. Thêm OTLP log hoặc đường logs đã thiết kế, kiểm tra correlation.
7. Thử một exception và một async boundary cần dùng.
8. Nếu cần, thử gián đoạn ngắn trong phạm vi lab và ghi hành vi phục hồi.
9. Ghi overhead, lượng dữ liệu và các điều kiện chưa đạt trước khi mở rộng.

Không đánh dấu “Collector tích hợp xong” chỉ vì process không thoát. Kết quả phải là dữ liệu đúng semantics ở nơi cần dùng.

## 21. Phạm vi tính năng sau tích hợp

Đường upstream Collector tới Datadog giải quyết vận chuyển và xử lý các signal được cấu hình. Nó không tự bảo đảm mọi tính năng ứng dụng chuyên sâu.

Ví dụ profiling, Dynamic Instrumentation hoặc khả năng runtime khác có thể cần component, cấu hình và đường điều khiển riêng. Đối chiếu theo tổ hợp phiên bản và yêu cầu sản phẩm, không suy ra từ việc nhận traces.

Tương tự, service map, Error Tracking hoặc các dashboard cần dữ liệu có quan hệ và thuộc tính phù hợp. Một payload hợp lệ ở transport vẫn có thể thiếu thông tin để tính năng cuối hữu ích.

Duy trì bảng tương thích có bằng chứng cho các use case quan trọng. Nếu đổi SDK, Collector, exporter hoặc semantic convention, xem lại các ô liên quan thay vì chỉ kiểm tra kết nối.

## 22. Mẫu ghi nhận triển khai

```text
Service / env / version ứng dụng:
Instrumentation/SDK và signals:
Collector distribution / version:
Component versions hoặc build:
Topology ứng dụng → Collector → Datadog:

Receiver:
Transport / endpoint / bind:
TLS/xác thực và đường mạng:

Pipeline theo signal:
Receivers:
Processors và thứ tự:
Exporter:
Site và nguồn secret, không ghi giá trị secret:

Dữ liệu:
Resource và mapping service/env/version:
Metrics types/units/temporality:
Logs và correlation:
Sampling/filtering/cardinality:

Vận hành:
CPU / memory limits:
Batch / buffer / retry theo semantics đã xác nhận:
Telemetry nội bộ và cách chẩn đoán:
Kết quả lab từng signal:
Độ tin cậy và giới hạn tính năng còn lại:
```

Mẫu giúp người vận hành biết chính xác binary nào, đường nào và giả định nào đang tạo ra dữ liệu.

## 23. Câu hỏi tự kiểm tra

1. Vì sao chạy upstream Collector core chưa chứng minh có Datadog exporter?
2. Khai báo exporter khác với dùng exporter trong pipeline như thế nào?
3. Pipeline logs có tự thu stdout không?
4. API key Datadog nên nằm ở thành phần nào trong kiến trúc đang học?
5. Vì sao localhost của container ứng dụng có thể không tới Collector?
6. Endpoint OTLP receiver khác site Datadog ở đâu?
7. Cần kiểm tra gì để biết service/env/version đã được ánh xạ đúng?
8. Tại sao gateway Collector không nên tùy tiện gán host của nó cho mọi ứng dụng?
9. Memory limiter có bảo đảm không mất dữ liệu và RSS không vượt giới hạn không?
10. Vì sao không sao chép queue/retry settings từ exporter khác mà chưa kiểm tra schema?
11. Nếu traces có nhưng metrics không, bạn sẽ kiểm tra những lớp nào?
12. Dữ liệu nhận thành công có đủ chứng minh profiling hoặc gỡ lỗi động đã hoạt động không?

Hãy kiểm chứng từng chặng và từng signal: nguồn tạo đúng dữ liệu, receiver nhận đúng transport, pipeline giữ đúng semantics, exporter gửi đúng tổ chức và Datadog thể hiện đúng workload. Khi các bằng chứng này rõ ràng, upstream Collector trở thành một thành phần tích hợp có thể vận hành và chẩn đoán được.
