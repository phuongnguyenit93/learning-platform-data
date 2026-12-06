# Collector: tiếp nhận, biến đổi và chuyển tiếp tín hiệu

Trong một hệ thống gồm nhiều ứng dụng Java/Spring Boot, mỗi dịch vụ có thể phát ra traces, metrics và logs theo cách riêng. Nếu từng ứng dụng phải tự cấu hình kết nối, xác thực, batching, retry và backend, đội vận hành sẽ phải lặp lại nhiều cấu hình và khó áp dụng chính sách chung. OpenTelemetry Collector giải quyết phần vận chuyển và xử lý telemetry ở một lớp độc lập: nó nhận dữ liệu từ ứng dụng hoặc hệ thống hạ tầng, xử lý theo pipeline rồi chuyển tới nơi lưu trữ hoặc phân tích.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, Collector là thành phần kết nối instrumentation trong ứng dụng Java/Spring Boot với nền tảng quan sát. Nó giúp chuẩn hóa cách tiếp nhận traces, metrics và logs, áp dụng chính sách xử lý tập trung và tách ứng dụng khỏi backend cụ thể. Collector không tự tạo ra ngữ nghĩa nghiệp vụ mà ứng dụng chưa instrument; nó xử lý và chuyển tiếp dữ liệu mà các nguồn đã phát ra.

## 1. Vị trí của Collector trong kiến trúc OpenTelemetry

Một ứng dụng có thể dùng OpenTelemetry SDK hoặc Java Agent để tạo telemetry. SDK cung cấp API và cấu hình exporter; Java Agent có thể tự động instrument nhiều thư viện phổ biến và cho phép bổ sung span thủ công trong mã ứng dụng. Dữ liệu sau đó được gửi qua OTLP tới Collector. Collector tiếp nhận dữ liệu, áp dụng pipeline và xuất tới backend tương ứng.

```mermaid
flowchart LR
    A[Java / Spring Boot<br/>SDK hoặc Java Agent] -->|OTLP| B[OpenTelemetry Collector]
    C[Host / Container / Platform] -->|OTLP hoặc receiver phù hợp| B
    B --> D[Receivers]
    D --> E[Processors]
    E --> F[Exporters]
    F --> G[Trace backend]
    F --> H[Metrics backend]
    F --> I[Log backend]
```

Collector có thể chạy như một tiến trình độc lập, một dịch vụ trên mỗi máy, một sidecar hoặc một tập gateway dùng chung. Cách triển khai phụ thuộc vào quy mô, ranh giới mạng, yêu cầu bảo mật và khả năng vận hành. Ở mọi mô hình, cần phân biệt hai nhiệm vụ: instrumentation quyết định **điều gì đã xảy ra trong ứng dụng**, còn Collector quyết định **telemetry được tiếp nhận, xử lý và chuyển đi như thế nào**.

Collector cũng không phải backend lưu trữ. Nó thường giữ dữ liệu trong bộ nhớ hoặc hàng đợi trong thời gian ngắn để xử lý và chuyển tiếp. Truy vấn lịch sử, dashboard, cảnh báo và điều tra trace thường được thực hiện ở các hệ thống nhận dữ liệu phía sau.

## 2. Các thành phần cấu thành một Collector

Cấu hình Collector được tổ chức từ các component. Một component được khai báo trong phần cấu hình tương ứng và được kích hoạt khi được tham chiếu trong `service`.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Receiver | Nhận telemetry từ ứng dụng hoặc nguồn dữ liệu | `otlp`, `prometheus`, `hostmetrics`, `filelog` |
| Processor | Kiểm tra, làm giàu, lọc, lấy mẫu hoặc gom dữ liệu | `memory_limiter`, `batch`, `attributes`, `filter`, `transform`, `tail_sampling` |
| Exporter | Gửi telemetry tới backend hoặc hệ thống tiếp theo | `otlp`, `otlphttp`, `debug`, `prometheusremotewrite` |
| Connector | Nối hai pipeline và có thể chuyển đổi tín hiệu | `spanmetrics`, `servicegraph` |
| Extension | Cung cấp chức năng hỗ trợ cho tiến trình Collector | `health_check`, `pprof`, `zpages`, `file_storage` |

Component cụ thể có thể khác nhau giữa các bản phân phối Collector. Một số component thuộc bản core, một số chỉ có trong bản contrib hoặc distribution do tổ chức tự xây dựng. Trước khi dùng tên component trong cấu hình, cần xác nhận binary đang triển khai thực sự chứa component đó.

### Receiver: đưa dữ liệu vào Collector

Receiver là điểm vào của một pipeline. Receiver có thể mở endpoint để ứng dụng push telemetry vào, hoặc chủ động scrape một nguồn dữ liệu theo chu kỳ.

- `otlp` nhận traces, metrics và logs theo OpenTelemetry Protocol. Nó hỗ trợ gRPC và HTTP; ứng dụng Java thường dùng OTLP/gRPC hoặc OTLP/HTTP tùy cấu hình exporter.
- `prometheus` scrape các endpoint Prometheus exposition format, hữu ích khi một ứng dụng hoặc hệ thống đã xuất metric theo định dạng này.
- `hostmetrics` thu thập metric về CPU, bộ nhớ, đĩa và mạng của máy chủ.
- `filelog` đọc log từ tệp theo cấu hình và thường cần bản phân phối có component tương ứng.

Một receiver chỉ tiếp nhận loại tín hiệu mà nó hỗ trợ. Receiver OTLP có thể phục vụ nhiều pipeline, nhưng traces, metrics và logs vẫn được xử lý trong các pipeline riêng. Cổng OTLP thường gặp là `4317` cho gRPC và `4318` cho HTTP; đây là quy ước phổ biến, không phải yêu cầu bắt buộc nếu cấu hình dùng cổng khác.

### Processor: xử lý dữ liệu trên đường đi

Processor chạy giữa receiver và exporter. Thứ tự khai báo trong pipeline là thứ tự xử lý, vì vậy cần chọn thứ tự phù hợp với mục đích và chi phí.

- `memory_limiter` bảo vệ Collector khi áp lực bộ nhớ tăng. Nó thường được đặt đầu pipeline để hạn chế việc nhận thêm dữ liệu khi tiến trình gần chạm giới hạn.
- `batch` gom nhiều bản ghi trước khi gửi, giảm overhead và cải thiện hiệu quả xuất dữ liệu. Nó thường được đặt gần cuối pipeline.
- `attributes` có thể thêm, sửa hoặc xóa thuộc tính theo quy tắc. Ví dụ, chuẩn hóa một thuộc tính môi trường hoặc loại bỏ trường không được phép chuyển tiếp.
- `resource` hoặc `resourcedetection` có thể bổ sung hay phát hiện thuộc tính mô tả nguồn phát, tùy component và môi trường triển khai.
- `filter` loại bỏ dữ liệu theo điều kiện; `transform` biến đổi dữ liệu theo các quy tắc được hỗ trợ.
- `tail_sampling` đưa ra quyết định giữ trace sau khi quan sát các span, chẳng hạn ưu tiên trace có lỗi hoặc thời lượng cao.

Processor phải được áp dụng có chủ đích. Xóa thuộc tính có thể bảo vệ dữ liệu nhạy cảm nhưng cũng có thể làm mất thông tin điều tra. Thêm thuộc tính có thể giúp phân biệt môi trường, nhưng nếu dùng giá trị có cardinality cao trong metric thì backend vẫn chịu chi phí lớn. Lọc quá sớm có thể loại bỏ dữ liệu cần cho một connector hoặc một pipeline khác.

### Exporter: chuyển dữ liệu tới đích

Exporter gửi dữ liệu ra khỏi pipeline. `otlp` thường dùng gRPC để gửi tới Collector khác hoặc backend tương thích; `otlphttp` gửi qua HTTP; `debug` giúp xem dữ liệu trong quá trình phát triển và kiểm tra cấu hình. Một pipeline có thể có nhiều exporter để gửi cùng tín hiệu tới nhiều đích.

Khi gửi tới backend, cần cấu hình endpoint, giao thức, xác thực, TLS và chính sách retry/queue phù hợp. Endpoint, header hoặc token phải được quản lý như cấu hình nhạy cảm; không ghi bí mật trực tiếp vào repository hoặc log. Nếu backend yêu cầu xác thực, dùng cơ chế secret hoặc biến môi trường được quản lý an toàn.

### Connector: nối các pipeline

Connector vừa có thể là exporter của pipeline nguồn, vừa có thể là receiver của pipeline đích. Nhờ đó, dữ liệu từ một tín hiệu có thể tạo ra hoặc cung cấp dữ liệu cho pipeline khác. Ví dụ, connector `spanmetrics` có thể tổng hợp thông tin từ spans thành metrics về số lượng và thời lượng; `servicegraph` có thể tạo metric mô tả quan hệ giữa các dịch vụ.

Connector hữu ích khi muốn suy ra một góc nhìn tổng hợp từ telemetry đã có mà không phải instrument thêm một metric thủ công ở mọi dịch vụ. Tuy nhiên, metric được tạo ra vẫn cần quy tắc cardinality, tên thuộc tính và chính sách lưu trữ. Connector cũng phải có mặt trong distribution đang dùng.

### Extension: chức năng hỗ trợ tiến trình

Extension không phải một bước xử lý telemetry thông thường trong pipeline. Nó cung cấp chức năng cho chính tiến trình Collector, ví dụ endpoint kiểm tra tình trạng (`health_check`), profiling (`pprof`), trang chẩn đoán (`zpages`) hoặc lưu trữ trạng thái cho một số cơ chế hàng đợi (`file_storage`). Các endpoint quản trị phải được giới hạn truy cập vì chúng có thể tiết lộ thông tin vận hành.

## 3. Pipeline là đường đi của từng tín hiệu

Pipeline định nghĩa receiver nào đưa dữ liệu vào, processor nào xử lý và exporter nào gửi dữ liệu ra. Collector tổ chức pipeline riêng cho `traces`, `metrics` và `logs`. Một receiver có thể được dùng trong nhiều pipeline; một exporter cũng có thể được tham chiếu bởi nhiều pipeline nếu component hỗ trợ tín hiệu tương ứng.

```mermaid
flowchart TD
    R[OTLP receiver] --> T[Traces pipeline]
    R --> M[Metrics pipeline]
    R --> L[Logs pipeline]
    T --> TP[Memory limiter / sampling / batch]
    M --> MP[Memory limiter / attributes / batch]
    L --> LP[Memory limiter / filtering / batch]
    TP --> TE[Trace exporter]
    MP --> ME[Metrics exporter]
    LP --> LE[Logs exporter]
```

Các pipeline độc lập giúp áp dụng chính sách theo từng tín hiệu. Ví dụ, tail sampling chỉ áp dụng cho traces; metric có thể cần giữ đủ số liệu tổng hợp; log có thể cần lọc trường nhạy cảm theo quy tắc riêng. Nếu một ứng dụng chỉ gửi traces và metrics thì pipeline logs sẽ không tự sinh log record để lấp phần còn thiếu.

Khi một pipeline có nhiều exporter, Collector có thể fan-out dữ liệu tới nhiều đích. Khi cần đưa dữ liệu từ pipeline này sang pipeline khác, hãy dùng connector phù hợp. Việc khai báo một component trong `receivers`, `processors` hoặc `exporters` chưa đủ để nó hoạt động; pipeline phải tham chiếu component đó trong phần `service.pipelines`.

## 4. Ví dụ cấu hình Collector nhận OTLP và xuất dữ liệu

Ví dụ dưới đây nhận cả ba tín hiệu qua OTLP/gRPC hoặc OTLP/HTTP, giới hạn bộ nhớ, gom batch rồi xuất qua `debug`. Mục tiêu của cấu hình là giúp kiểm tra đường đi dữ liệu trong môi trường phát triển; `debug` không phải backend lưu trữ sản xuất.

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
    send_batch_size: 1024
    timeout: 5s

exporters:
  debug:
    verbosity: basic

extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

Ứng dụng Java có thể trỏ OTLP exporter tới Collector. Ví dụ biến môi trường khi dùng OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

Các biến trên chỉ định đích và tín hiệu mà ứng dụng sẽ xuất. Để pipeline logs nhận dữ liệu, ứng dụng cần có logging integration hoặc log bridge phù hợp để chuyển log records sang OpenTelemetry; bật `OTEL_LOGS_EXPORTER` không tự động biến mọi lời gọi SLF4J thành log record. Tương tự, SDK hoặc Java Agent phải được cấu hình và nạp đúng cách để ứng dụng thực sự phát telemetry.

Trong môi trường sản xuất, thay `debug` bằng exporter tương thích với backend, bổ sung TLS và xác thực, giới hạn quyền truy cập receiver, và cân nhắc sending queue cùng retry. Cấu hình component cụ thể có thể thay đổi theo phiên bản Collector và distribution; hãy xác minh cấu hình với binary sẽ triển khai.

## 5. Làm giàu và chuẩn hóa dữ liệu

Collector có thể bổ sung thông tin giúp nhiều dịch vụ được quan sát theo cùng một cách. Một số ví dụ:

- Gắn resource attributes như `deployment.environment.name`, `cloud.region`, `k8s.cluster.name` hoặc thông tin máy chủ nếu nguồn dữ liệu chưa cung cấp.
- Chuẩn hóa tên hoặc giá trị thuộc tính giữa các dịch vụ để dashboard có thể nhóm dữ liệu nhất quán.
- Bổ sung thông tin về môi trường triển khai từ nền tảng chạy Collector, nếu component phát hiện tài nguyên được cấu hình phù hợp.
- Xóa hoặc lọc thuộc tính không được phép rời khỏi vùng mạng hoặc tổ chức.

Nên phân biệt resource attributes và attributes của span, log record hoặc metric datapoint. Resource mô tả nguồn phát telemetry; attributes ở cấp bản ghi mô tả sự kiện hoặc phép đo cụ thể. Nếu gắn `service.name` như một thuộc tính tùy ý trên từng span, dữ liệu có thể mất tính nhất quán với resource của tín hiệu.

Semantic conventions của OpenTelemetry giúp chuẩn hóa các tên phổ biến như thuộc tính dịch vụ, HTTP, database và messaging. Khi bổ sung thuộc tính riêng cho nghiệp vụ, dùng namespace của ứng dụng và thống nhất cách đặt tên giữa các dịch vụ. Không nên đổi tên tùy tiện các thuộc tính chuẩn nếu backend hoặc công cụ truy vấn dựa vào chúng.

Collector cũng là nơi phù hợp để thực thi một số chính sách dữ liệu chung, nhưng không nên coi nó là biện pháp duy nhất để bảo vệ dữ liệu. Ứng dụng cần tránh instrument bí mật ngay từ đầu; Collector có thể lọc thêm như một lớp phòng vệ. Khi xóa dữ liệu nhạy cảm, hãy kiểm tra cả traces, metrics và logs vì cùng một giá trị có thể xuất hiện ở nhiều loại tín hiệu.

## 6. Sampling và xử lý trace ở Collector

Head sampling thường được thực hiện trong SDK hoặc Java Agent tại nơi bắt đầu trace. Quyết định này giảm dữ liệu ngay từ nguồn, nhưng Collector chỉ nhận được những trace đã được gửi. Tail sampling được thực hiện sau khi Collector quan sát các span và có thể giữ trace theo kết quả cuối cùng, chẳng hạn giữ trace có trạng thái lỗi hoặc thời lượng vượt ngưỡng.

Tail sampling cần một kiến trúc phù hợp:

1. Các span thuộc cùng trace phải đến được cùng một Collector thực hiện quyết định sampling.
2. Collector cần giữ trạng thái của trace trong một khoảng thời gian đủ để nhận các span liên quan.
3. Cần đặt giới hạn bộ nhớ, số trace đang chờ và thời gian chờ để tránh tăng tài nguyên vô hạn.
4. Nếu chạy nhiều gateway, cần cơ chế định tuyến theo trace ID, thường qua một lớp load balancing hỗ trợ phân phối trace, để các span cùng trace không bị tách sang nhiều Collector khác nhau.

Tail sampling không thay thế metric. Nếu chỉ giữ trace lỗi hoặc trace chậm, số trace còn lại không đại diện cho tổng lưu lượng. Metric tổng hợp vẫn cần được thu thập đầy đủ theo chính sách phù hợp. Cũng cần xác nhận thứ tự processor và connector để việc lọc hoặc biến đổi trước sampling không làm mất thuộc tính mà chính sách sampling cần dùng.

## 7. Chọn mô hình triển khai: agent và gateway

Có hai kiểu triển khai Collector thường gặp. Chúng có thể dùng riêng hoặc kết hợp.

| Mô hình | Cách hoạt động | Điểm mạnh | Điều cần cân nhắc |
|---|---|---|---|
| Agent | Collector chạy gần ứng dụng, ví dụ như daemon trên host, DaemonSet trên Kubernetes hoặc sidecar | Giảm khoảng cách mạng; gom dữ liệu tại node; dễ nhận telemetry cục bộ | Cần quản lý nhiều instance và cấu hình đồng nhất |
| Gateway | Một nhóm Collector dùng chung nhận dữ liệu từ nhiều ứng dụng hoặc agent | Tập trung xác thực, xử lý, sampling và định tuyến | Cần mở rộng theo tải, bảo vệ endpoint và tránh điểm nghẽn |
| Agent kết hợp gateway | Ứng dụng gửi tới agent; agent chuyển tiếp tới gateway | Tách thu thập cục bộ khỏi xử lý tập trung | Thêm một chặng mạng và thêm lớp cần giám sát |

```mermaid
flowchart TD
    subgraph Workloads
      A[Spring Boot service A] --> AG1[Node agent]
      B[Spring Boot service B] --> AG2[Node agent]
      C[Spring Boot service C] --> AG3[Node agent]
    end
    AG1 --> GW[Collector gateway pool]
    AG2 --> GW
    AG3 --> GW
    GW --> TB[Trace backend]
    GW --> MB[Metrics backend]
    GW --> LB[Log backend]
```

Với Kubernetes, agent thường được triển khai dưới dạng DaemonSet để nhận telemetry từ workload trên từng node hoặc thu thập metric của node. Gateway thường là Deployment có nhiều replica và Service nội bộ phía trước. Nếu gateway thực hiện tail sampling, lớp định tuyến phía trước cần bảo đảm các span cùng trace đến cùng replica. Nếu không dùng tail sampling, có thể chọn chiến lược phân phối đơn giản hơn tùy exporter và yêu cầu vận hành.

Không phải hệ thống nào cũng cần cả agent lẫn gateway. Một ứng dụng nhỏ có thể gửi trực tiếp tới một gateway. Một máy chủ đơn lẻ có thể dùng Collector local. Chọn mô hình dựa trên ranh giới tin cậy, lưu lượng, nhu cầu thu thập dữ liệu hạ tầng và khả năng vận hành, thay vì triển khai thêm tầng mà không có lợi ích rõ ràng.

## 8. Độ tin cậy, tải và khả năng mở rộng

Collector nằm trên đường vận chuyển telemetry nên cần được thiết kế để xử lý tải tăng và sự cố tạm thời ở backend. Một số cơ chế cần cân nhắc:

- **Batching:** gom dữ liệu để giảm số lần gửi và overhead mạng. Batch quá lớn làm tăng bộ nhớ và độ trễ; batch quá nhỏ làm tăng số request.
- **Memory limiter:** giới hạn áp lực bộ nhớ và giúp Collector phản ứng khi tải vượt khả năng xử lý.
- **Sending queue:** giữ dữ liệu chờ gửi khi backend chậm hoặc tạm thời không sẵn sàng. Kích thước queue phải dựa trên lưu lượng và thời gian gián đoạn dự kiến.
- **Retry:** thử gửi lại khi gặp lỗi tạm thời, có giới hạn và backoff phù hợp. Retry không giải quyết được lỗi cấu hình hoặc lỗi xác thực kéo dài.
- **Persistent storage:** nếu yêu cầu chịu được việc Collector khởi động lại, có thể dùng cơ chế lưu queue xuống đĩa khi exporter/component hỗ trợ. Cần quản lý dung lượng, quyền truy cập và vòng đời dữ liệu trên đĩa.
- **Scaling:** tăng số replica hoặc phân tách pipeline theo tải và loại tín hiệu. Khi scale, cần hiểu trạng thái mà processor như tail sampling yêu cầu và cách định tuyến dữ liệu.

Không có hàng đợi nào có dung lượng vô hạn. Nếu backend ngừng nhận dữ liệu lâu hơn thời gian queue có thể hấp thụ, Collector có thể phải từ chối hoặc loại bỏ telemetry. Hãy đặt giới hạn và cảnh báo rõ ràng, đồng thời quyết định tín hiệu nào có mức ưu tiên cao hơn. Việc retry vô hạn có thể khiến queue đầy và làm tiến trình mất ổn định.

Khi thiết kế capacity, đo lưu lượng trung bình và đỉnh theo từng tín hiệu, kích thước bản ghi, số pipeline, số exporter và mức độ xử lý. Processor biến đổi, tail sampling và fan-out nhiều exporter đều tiêu tốn CPU hoặc bộ nhớ. Hãy thử tải với dữ liệu gần thực tế thay vì chỉ dựa vào số lượng request của ứng dụng.

## 9. Bảo mật đường nhận và đường xuất

Collector thường nằm giữa nhiều vùng mạng và có thể tiếp nhận dữ liệu từ nhiều ứng dụng. Cần bảo vệ cả endpoint nhận lẫn kết nối xuất:

1. Chỉ mở receiver trên mạng nội bộ hoặc interface cần thiết; dùng firewall hoặc network policy để giới hạn nguồn gửi.
2. Dùng TLS hoặc mTLS khi telemetry đi qua mạng không tin cậy. Xác thực client để tránh nguồn lạ gửi dữ liệu vào Collector.
3. Dùng xác thực với backend và quản lý token, certificate, private key qua secret manager hoặc cơ chế secret của nền tảng.
4. Không đưa dữ liệu nhạy cảm vào baggage, span attributes, log body hoặc metric attributes. Áp dụng lọc ở nguồn và kiểm tra lại tại Collector.
5. Giới hạn truy cập endpoint quản trị như health, profiling và diagnostic pages.
6. Xem xét dữ liệu lưu trong queue trên đĩa như dữ liệu nhạy cảm: giới hạn quyền file, mã hóa volume nếu cần và đặt chính sách xóa.

Receiver lắng nghe trên `0.0.0.0` trong ví dụ cấu hình có nghĩa là nhận kết nối trên mọi interface. Trong môi trường thật, cần bảo đảm chỉ các workload được phép mới truy cập được cổng đó. Với một Collector chỉ phục vụ ứng dụng cùng máy, có thể cân nhắc bind vào loopback; với Kubernetes, dùng Service nội bộ và network policy thích hợp.

## 10. Quan sát chính Collector

Collector cũng có thể gặp lỗi: receiver không nhận dữ liệu, processor quá tải, exporter không kết nối được backend, queue tăng hoặc dữ liệu bị loại bỏ. Vì vậy, cần giám sát sức khỏe của chính Collector bằng metric nội bộ, log vận hành và endpoint health check.

Các chỉ dấu nên theo dõi gồm:

- Lượng spans, metric points và log records đã nhận, đã xuất và bị từ chối.
- Số lần gửi lỗi, retry, timeout và trạng thái exporter.
- Kích thước queue, số phần tử chờ và thời gian chờ nếu component cung cấp các số liệu đó.
- Mức sử dụng CPU, bộ nhớ, file descriptor và dung lượng lưu trữ queue.
- Số lần processor loại bỏ dữ liệu hoặc sampling giữ/bỏ trace.
- Trạng thái health check và số lần Collector khởi động lại.

Health check chỉ cho biết tiến trình hoặc extension đang phản hồi theo điều kiện đã cấu hình; nó không nhất thiết chứng minh backend cuối cùng đang nhận đủ dữ liệu. Cần kết hợp metric nội bộ của Collector với trạng thái exporter và kiểm tra dữ liệu ở backend. Tránh dùng chính pipeline đang gặp sự cố làm con đường duy nhất để phát cảnh báo về sự cố đó.

## 11. Điều tra lỗi trong pipeline Collector

| Triệu chứng | Khu vực cần kiểm tra | Hướng xử lý |
|---|---|---|
| Ứng dụng không kết nối được | Receiver, DNS, port, protocol, TLS và auth | Kiểm tra endpoint, cổng gRPC/HTTP, chứng thư và quyền mạng |
| Collector chạy nhưng không thấy trace | Pipeline traces, receiver và exporter | Xác nhận component được khai báo và tham chiếu trong `service.pipelines.traces` |
| Chỉ thiếu logs | Logging bridge/appender và pipeline logs | Xác minh ứng dụng thực sự xuất log records qua OTLP |
| Backend không có dữ liệu | Exporter, endpoint, auth, retry và queue | Kiểm tra lỗi gửi, chứng thực và trạng thái backend |
| Dữ liệu bị loại bỏ khi tải cao | Memory limiter, queue, batch và CPU/bộ nhớ | Đo tải, điều chỉnh capacity và kiểm tra giới hạn |
| Trace bị chia thành nhiều phần | Propagation và định tuyến giữa các gateway | Kiểm tra trace context và phân phối span theo trace ID nếu dùng tail sampling |
| Metric tăng cardinality | Attributes, connector và instrumentation nguồn | Loại bỏ chiều có giá trị gần như duy nhất; chuẩn hóa tập giá trị |
| Collector báo khỏe nhưng backend thiếu dữ liệu | Exporter và chỉ số nội bộ | Đối chiếu số liệu nhận/xuất, lỗi exporter và dữ liệu tại backend |

Khi điều tra, hãy bắt đầu bằng cách xác định tín hiệu bị thiếu và phạm vi thời gian. Sau đó lần theo đường đi: ứng dụng có phát dữ liệu không, receiver có nhận không, processor có lọc hoặc từ chối không, exporter có gửi thành công không, và backend có lưu dữ liệu không. Cách tiếp cận này thu hẹp vị trí lỗi theo từng chặng thay vì thay đổi nhiều cấu hình cùng lúc.

Trước khi triển khai cấu hình mới, kiểm tra cú pháp và tính sẵn có của component bằng công cụ validate của đúng binary distribution đang chạy. Tên lệnh và tùy chọn có thể khác giữa các bản phân phối, ví dụ binary core và contrib. Sau khi triển khai, xác minh receiver, exporter và số liệu nội bộ bằng một luồng telemetry thử nghiệm có thể nhận diện được.

## 12. Quy trình thiết kế một pipeline cho dịch vụ Spring Boot

Với một dịch vụ như `orders-api`, có thể thiết kế theo trình tự sau:

1. **Xác định nguồn và tín hiệu.** Ứng dụng phát traces và metrics qua OpenTelemetry SDK/Java Agent; logs được gửi qua logging integration nếu cần. Nguồn hạ tầng có thể dùng receiver riêng.
2. **Chọn điểm nhận.** Quyết định ứng dụng gửi trực tiếp tới gateway hay tới agent local trước. Chọn OTLP/gRPC hoặc OTLP/HTTP và xác định endpoint nội bộ.
3. **Đặt resource identity.** Bảo đảm `service.name`, phiên bản và môi trường nhất quán để phân tích được theo dịch vụ và phiên bản triển khai.
4. **Tạo pipeline riêng cho từng tín hiệu.** Traces, metrics và logs cần receiver, processor và exporter phù hợp. Chỉ khai báo pipeline cho tín hiệu thực sự được gửi.
5. **Áp dụng processor theo thứ tự.** Đặt bảo vệ bộ nhớ sớm, chuẩn hóa hoặc lọc theo chính sách, sampling cho traces nếu cần, rồi batch gần bước xuất.
6. **Chọn exporter và chính sách truyền.** Cấu hình endpoint backend, TLS, xác thực, retry và queue theo yêu cầu độ tin cậy.
7. **Bảo vệ và giám sát Collector.** Giới hạn quyền truy cập receiver, quản trị secrets, theo dõi queue, lỗi exporter và tài nguyên tiến trình.
8. **Kiểm chứng đầu-cuối.** Gửi một yêu cầu thử, xác nhận trace xuất hiện ở backend, metric tăng đúng và log có trace context nếu logging integration đã bật.

Một pipeline tốt giữ được ba thuộc tính: dữ liệu đến đúng nơi, chính sách xử lý có thể giải thích và trạng thái vận chuyển có thể quan sát. Khi những điều kiện đó được đáp ứng, Collector trở thành lớp hạ tầng đáng tin cậy giúp các ứng dụng Java/Spring Boot gửi telemetry nhất quán tới hệ thống quan sát và hỗ trợ điều tra luồng yêu cầu xuyên dịch vụ.
