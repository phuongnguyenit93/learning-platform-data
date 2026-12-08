# Tách endpoint metric nội bộ với metric sinh ra từ spanmetrics

Jaeger v2 cần được giám sát ở hai góc nhìn khác nhau. Góc nhìn thứ nhất cho biết chính Jaeger và OpenTelemetry Collector có khỏe hay không: receiver nhận được bao nhiêu request, exporter gửi thành công hay thất bại, queue có đầy, process có thiếu tài nguyên hay không. Góc nhìn thứ hai cho biết các ứng dụng được quan sát đang hoạt động ra sao: request rate, error rate và latency theo service hoặc operation.

Hai nhóm số liệu có nguồn tạo, ý nghĩa và người sử dụng khác nhau. Metric nội bộ được phát ra từ telemetry của tiến trình Jaeger/Collector qua một endpoint metrics để Prometheus scrape. Metric sinh từ spanmetrics được tính từ các span ứng dụng trong trace pipeline, sau đó chuyển sang metrics pipeline và một metrics backend. Đưa hai nhóm này vào cùng một dashboard mà không phân biệt nguồn có thể khiến người vận hành nhầm lỗi của hệ thống quan sát với lỗi của ứng dụng.

## 1. Hai nhóm metric trả lời hai câu hỏi khác nhau

| Nhóm metric | Nguồn dữ liệu | Câu hỏi vận hành | Ví dụ |
|---|---|---|---|
| Metric nội bộ (self-telemetry) | Jaeger v2 process và các component Collector | Hệ thống thu thập, xử lý và lưu trace có khỏe không? | Receiver refused, exporter failed, queue size, process memory |
| Metric sinh từ spanmetrics | Application spans được nhận trong trace pipeline | Các service được quan sát đang phục vụ request như thế nào? | Calls, errors, duration histogram theo service/operation |

Metric nội bộ thường được tạo bởi telemetry SDK/runtime của Jaeger hoặc OpenTelemetry Collector. Chúng mô tả hành vi của chính tiến trình: số RPC, thời gian xử lý, lỗi export, queue, bộ nhớ và các tín hiệu runtime tùy mức instrumentation.

Spanmetrics connector đọc span và tạo metric tổng hợp từ chúng. Những metric thường dùng là số lượng lời gọi, số lỗi và histogram duration, có thể được nhóm theo service, operation, span kind hoặc status. Đây là dữ liệu về workload ứng dụng, không phải số liệu sức khỏe của Jaeger process.

Hai nhóm metric có thể cùng được Prometheus scrape, nhưng chúng không tự động có cùng ý nghĩa chỉ vì được lưu trong một metrics backend.

## 2. Endpoint metric nội bộ của Jaeger/Collector

Endpoint metric nội bộ là giao diện pull để hệ thống giám sát lấy self-telemetry từ tiến trình Jaeger v2. Endpoint này thường được cấu hình thông qua telemetry settings của OpenTelemetry Collector được đóng gói trong Jaeger distribution.

Các tín hiệu có thể xuất hiện tùy phiên bản và mức telemetry:

- Số request receiver đã nhận, đã từ chối hoặc xử lý lỗi.
- Số span được xử lý hoặc chuyển tiếp qua pipeline.
- Số lần exporter gửi thành công và thất bại.
- Thời gian export, thời gian xử lý và lỗi RPC.
- Queue utilization, số phần tử đang chờ hoặc số lần enqueue thất bại nếu exporter expose.
- CPU, memory, goroutine hoặc runtime metrics nếu được bật.
- Số request và latency của các endpoint nội bộ.

Nhóm này giúp phát hiện Jaeger không nhận trace, storage exporter lỗi, queue đầy, process quá tải hoặc query endpoint chậm. Nó không tự cung cấp request rate của từng ứng dụng nếu không có instrumentation tương ứng.

Một endpoint self-telemetry nên được bind vào interface và port phù hợp với môi trường. Trong production, ưu tiên chỉ cho Prometheus hoặc collector giám sát nội bộ truy cập. Không expose endpoint này công khai cùng giao diện Jaeger nếu không có nhu cầu và kiểm soát truy cập rõ ràng.

## 3. Metric sinh từ spanmetrics connector

Spanmetrics connector là thành phần trong OpenTelemetry Collector ecosystem nhận span từ traces pipeline và tạo metrics từ các span đó. Connector thường xuất các metric như:

- Call count: số span phù hợp với điều kiện được tính.
- Error count hoặc error dimension: số span có trạng thái lỗi.
- Duration histogram: phân phối thời gian thực hiện span.
- Exemplars: liên kết từ bucket metric đến trace/span nếu pipeline và backend hỗ trợ.

Metric được tạo từ span phản ánh những span mà connector thực sự nhận được. Chúng không nhất thiết đại diện cho toàn bộ request đã xảy ra trong ứng dụng, đặc biệt khi dữ liệu đã bị sampling hoặc filtering trước khi đến connector.

Spanmetrics hữu ích khi muốn dùng trace làm nguồn tạo service-level metrics, xây dựng RED dashboard hoặc cung cấp dữ liệu cho Service Performance Monitoring (SPM). Nó không thay thế self-telemetry endpoint của Jaeger.

## 4. Kiến trúc nên tách hai đường metric

Có thể hình dung hai luồng độc lập như sau:

~~~text
A. Self-telemetry của Jaeger/Collector

Jaeger v2 process
       |
       | internal telemetry
       v
Internal metrics reader/exporter
       |
       | pull endpoint /metrics
       v
Prometheus scrape job
       |
       v
Jaeger health dashboards / alerts


B. Metrics sinh từ application spans

Ứng dụng
   |
   | OTLP traces
   v
Jaeger v2 traces pipeline
   |
   +-----------------------> Trace storage
   |
   +----> spanmetrics connector
                 |
                 | generated metrics
                 v
           Metrics pipeline
                 |
           Prometheus exporter
                 |
                 | pull endpoint /metrics
                 v
           Prometheus scrape job
                 |
                 v
           RED dashboards / SPM
~~~

Đường A quan sát hệ thống thu thập trace. Đường B quan sát ứng dụng dựa trên span. Có thể dùng chung một Prometheus cluster, nhưng nên phân biệt scrape job, target labels, dashboard và alert ownership.

Nếu cả hai endpoint được expose trên cùng một pod, hãy bảo đảm port/path và cấu hình scrape không gây nhầm lẫn. Trong môi trường có yêu cầu bảo mật cao, tách listener hoặc Service riêng giúp giới hạn quyền truy cập và tránh public nhầm self-telemetry.

## 5. Vì sao không nên dùng internal metrics thay cho spanmetrics?

Self-telemetry có thể cho biết Jaeger nhận 50.000 span trong một phút, nhưng không nhất thiết cho biết checkout-api xử lý bao nhiêu request thành công hoặc p95 latency của operation POST /orders là bao nhiêu.

Ví dụ:

- Receiver accepted spans tăng: Jaeger đang tiếp nhận telemetry.
- Exporter send failures tăng: Jaeger gặp vấn đề ghi dữ liệu.
- Queue size tăng: dữ liệu đang tích tụ trong pipeline.
- Spanmetrics calls theo service tăng: workload tạo nhiều span phù hợp với dimension đang đo.
- Spanmetrics duration histogram tăng ở bucket cao: operation đang chậm hơn.

Một hệ thống có thể nhận trace rất tốt trong khi ứng dụng bị lỗi. Ngược lại, ứng dụng có thể hoạt động bình thường nhưng Jaeger exporter bị lỗi khiến trace không được lưu. Chỉ xem một nhóm metric sẽ không phân biệt được hai trường hợp này.

Không lấy số span receiver accepted làm request count. Một request có thể tạo nhiều span; một span có thể đại diện client call, server request hoặc thao tác nội bộ. Ý nghĩa của số liệu phụ thuộc loại span và quy tắc aggregation.

## 6. Tách pipeline traces và metrics

Trong Collector architecture, spanmetrics connector thường được khai báo như một connector có đầu vào traces và đầu ra metrics. Nó được tham chiếu ở traces pipeline như một exporter và ở metrics pipeline như một receiver.

Cấu trúc khái niệm:

~~~yaml
connectors:
  spanmetrics:
    # Cấu hình histogram và dimensions phù hợp phiên bản

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [trace_storage, spanmetrics]

    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
~~~

Đây là sơ đồ cấu hình minh họa, không phải file Jaeger v2 có thể dùng nguyên trạng. Tên component, schema histogram, dimensions, exporter và cách bật connector phụ thuộc OpenTelemetry Collector components có trong distribution. Một số bản dựng Jaeger không đóng gói mọi connector; cần xác minh component tồn tại trước khi dùng.

Điểm quan trọng là metrics pipeline phải có đường xuất riêng. Chỉ khai báo spanmetrics connector mà không nối nó vào metrics pipeline và metrics exporter thì metric có thể không đến Prometheus.

Trace pipeline vẫn cần exporter ghi span vào trace storage. Việc thêm spanmetrics không tự thay thế storage exporter và không làm trace tự động được lưu trong Prometheus.

## 7. Cấu hình endpoint self-telemetry

Telemetry endpoint của tiến trình thường được cấu hình ở phần service telemetry của Collector. Cấu trúc chính xác thay đổi theo phiên bản OpenTelemetry Collector và Jaeger v2 distribution.

Một ví dụ khái niệm:

~~~yaml
service:
  telemetry:
    metrics:
      # Cấu hình pull reader và Prometheus exporter
      # Bind vào interface/port chỉ dành cho monitoring nội bộ
~~~

Không nên sao chép một key hoặc port từ phiên bản Collector khác mà chưa kiểm tra schema của binary. Một số phiên bản dùng reader/exporter cấu hình trong service.telemetry.metrics; phiên bản hoặc distribution khác có thể cung cấp cấu trúc khác.

Khi cấu hình endpoint, xác định:

- Interface bind: loopback, pod interface hoặc địa chỉ riêng.
- Port và path thực tế.
- TLS/auth nếu endpoint cần đi qua mạng không tin cậy.
- Metric level hoặc instrumentation level.
- ServiceMonitor/PodMonitor hoặc scrape config tương ứng.
- NetworkPolicy cho phép đúng Prometheus scraper.
- Label nhận diện cluster, namespace, pod và Jaeger role.

Nếu endpoint bind vào loopback trong container, Prometheus chạy ở pod khác có thể không truy cập được. Nếu bind vào mọi interface, cần NetworkPolicy hoặc lớp kiểm soát mạng tương đương để tránh truy cập ngoài ý muốn.

## 8. Cấu hình spanmetrics dimensions

Spanmetrics tạo metric có labels/dimensions từ thuộc tính của span. Những dimension thường hữu ích gồm:

- service.name để phân biệt service.
- span.name hoặc operation name để phân biệt operation.
- span.kind để tách server/client/consumer/producer.
- status.code để phân loại thành công và lỗi.
- Một số thuộc tính HTTP hoặc RPC đã được chuẩn hóa nếu thực sự cần.

Ví dụ cấu hình minh họa:

~~~yaml
connectors:
  spanmetrics:
    dimensions:
      - name: service.name
      - name: span.name
      - name: span.kind
      - name: status.code
    histogram:
      explicit:
        buckets:
          - 5ms
          - 10ms
          - 25ms
          - 50ms
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2.5s
~~~

Đây là cấu hình minh họa cho ý tưởng dimensions và histogram; schema cụ thể phải khớp phiên bản spanmetrics connector. Cần kiểm tra tên attribute theo semantic conventions đang dùng. Một số phiên bản hoặc instrumentation cũ có thể phát ra key khác.

Không đưa trace ID, span ID, user ID, session ID, request ID hoặc URL chứa ID động vào dimensions. Mỗi giá trị khác nhau có thể tạo thêm time series, khiến cardinality và chi phí tăng nhanh.

## 9. Chọn span nào đại diện cho request?

Một request phân tán thường tạo nhiều span:

- Server span ở service nhận request.
- Client span ở service gọi downstream.
- Internal span cho xử lý bên trong.
- Producer/consumer span cho messaging.
- Database span cho truy vấn.

Nếu cộng tất cả span thành calls, một request đi qua năm service có thể bị tính thành nhiều lời gọi. Điều này không sai nếu mục tiêu là đo span activity, nhưng có thể gây hiểu nhầm khi đặt tên metric là request count.

Đối với RED metrics của một service, thường cần chọn span đại diện phù hợp, ví dụ server span cho request inbound. Với dependency metrics, client span có thể hữu ích để đo thời gian gọi service hoặc database bên ngoài. Cần xác định rõ semantics trước khi xây dashboard.

Không nên gộp client và server spans của cùng một operation thành một request count nếu chưa có quy tắc loại trừ double counting. Span kind là một dimension hữu ích để tách các nhóm này.

## 10. Sampling ảnh hưởng đến spanmetrics như thế nào?

Spanmetrics chỉ có thể tính từ span mà connector nhận được. Nếu ứng dụng dùng head sampling trước khi gửi OTLP, các span bị loại không đến Jaeger và connector không thể tính chúng.

Nếu sampling/filtering được thực hiện trong Collector, vị trí spanmetrics connector so với processor đó quyết định metric được tạo từ tập span nào. Nếu connector chỉ nhận span sau sampling, số calls và error rate phản ánh dữ liệu đã sample. Nếu cần metrics gần với tổng traffic, cần tạo metrics trước bước sampling phù hợp hoặc instrument metrics độc lập tại ứng dụng.

| Vị trí tạo metrics | Ý nghĩa |
|---|---|
| Sau head sampling ở SDK | Chỉ tính các span được SDK export |
| Sau sampling/filter processor trong Collector | Chỉ tính span còn lại sau processor |
| Trước sampling/filter ở Collector | Có thể tính từ toàn bộ span Collector nhận được |
| Từ application metrics độc lập | Có thể đo request tổng thể không phụ thuộc trace sampling |

Tail sampling cần đặc biệt chú ý vì một quyết định có thể giữ hoặc loại toàn bộ trace sau khi đã nhận đủ span. Nếu spanmetrics chạy sau tail sampling, metric chỉ phản ánh trace được giữ. Nếu chạy trước, cần bảo đảm pipeline branch và xử lý dữ liệu được thiết kế đúng, không vô tình gửi span hai lần đến storage.

Với SLI/SLO và alerting cần số liệu request chính xác, application metrics độc lập thường là nguồn chuẩn. Spanmetrics có thể bổ sung chiều phân tích và liên kết với trace.

## 11. Prometheus scrape hai endpoint như thế nào?

Có thể cấu hình hai scrape job riêng:

~~~yaml
scrape_configs:
  - job_name: jaeger-internal
    static_configs:
      - targets:
          - jaeger-query.observability.svc:8888

  - job_name: application-spanmetrics
    static_configs:
      - targets:
          - jaeger-spanmetrics.observability.svc:9464
~~~

Đây là ví dụ minh họa. Port 8888 và 9464 chỉ là giá trị mẫu; phải dùng port thực tế do self-telemetry exporter và metrics exporter đang lắng nghe. Nếu dùng Kubernetes Operator, ServiceMonitor hoặc PodMonitor, cấu hình selector, namespace selector và named port phải khớp resource thật.

Hai job riêng giúp phân biệt target và ownership:

- jaeger-internal dùng cho health của Jaeger/Collector.
- application-spanmetrics dùng cho service-level RED metrics.

Nếu hai nhóm metric được expose chung một endpoint, có thể dùng một job nhưng vẫn nên gắn labels và dashboard rõ nguồn. Không scrape cùng một metric qua nhiều job ngoài chủ đích vì có thể tạo duplicate series hoặc làm sai phép tổng hợp.

## 12. Dùng spanmetrics cho Service Performance Monitoring

Service Performance Monitoring (SPM) cung cấp góc nhìn tổng quan về hiệu năng service dựa trên metrics được tạo từ trace spans. Một triển khai Jaeger có thể dùng spanmetrics connector để tạo calls và duration histogram, Prometheus làm metrics storage, rồi cấu hình Query/UI sử dụng metrics backend đó nếu phiên bản hỗ trợ.

Luồng khái quát:

~~~text
OTLP spans
    |
    v
Spanmetrics connector
    |
    v
Metrics pipeline
    |
    v
Prometheus
    |
    v
Jaeger Query / SPM UI
~~~

Self-telemetry endpoint không thay thế luồng này. Nếu Prometheus chỉ scrape metrics nội bộ của Jaeger, UI không tự có request rate, error rate và latency histogram của các service ứng dụng.

Cấu hình SPM cụ thể phụ thuộc Jaeger v2 release, query component và Prometheus endpoint. Hãy xác minh feature và cấu hình theo đúng distribution. Cũng cần kiểm tra Prometheus có lưu metrics spanmetrics đủ lâu để dashboard hiển thị cùng khoảng thời gian mong muốn.

## 13. Cardinality và chi phí của spanmetrics

Mỗi tổ hợp label/dimension có thể tạo một time series. Nếu dimensions gồm service, operation, span kind, status và một số HTTP attributes ổn định, cardinality có thể kiểm soát được. Nếu thêm user ID hoặc URL chứa order ID, số series có thể tăng theo số người dùng và request.

Một ví dụ rủi ro:

- service.name có 20 giá trị.
- span.name có 100 operation.
- http.route có 200 route.
- user.id có 100.000 giá trị.

Tích số các dimension có thể tạo cardinality rất lớn dù không phải mọi tổ hợp đều xuất hiện. Prometheus cần RAM và disk để duy trì series; query và compaction cũng tốn tài nguyên.

Thực hành tốt:

- Ưu tiên service.name, span.kind, status.code và operation ổn định.
- Dùng route template như /orders/{id} thay vì URL đầy đủ.
- Không dùng trace ID, span ID, request ID, user ID hoặc session ID làm label.
- Giới hạn số dimension tùy nhu cầu dashboard.
- Theo dõi active series và series churn.
- Kiểm tra metric relabeling và aggregation trước khi đưa vào Prometheus lâu dài.

Nếu cần phân tích theo user hoặc request cụ thể, dùng trace/log có kiểm soát truy cập thay vì metric label có cardinality cao.

## 14. Bảo mật endpoint metrics

Self-telemetry và spanmetrics đều có thể tiết lộ thông tin nội bộ. Metric nội bộ có thể cho biết tên service, topology, queue, lỗi backend và tải hệ thống. Spanmetrics có thể tiết lộ operation, route, status và traffic pattern.

Các biện pháp nên áp dụng:

- Chỉ expose endpoint scrape trong mạng monitoring nội bộ.
- Dùng NetworkPolicy chỉ cho phép Prometheus hoặc scraper được chỉ định.
- Không route endpoint metrics qua public ingress mặc định.
- Nếu endpoint đi qua mạng không tin cậy, dùng TLS và authentication phù hợp.
- Tránh đưa dữ liệu nhạy cảm vào metric labels.
- Giới hạn quyền đọc metrics theo vai trò vận hành.
- Tách endpoint self-telemetry khỏi Query/UI và OTLP ingest nếu topology cho phép.

Prometheus scrape thường dùng pull và có thể chạy trong mạng nội bộ; không nên mặc định endpoint cần public chỉ vì dashboard được truy cập từ bên ngoài. Dashboard có thể truy cập Prometheus qua lớp xác thực riêng mà không expose exporter endpoint.

## 15. Dashboard và cảnh báo nên tách theo mục tiêu

Dashboard cho Jaeger self-telemetry nên tập trung vào:

- Receiver accepted/refused spans.
- Exporter sent/failed spans.
- Queue utilization và enqueue failures.
- Storage request latency và error rate nếu được expose.
- Process memory, CPU và restart count.
- Query API latency/error rate.

Dashboard từ spanmetrics nên tập trung vào:

- Calls hoặc request rate theo service/operation.
- Error rate và status distribution.
- Duration histogram, p50/p90/p95/p99 theo cách tính phù hợp.
- Server/client span comparison.
- Service performance theo environment/version.
- Exemplars để chuyển từ metric bất thường đến trace nếu hỗ trợ.

Cảnh báo nội bộ có thể báo Jaeger exporter fail hoặc queue gần đầy. Cảnh báo spanmetrics có thể báo checkout-api error rate vượt ngưỡng hoặc p95 latency tăng. Định tuyến alert đến đúng đội phụ trách giúp giảm thời gian điều tra.

Không dùng một alert duy nhất kiểu "metrics tăng" mà không phân biệt metric nguồn nào. Ví dụ exporter failed tăng là vấn đề telemetry pipeline; application error rate tăng là vấn đề workload hoặc dependency.

## 16. Chẩn đoán khi không thấy metric mong muốn

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Prometheus không scrape được self-telemetry | Sai bind address/port, Service target hoặc NetworkPolicy | Kiểm tra endpoint trong pod, Service endpoints và scrape target |
| Self-telemetry có nhưng spanmetrics không có | Connector chưa được nối vào traces/metrics pipelines | Kiểm tra component build và pipeline graph |
| Spanmetrics connector chạy nhưng Prometheus không có series | Metrics exporter hoặc scrape job chưa cấu hình | Kiểm tra metrics pipeline và exporter endpoint |
| Calls thấp hơn traffic thực | Head/tail sampling hoặc filter trước connector | Kiểm tra sampling point và span count |
| Calls cao bất thường | Đếm cả client/server/internal spans hoặc duplicate export | Phân tích span.kind và pipeline fan-out |
| Error rate không khớp dashboard ứng dụng | Status mapping hoặc span selection khác nhau | Xác định span đại diện và định nghĩa error |
| Histogram không đúng đơn vị | Duration conversion hoặc bucket config sai | Kiểm tra unit, bucket boundaries và metric schema |
| Prometheus tăng RAM nhanh | Dimensions có cardinality cao | Kiểm tra active series và loại bỏ label động |
| SPM không hiển thị dữ liệu | Jaeger Query chưa trỏ đúng Prometheus hoặc metrics không có | Kiểm tra SPM config, query endpoint và spanmetrics |
| Metric nội bộ bị public | Listener bind rộng hoặc ingress route nhầm | Kiểm tra Service, Ingress, NetworkPolicy và firewall |

## 17. Quy trình xác minh end-to-end

Một bài kiểm tra nhỏ giúp xác nhận hai đường metric thực sự độc lập:

1. Kiểm tra endpoint self-telemetry của Jaeger/Collector từ mạng monitoring.
2. Xác nhận Prometheus scrape target internal metrics ở trạng thái healthy.
3. Gửi một trace thử với service.name và operation đã biết.
4. Xác nhận trace xuất hiện trong Jaeger Query/storage.
5. Xác nhận spanmetrics connector nhận span và metrics pipeline phát metric tương ứng.
6. Kiểm tra Prometheus có calls/duration series với dimensions dự kiến.
7. So sánh metric count với số span đã gửi và quy tắc span kind.
8. Tạo lỗi có kiểm soát trong ứng dụng thử nghiệm để xác minh error metric.
9. Kiểm tra dashboard SPM nếu deployment hỗ trợ.
10. Xác nhận endpoint nội bộ không truy cập được từ mạng không được phép.

Ghi rõ sampling, batch và flush interval trong quá trình thử nghiệm. Metric có thể xuất hiện trễ do flush interval của connector và scrape interval của Prometheus; không kết luận pipeline lỗi ngay khi chưa hết chu kỳ dự kiến.

## 18. Thực hành tốt

- Duy trì hai khái niệm riêng: self-telemetry của Jaeger và application metrics sinh từ span.
- Dùng endpoint nội bộ để theo dõi receiver, exporter, queue, process và query health.
- Dùng spanmetrics connector và metrics pipeline riêng để tạo RED/service metrics.
- Xác minh connector có trong Jaeger v2 distribution và schema đúng phiên bản.
- Chọn server/client span phù hợp; tránh đếm trùng một request.
- Đặt spanmetrics trước sampling nếu cần số liệu từ toàn bộ span mà Collector nhận được; nhớ head sampling ở SDK đã loại dữ liệu trước đó.
- Dùng application metrics độc lập làm nguồn chuẩn cho SLI/SLO quan trọng khi cần count không bị ảnh hưởng bởi trace sampling.
- Giới hạn dimensions để tránh cardinality cao.
- Tách scrape jobs, labels, dashboards và alert ownership.
- Bảo vệ metrics endpoint bằng private network, NetworkPolicy và TLS/auth khi cần.
- Xác minh SPM đọc đúng Prometheus chứa spanmetrics, không phải chỉ self-telemetry.
- Kiểm thử cả đường scrape nội bộ và đường tạo metric từ trace bằng trace fixture.

## 19. Tóm tắt

Endpoint metric nội bộ của Jaeger/Collector cung cấp self-telemetry về sức khỏe tiến trình và pipeline: receiver, exporter, queue, RPC và runtime. Spanmetrics connector tạo metric từ application spans, thường dùng cho calls, errors, duration histogram và Service Performance Monitoring. Hai nhóm metric phục vụ hai câu hỏi khác nhau và cần được cấu hình, scrape, bảo mật, đặt dashboard riêng.

Trong Jaeger v2, hãy giữ trace storage pipeline độc lập với metrics pipeline. Expose self-telemetry qua endpoint nội bộ chỉ dành cho monitoring; nối spanmetrics connector từ traces pipeline sang metrics pipeline và Prometheus nếu distribution hỗ trợ. Kiểm soát span kind, sampling, dimensions và cardinality để metric có ý nghĩa. Khi Prometheus hoặc SPM thiếu dữ liệu, kiểm tra đúng đường nguồn thay vì nhầm endpoint sức khỏe Jaeger với metric hiệu năng của ứng dụng.
