# Ranh giới giữa quan sát bằng CLI và hệ thống thu thập metrics hoặc log tập trung

## Bối cảnh và mục tiêu

Khi một container gặp lỗi, người vận hành thường bắt đầu bằng các lệnh như docker ps, docker inspect, docker stats, docker logs hoặc kubectl describe. Những lệnh này cho câu trả lời nhanh về trạng thái hiện tại: container có đang chạy không, lần thoát gần nhất có mã gì, log gần đây ghi nhận điều gì, CPU và memory đang ở mức nào.

Tuy nhiên, CLI chỉ nhìn thấy dữ liệu mà runtime, node hoặc API server còn cung cấp tại thời điểm truy vấn. Một lần chạy đã kết thúc có thể không còn trong danh sách container; event có thể đã hết thời gian lưu; số liệu của docker stats chỉ phản ánh một thời điểm; log cục bộ có thể bị rotation hoặc mất khi node bị thay thế. Khi sự cố xảy ra lúc nửa đêm hoặc ảnh hưởng nhiều replica trên nhiều node, việc đăng nhập từng máy và chạy lệnh thủ công không tạo được lịch sử thống nhất.

Hệ thống observability tập trung giải quyết nhu cầu khác: thu thập telemetry liên tục từ nhiều workload, lưu dữ liệu theo thời gian, tổng hợp theo service và môi trường, hiển thị xu hướng, phát cảnh báo và hỗ trợ điều tra sau sự cố. Metrics cho biết hệ thống thay đổi ra sao theo thời gian; logs ghi lại sự kiện chi tiết; traces nối các thao tác qua nhiều thành phần trong một request.

Hai lớp bổ trợ nhau:

- **CLI** phù hợp để kiểm tra nhanh, xác minh một giả thuyết và thao tác trực tiếp trên runtime hoặc cluster.
- **Hệ thống tập trung** phù hợp để theo dõi liên tục, so sánh lịch sử, phát hiện bất thường, điều tra trên nhiều node và chia sẻ bằng chứng cho đội vận hành.

Bài học thuộc chương **Quan sát trạng thái, log và dấu vết vận hành** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt quan sát tức thời bằng CLI với telemetry được thu thập liên tục.
- Hiểu giới hạn về thời gian, phạm vi và retention của docker logs, docker stats, events và kubectl.
- Chọn metrics, logs hoặc traces cho từng câu hỏi vận hành.
- Mô tả pipeline thu thập metrics và log từ container đến backend tập trung.
- Hiểu vai trò của Prometheus, exporters, OpenTelemetry Collector và log agents.
- Thiết kế nhãn metrics, tránh cardinality cao và dữ liệu không cần thiết.
- Kết hợp CLI với dashboard, alert và lịch sử telemetry để điều tra sự cố.
- Thiết lập retention, quyền truy cập và bảo vệ dữ liệu quan sát.
- Nhận biết lỗi trong chính pipeline observability.
- Xây dựng quy trình vận hành từ cảnh báo đến xác minh runtime và hậu kiểm.

## CLI cung cấp loại bằng chứng nào?

CLI là giao diện điều khiển trực tiếp tới Docker Engine, container runtime, Kubernetes API hoặc hệ điều hành node. Nó hữu ích vì phản hồi nhanh, có thể chạy khi đang điều tra và không nhất thiết cần một nền tảng metrics/log riêng.

### Docker CLI

Một số lệnh thường dùng:

    docker ps -a
    docker inspect api
    docker stats --no-stream
    docker logs --tail 200 --timestamps api
    docker events --since 30m
    docker top api
    docker system df

Mỗi lệnh trả lời một nhóm câu hỏi:

| Lệnh | Dữ liệu chính | Câu hỏi phù hợp |
|---|---|---|
| docker ps -a | Trạng thái container, image, thời gian chạy | Container nào đang chạy hoặc đã dừng? |
| docker inspect | Cấu hình, state, mount, network, health và metadata | Container được tạo với cấu hình nào? |
| docker stats | CPU, memory, network I/O, block I/O hiện tại | Tài nguyên đang dùng ở thời điểm này ra sao? |
| docker logs | Dòng stdout/stderr được logging driver cung cấp | Ứng dụng vừa ghi thông báo gì? |
| docker events | Sự kiện lifecycle gần đây của daemon | Container start, die, kill hoặc restart khi nào? |
| docker top | Process đang chạy trong container | Process nào hiện tồn tại? |
| docker system df | Dung lượng image, container, volume và build cache | Docker storage đang chiếm bao nhiêu dung lượng? |

Các lệnh này không phải một kho dữ liệu lịch sử thống nhất. Chúng truy vấn runtime hoặc dữ liệu còn được lưu tại host.

### Kubernetes CLI

Trong Kubernetes, kubectl truy vấn API server và các nguồn metrics/log mà cluster cung cấp:

    kubectl get pods -A
    kubectl describe pod api-7c9d
    kubectl logs api-7c9d -c api --tail=200
    kubectl logs api-7c9d -c api --previous
    kubectl get events -A --sort-by=.lastTimestamp
    kubectl top pods -A
    kubectl top nodes

Có thể dùng:

| Lệnh | Dữ liệu chính | Giới hạn cần nhớ |
|---|---|---|
| kubectl get | Trạng thái object hiện tại từ API | Không phải lịch sử mọi lần chuyển trạng thái |
| kubectl describe | Chi tiết object và event liên quan còn lưu | Event có retention giới hạn |
| kubectl logs | Log của container instance được runtime giữ | Không thay thế log archive dài hạn |
| kubectl logs --previous | Log instance trước của container đã restart | Chỉ có nếu runtime còn giữ log đó |
| kubectl get events | Event của cluster trong thời gian lưu | Event có thể bị expire hoặc bị giới hạn |
| kubectl top | CPU/memory gần thời điểm truy vấn qua Metrics API | Phụ thuộc metrics-server; không phải time series dài hạn |
| kubectl get ... -o yaml/json | Spec và status của object | Thể hiện trạng thái API hiện có, không lưu toàn bộ lịch sử thay đổi |

kubectl top thường dựa trên Metrics API do metrics-server cung cấp. Đây là nguồn số liệu ngắn hạn phục vụ quan sát và autoscaling, không phải hệ thống lưu metrics dài hạn. Nếu cần biểu đồ nhiều ngày, so sánh release hoặc truy vấn lịch sử, cần backend time-series riêng.

### Lệnh CLI có thể trả lời tốt câu hỏi hẹp

Ví dụ, nếu một container vừa thoát, inspect có thể cho biết ExitCode, OOMKilled, StartedAt và FinishedAt. docker logs có thể hiển thị log trước khi dừng. docker events có thể cho thấy event die hoặc oom nếu còn trong event stream.

Khi một Pod không Ready, kubectl describe thường cho biết condition, restart count và event như failed scheduling, image pull hoặc probe failure. kubectl logs --previous có thể cho thấy log instance trước.

Đây là các bước điều tra ban đầu hiệu quả. Nhưng nếu cần biết CPU tăng từ lúc nào, memory có tăng dần trong ba giờ trước crash hay không, error rate bắt đầu tăng sau release nào, hoặc nhiều replica trên các node khác có cùng biểu hiện không, CLI đơn lẻ không cung cấp đủ lịch sử và phép tổng hợp.

## Giới hạn tự nhiên của quan sát bằng CLI

### Dữ liệu mang tính thời điểm

docker stats và kubectl top là ảnh chụp hoặc số liệu gần hiện tại. Nếu CPU tăng vọt trong 20 giây rồi trở lại bình thường, người vận hành chạy lệnh sau đó có thể không thấy đỉnh tải.

Một lần đo không cho biết:

- Baseline bình thường của service.
- Xu hướng tăng hoặc giảm.
- Peak đã xảy ra trước thời điểm truy vấn.
- Thời điểm bắt đầu bất thường.
- Mối liên hệ với release, traffic hoặc thay đổi cấu hình.

Muốn trả lời các câu hỏi này, cần thu thập định kỳ và lưu time series.

### Phạm vi quan sát thường hẹp

CLI thường truy vấn một daemon, một host, một namespace hoặc một object. Có thể dùng vòng lặp hoặc script để truy vấn nhiều container, nhưng việc tổng hợp, đồng bộ thời gian, phân quyền và lưu kết quả vẫn là trách nhiệm của người viết công cụ.

Trong cluster có hàng trăm node và hàng nghìn Pod, thao tác thủ công khó tạo được góc nhìn nhất quán. Hệ thống tập trung nhận dữ liệu từ nhiều node rồi cho phép lọc theo cluster, namespace, workload, service hoặc phiên bản.

### Retention phụ thuộc runtime và node

Log cục bộ có thể bị rotation, container bị xóa hoặc node được thay thế. Docker events có giới hạn buffer. Kubernetes events thường chỉ được lưu trong thời gian hữu hạn. Log của container instance trước chỉ có thể đọc nếu runtime còn giữ dữ liệu.

Nếu cần điều tra một sự cố xảy ra tuần trước, dữ liệu tại node có thể đã mất. Hệ thống tập trung cần nhận dữ liệu trước khi nó bị xóa ở nguồn và có chính sách retention phù hợp.

### Không có baseline và cảnh báo liên tục

CLI không tự theo dõi một ngưỡng trong suốt ngày đêm. Người vận hành có thể chạy lệnh định kỳ, nhưng nếu không có scheduler, lưu trữ, đánh giá ngưỡng và thông báo, một sự cố có thể diễn ra giữa hai lần kiểm tra.

Metrics backend có thể tính rate, percentile, error ratio và so sánh với baseline. Alerting engine đánh giá rule liên tục và gửi cảnh báo đến kênh trực ca.

### Khó tương quan nhiều loại dữ liệu

Một dòng log lỗi riêng lẻ không cho biết tỷ lệ lỗi của toàn service. Một metric CPU cao không tự giải thích request nào gây tải. Một trace chậm có thể chỉ ra service downstream đang giữ thời gian xử lý.

CLI có thể mở từng nguồn, nhưng người vận hành phải tự liên kết timestamp, container ID, Pod, node và release. Hệ thống observability có thể dùng cùng service identity, labels, trace ID và timestamp để chuyển giữa metrics, logs và traces.

### Phụ thuộc quyền truy cập và tình trạng node

Đăng nhập node hoặc gọi Docker socket thường cần quyền cao. Khi node bị treo, disk đầy hoặc daemon không phản hồi, chính CLI tại node có thể không sử dụng được. Telemetry đã chuyển đến backend bên ngoài vẫn có thể tồn tại để điều tra, miễn là pipeline đã gửi dữ liệu trước đó.

## Metrics, logs và traces trả lời các câu hỏi khác nhau

Observability không phải một loại dữ liệu duy nhất. Ba tín hiệu phổ biến bổ sung cho nhau.

### Metrics: xu hướng và mức độ

Metrics là số liệu có cấu trúc, thường được thu thập theo chu kỳ và gắn nhãn. Ví dụ:

- CPU usage theo container hoặc service.
- Memory working set.
- Số request mỗi giây.
- Tỷ lệ request lỗi.
- Latency histogram.
- Số lần restart.
- Số message trong queue.
- Dung lượng filesystem còn trống.

Metrics phù hợp để trả lời:

- Service có đang chậm hơn bình thường không?
- Error rate bắt đầu tăng từ lúc nào?
- Memory có tăng đều trước khi container bị OOM không?
- Một node có CPU saturation hay disk pressure không?
- Sau release mới, p95 latency có thay đổi không?

Metrics thường tiết kiệm dung lượng hơn logs cho xu hướng dài hạn, nhưng không chứa đầy đủ ngữ cảnh của từng request.

### Logs: sự kiện và ngữ cảnh chi tiết

Logs là các bản ghi sự kiện theo thời gian. Một log record có thể chứa timestamp, severity, service, message, trace ID và một số thuộc tính có cấu trúc.

Logs phù hợp để trả lời:

- Request cụ thể bị lỗi ở bước nào?
- Ứng dụng nhận exception nào?
- Database trả về mã lỗi gì?
- Một container đã ghi thông báo gì ngay trước khi restart?
- Người dùng hoặc tác vụ nào gặp lỗi, nếu dữ liệu đó được ghi hợp lệ?

Logs có thể rất lớn và có thể chứa dữ liệu nhạy cảm. Cần chọn log level, sampling, redaction và retention hợp lý.

### Traces: đường đi của một request

Distributed trace nối các span qua nhiều service. Mỗi span thể hiện một thao tác và thời gian thực hiện. Trace phù hợp để trả lời:

- Request chậm ở service nào?
- Thời gian bị tiêu tốn ở database, cache hay API downstream?
- Một request đi qua những thành phần nào?
- Lỗi bắt đầu ở span nào?

Trace không thay thế metrics hoặc logs. Metrics cho thấy phạm vi và xu hướng; logs cung cấp sự kiện; traces nối các thao tác của một request.

### Bảng chọn tín hiệu

| Câu hỏi | Tín hiệu nên dùng đầu tiên | CLI hỗ trợ |
|---|---|---|
| Container hiện có chạy không? | Runtime state | docker ps, kubectl get |
| CPU/memory hiện tại là bao nhiêu? | Metrics gần nhất | docker stats, kubectl top |
| Memory đã tăng thế nào trong 6 giờ? | Time-series metrics | CLI chỉ đo hiện tại, trừ khi đã lưu mẫu |
| Lỗi nào xuất hiện trong request cụ thể? | Logs và trace | docker logs/kubectl logs cho log còn giữ |
| Release nào làm error rate tăng? | Metrics + deployment events + logs | CLI xác minh release/object |
| Request chậm ở service downstream nào? | Distributed traces | CLI có thể kiểm tra trạng thái service |
| Node có disk pressure không? | Node metrics và events | kubectl describe node, df trên node |

## Kiến trúc thu thập telemetry tập trung

Một hệ thống tập trung thường có các bước: instrumentation hoặc runtime source, collector/agent, transport, storage và query/alert.

    Container / Application / Node
          |              |
          |              +-- Runtime and host metrics
          |
          +-- Application metrics, logs, traces
                         |
                         v
                 Node or sidecar agent
                         |
                         v
                 Collector / gateway
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
          Metrics      Logs       Traces
          backend     backend     backend
             |           |           |
             +-----------+-----------+
                         |
                         v
                Dashboard / Query
                         |
                         v
                 Alerting / On-call

Không nhất thiết phải triển khai ba backend khác nhau. Một nền tảng có thể hỗ trợ nhiều tín hiệu, nhưng cách lưu, truy vấn và retention của từng loại vẫn khác nhau.

### Nguồn metrics

Nguồn metrics thường gồm:

- Application instrumentation: ứng dụng xuất số request, lỗi, latency và business metrics.
- Runtime/container metrics: CPU, memory, network, block I/O và trạng thái container.
- Node exporter hoặc agent: CPU, memory, filesystem, disk, network và kernel metrics.
- cAdvisor hoặc nguồn tương đương: tài nguyên theo container/cgroup.
- kube-state-metrics: trạng thái object Kubernetes như Deployment, Pod, Job và resource requests/limits.
- Metrics từ database, queue, ingress, proxy và dependency.

Không phải mọi metric đều có sẵn chỉ vì đã cài agent. Ứng dụng cần instrument những hành vi nghiệp vụ quan trọng; runtime metrics không tự cho biết số đơn hàng thành công hoặc tỷ lệ request lỗi theo endpoint.

### Nguồn logs

Log có thể đến từ:

- stdout/stderr do container runtime lưu.
- File log do ứng dụng hoặc daemon tạo.
- Kubernetes CRI log files trên node.
- Audit log từ API server hoặc nền tảng.
- Log của proxy, ingress, database và hệ thống bên ngoài.

Node agent như Fluent Bit, Vector hoặc OpenTelemetry Collector có thể đọc log, parse định dạng, thêm metadata và chuyển tới backend. Agent cần theo dõi file rotation, offset, retry và buffer để tránh mất hoặc gửi trùng log.

### OpenTelemetry Collector

OpenTelemetry Collector là thành phần nhận, xử lý và xuất telemetry. Một pipeline có thể gồm:

- Receiver: nhận OTLP, Prometheus scrape hoặc nguồn log tương ứng.
- Processor: batch, filter, transform, enrich resource attributes, redact dữ liệu.
- Exporter: gửi metrics, logs hoặc traces đến backend.
- Extensions: health check, authentication hoặc thành phần vận hành khác.

Collector có thể chạy dạng agent trên node hoặc gateway tập trung. Agent gần workload giúp đọc nguồn cục bộ và gắn metadata node; gateway giúp áp dụng policy, batching và routing chung. Cần sizing CPU/memory và buffer vì collector cũng là workload có thể quá tải.

### Prometheus và time-series metrics

Prometheus thường scrape endpoint metrics theo chu kỳ, lưu time series và cung cấp PromQL để truy vấn. Các target có thể là application endpoint hoặc exporter.

Ví dụ cấu hình rút gọn:

    scrape_configs:
      - job_name: api
        scrape_interval: 15s
        static_configs:
          - targets:
              - api:8080

Trong môi trường Kubernetes, service discovery thường được cấu hình để tìm Pod hoặc Service theo label và annotation. Không nên giữ static target cho một tập Pod thay đổi liên tục nếu nền tảng có cơ chế discovery phù hợp.

Prometheus có thể đánh giá alert rule hoặc chuyển alert đến Alertmanager. Với quy mô lớn hoặc nhiều cluster, có thể cần remote write, federation hoặc một backend tương thích Prometheus để lưu dài hạn và truy vấn liên vùng.

## Metrics có cấu trúc và vấn đề cardinality

### Time series là gì?

Một time series được xác định bởi tên metric và tập labels. Ví dụ:

    http_requests_total{service="api",method="GET",status="200"}

Mỗi tổ hợp label tạo một series riêng. Khi có nhiều tổ hợp, số series tăng và chi phí memory, storage, ingestion và query cũng tăng.

### Tránh label có giá trị biến thiên cao

Không nên dùng các giá trị gần như duy nhất cho mỗi request làm metric label:

- user_id.
- email.
- request_id.
- trace_id.
- URL đầy đủ có ID động.
- session_id.
- IP client nếu tập giá trị quá lớn và không có lý do rõ ràng.

Các giá trị này phù hợp hơn trong logs hoặc traces, nơi có cách lưu và truy vấn khác. Metric labels nên là tập giá trị giới hạn như service, method, status class, region hoặc operation type.

Ví dụ, thay vì:

    http_requests_total{user_id="928374",request_id="abc..."}

dùng:

    http_requests_total{service="api",method="GET",status_class="2xx"}

Cardinality cao có thể khiến metrics backend tăng chi phí hoặc từ chối ingest. Cần review labels trước khi đưa metric mới vào production.

### Chọn metric hữu ích

Một số metric vận hành phổ biến:

- Counter: tổng số request, lỗi, restart hoặc message.
- Gauge: số connection hiện tại, memory usage, queue depth.
- Histogram: phân phối latency hoặc kích thước request.
- Summary: một số thống kê quantile do client tính, có giới hạn khi tổng hợp giữa instance.

Với latency, histogram thường thuận tiện cho việc tổng hợp percentile trên nhiều replica. Hãy chọn bucket phù hợp với thời gian đáp ứng mục tiêu.

## Log tập trung: thu thập, parse và lưu trữ

### Agent trên node

Một log agent có thể theo dõi file CRI/Docker log, đọc từng record và gửi về collector. Trong Kubernetes, agent thường được triển khai dưới dạng DaemonSet để mỗi node có một instance.

Agent cần:

- Đọc log từ đường dẫn runtime.
- Theo dõi inode/offset để tiếp tục đọc sau rotation.
- Thêm metadata cluster, namespace, Pod, container và node.
- Parse JSON hoặc định dạng ứng dụng.
- Redact token, password và dữ liệu cá nhân.
- Batch và retry khi backend tạm thời không sẵn sàng.
- Giới hạn buffer để không làm đầy disk node.

Nếu agent giữ spool trên disk, spool directory cũng cần quota và alert. Nếu buffer chỉ ở memory, restart agent có thể làm mất dữ liệu chưa gửi.

### Backend logs

Một số backend phổ biến:

- Loki: lưu log theo stream labels và hỗ trợ truy vấn nội dung.
- Elasticsearch/OpenSearch: index log để tìm kiếm và phân tích.
- Backend logging của cloud provider.
- Nền tảng observability hỗ trợ logs cùng metrics/traces.

Chọn backend theo khối lượng, tốc độ ingest, truy vấn, retention, phân quyền, chi phí và khả năng vận hành. Không chọn chỉ dựa trên tên công nghệ.

### Cấu trúc log

Log có cấu trúc giúp truy vấn và tương quan tốt hơn. Ví dụ JSON:

    {
      "timestamp": "2026-12-01T10:15:30Z",
      "level": "ERROR",
      "service": "api",
      "version": "2.4.1",
      "message": "database connection failed",
      "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
    }

Các trường service, version và trace_id giúp liên kết log với deployment và trace. Không ghi credential, token hoặc toàn bộ payload request nếu không cần thiết.

### Retention và chi phí

Retention cần phân biệt:

- Local runtime retention trên node.
- Buffer/spool của agent.
- Retention ở log backend.
- Archive hoặc object storage dài hạn.

Ví dụ, node có thể giữ log vài giờ để agent đọc; backend giữ log vận hành 14 ngày; audit log quan trọng được lưu theo chính sách riêng. Đây chỉ là mô hình minh họa, thời hạn thực tế cần theo yêu cầu tổ chức.

Dung lượng log phụ thuộc log rate, số replica, kích thước record, compression, index overhead và retention. Ước lượng sơ bộ:

    Dung lượng thô = log bytes/giây x số giây lưu

Sau đó cộng overhead của index, replication, metadata và buffer. Dùng số liệu thực tế để sizing và đặt budget.

## Dashboard và cảnh báo

### Dashboard không chỉ là tập biểu đồ

Một dashboard tốt giúp trả lời câu hỏi vận hành cụ thể:

- Service có đang đáp ứng SLO không?
- Request rate, error rate và latency thay đổi ra sao?
- Replica nào có memory hoặc CPU bất thường?
- Restart hoặc OOM có tăng sau release không?
- Node nào gần đầy disk?
- Logging pipeline có dropped records hoặc backlog không?

Nên có dashboard theo service, cluster và node. Dùng biến lọc environment, namespace, service và version để người trực ca thu hẹp phạm vi nhanh.

### Alert dựa trên tác động

Tránh tạo cảnh báo cho mọi metric tăng nhẹ. Alert nên ưu tiên tín hiệu thể hiện người dùng hoặc dịch vụ đang bị ảnh hưởng:

- Error ratio vượt ngưỡng trong một khoảng thời gian.
- p95/p99 latency vượt SLO.
- Request throughput giảm bất thường khi traffic vẫn tồn tại.
- Container restart/OOM tăng liên tục.
- Node memory/disk pressure.
- Log ingestion lag hoặc dropped records.
- Metrics target không scrape được.

Một alert nên có tên, severity, mô tả tác động, điều kiện, thời gian giữ ngưỡng, dashboard liên quan và runbook.

### Ví dụ Prometheus alert rule

    groups:
      - name: api-alerts
        rules:
          - alert: ApiHighErrorRate
            expr: |
              sum(rate(http_requests_total{service="api",status=~"5.."}[5m]))
              /
              sum(rate(http_requests_total{service="api"}[5m]))
              > 0.05
            for: 10m
            labels:
              severity: page
            annotations:
              summary: API error rate is high
              description: More than 5 percent of API requests failed.

Đây là ví dụ minh họa. Cần bảo đảm metric tồn tại, labels đúng và mẫu số không bằng 0; production rule nên xử lý trường hợp không có traffic và định nghĩa rõ service scope.

## Kết hợp CLI với hệ thống tập trung khi điều tra

Một quy trình hiệu quả bắt đầu từ tín hiệu tập trung rồi dùng CLI xác minh ở nguồn.

### Bước 1: Nhận cảnh báo hoặc phát hiện trên dashboard

Ví dụ alert báo error rate của service api tăng sau một lần deployment. Dashboard cho biết:

- Thời điểm bắt đầu tăng lỗi.
- Version đang chạy.
- Namespace và cluster bị ảnh hưởng.
- Số replica bị lỗi.
- CPU, memory và latency trong cùng khoảng thời gian.

Metrics giúp xác định phạm vi và timeline trước khi đăng nhập node.

### Bước 2: Tìm log theo service, version và trace ID

Truy vấn logs backend để tìm exception cùng thời điểm. Nếu log có trace ID, mở trace tương ứng để xem service nào gây lỗi hoặc chậm.

Không bắt đầu bằng việc tải toàn bộ log của mọi container. Lọc theo thời gian, service, severity và trace ID để giảm nhiễu.

### Bước 3: Dùng kubectl hoặc Docker CLI xác minh runtime

Ví dụ Kubernetes:

    kubectl get pods -n production -o wide
    kubectl describe pod api-7c9d -n production
    kubectl logs api-7c9d -n production -c api --tail=200
    kubectl get events -n production --sort-by=.lastTimestamp

Ví dụ Docker:

    docker ps -a
    docker inspect api
    docker stats --no-stream api
    docker logs --tail 200 --timestamps api

CLI giúp xác minh Pod/container hiện tại có đúng image, config, restart count, health state và log tại node hay không.

### Bước 4: Kiểm tra node khi có dấu hiệu hạ tầng

Nếu metrics cho thấy disk pressure hoặc memory pressure, kiểm tra node bằng công cụ hệ điều hành và runtime:

    df -h
    df -i
    free -m
    docker system df

Trong Kubernetes, kiểm tra node conditions và events:

    kubectl describe node NODE_NAME
    kubectl get events -A --sort-by=.lastTimestamp

CLI cung cấp dữ liệu tại node; metrics tập trung giúp biết pressure bắt đầu từ khi nào và ảnh hưởng bao nhiêu workload.

### Bước 5: Ghi nhận kết quả và cập nhật runbook

Sau khi xử lý, lưu timeline, nguyên nhân, phạm vi ảnh hưởng, release liên quan, bằng chứng metrics/log/CLI và hành động khắc phục. Nếu thiếu telemetry cần thiết, bổ sung instrumentation hoặc collector cho lần sau.

## Hệ thống tập trung cũng có giới hạn

Không nên coi dashboard là sự thật tuyệt đối. Telemetry pipeline có thể mất dữ liệu hoặc trễ.

### Scrape gap và ingest delay

Metrics có thể không được scrape nếu target down, network lỗi hoặc Prometheus quá tải. Log có thể đến backend trễ do agent queue hoặc retry. Một dashboard có khoảng trống không đồng nghĩa workload không phát sinh sự kiện.

Theo dõi:

- Scrape success và scrape duration.
- Target availability.
- Collector queue depth.
- Exporter retry/failure.
- Log ingestion lag.
- Dropped log records.
- Backend storage saturation.

### Clock skew

Nếu node và backend lệch thời gian, timeline log/trace có thể khó ghép. Dùng NTP hoặc cơ chế đồng bộ thời gian của nền tảng; giữ timestamp nguồn và timestamp nhận nếu pipeline hỗ trợ.

### Sampling và dữ liệu bị lược bỏ

Trace sampling giảm chi phí nhưng có thể bỏ qua request lỗi nếu policy không phù hợp. Log sampling có thể bỏ các bản ghi lặp. Metrics aggregation có thể làm mất chi tiết theo từng instance.

Hãy hiểu policy sampling và bảo đảm lỗi quan trọng có đường giữ lại, chẳng hạn tail-based sampling theo error/latency nếu nền tảng hỗ trợ.

### Backend là một dependency vận hành

Nếu observability backend down, ứng dụng vẫn có thể hoạt động nhưng người vận hành mất khả năng quan sát. Collector/agent cần buffer và retry có giới hạn; không để queue không giới hạn làm đầy disk hoặc memory. Cần alert cho chính backend và pipeline của nó.

### Dữ liệu sai hoặc thiếu nhãn

Metric không có label service/version phù hợp sẽ khó gắn với deployment. Log không có timestamp chuẩn hoặc metadata container sẽ khó tìm. Trước khi mở rộng hệ thống, thống nhất resource attributes và naming conventions.

## Bảo mật và quản trị dữ liệu observability

Telemetry có thể chứa tên người dùng, địa chỉ IP, URL, payload, SQL query, token hoặc thông tin nội bộ. Cần quản trị như một tập dữ liệu có độ nhạy phù hợp.

- Redact credential và dữ liệu cá nhân trước khi export.
- Hạn chế quyền truy vấn theo team, namespace và môi trường.
- Mã hóa đường truyền agent-to-collector và collector-to-backend.
- Dùng authentication cho scrape endpoint và OTLP receiver khi cần.
- Không mở metrics endpoint ra mạng công cộng nếu không có kiểm soát.
- Đặt retention theo mục đích, quy định và chi phí.
- Ghi audit cho thao tác export hoặc truy cập dữ liệu nhạy cảm.
- Giới hạn labels có thể chứa dữ liệu nhận dạng.
- Tách audit/security logs khỏi log debug thông thường nếu cần chính sách lưu giữ khác.

Không gửi toàn bộ environment hoặc request body vào log chỉ để tăng khả năng chẩn đoán.

## Chọn CLI hay hệ thống tập trung?

| Tình huống | CLI phù hợp | Hệ thống tập trung phù hợp |
|---|---|---|
| Kiểm tra container có đang chạy | docker ps | Dashboard trạng thái workload có thể hỗ trợ tổng quan |
| Xem log vài phút gần nhất | docker logs hoặc kubectl logs | Log explorer nếu cần lọc nhiều replica |
| Điều tra sự cố xảy ra hôm qua | Chỉ hữu ích nếu dữ liệu nguồn còn | Metrics/log backend có retention |
| So sánh trước và sau release | Cần tự thu thập và so sánh | Dashboard theo version/deployment marker |
| Theo dõi 100 node liên tục | Script CLI có giới hạn vận hành | Agent, collector và backend |
| Xác minh cấu hình một container | docker inspect hoặc kubectl get | Backend có thể lưu config/deployment metadata |
| Phát cảnh báo khi error rate tăng | CLI không tự trực ca | Alerting engine |
| Debug syscall hoặc filesystem trên node | CLI/node tools cần thiết | Metrics/log tập trung định hướng node cần kiểm tra |
| Điều tra request qua nhiều service | Logs thủ công có thể khó nối | Trace backend và trace ID trong logs |
| Xác minh pipeline telemetry có mất dữ liệu | Kiểm tra agent/collector trực tiếp | Dashboard health của pipeline |

Chọn theo câu hỏi và thời gian cần quan sát. CLI không phải công cụ lỗi thời; nó là lớp xác minh trực tiếp. Hệ thống tập trung không thay thế khả năng inspect chi tiết của runtime.

## Bài thực hành: điều tra service bằng cả CLI và telemetry

Mục tiêu là phân biệt dữ liệu tức thời với dữ liệu lịch sử, sau đó kết hợp chúng để giải thích một sự cố.

### Bước 1: Kiểm tra runtime bằng CLI

Với Docker:

    docker ps -a
    docker stats --no-stream
    docker logs --tail 100 api
    docker inspect api

Ghi lại trạng thái, restart, resource usage và log gần nhất. Lưu ý đây là dữ liệu ở thời điểm thực hiện lệnh.

Với Kubernetes:

    kubectl get pods -n lab -o wide
    kubectl top pods -n lab
    kubectl describe pod api -n lab
    kubectl logs api -n lab --tail=100

Nếu container đã restart, thử --previous khi runtime còn giữ log.

### Bước 2: Thu thập metrics liên tục

Dùng Prometheus hoặc nền tảng tương đương để thu thập tối thiểu:

- CPU usage theo container.
- Memory working set.
- Restart count.
- Request rate.
- Error rate.
- Request latency.

Chọn scrape interval phù hợp với mục tiêu quan sát. Không tạo label request_id hoặc user_id cho các metric này.

### Bước 3: Thu thập log tập trung

Cấu hình agent đọc stdout/stderr của workload và gửi đến log backend. Thêm metadata service, environment, namespace, Pod/container và version. Bảo đảm secret và dữ liệu cá nhân được redact.

Tìm log theo service và khoảng thời gian thay vì tải mọi log của cluster.

### Bước 4: Tạo một sự cố lab có kiểm soát

Có thể chạy một endpoint thử nghiệm trả lỗi theo tỷ lệ hoặc tạo một worker xử lý chậm. Ghi nhận thời điểm bắt đầu và kết thúc thử nghiệm.

Quan sát:

- CLI có thể cho thấy log và resource hiện tại.
- Metrics cho thấy error rate/latency thay đổi theo thời gian.
- Logs cho biết exception hoặc thông điệp chi tiết.
- Trace, nếu được instrument, cho thấy span nào chiếm thời gian.

### Bước 5: Dựng timeline

Tạo timeline gồm:

1. Thời điểm release hoặc khởi động workload.
2. Thời điểm metrics bắt đầu lệch baseline.
3. Log đầu tiên có lỗi.
4. Container restart hoặc health check failure.
5. Thời điểm người vận hành chạy CLI xác minh.
6. Thời điểm khắc phục và metrics trở lại bình thường.

Đối chiếu timestamp và timezone giữa node, collector và backend.

### Bước 6: Kiểm tra pipeline

Tạm dừng collector trong lab hoặc làm backend không nhận dữ liệu nếu môi trường cho phép. Quan sát queue, retry, ingest lag và dropped records. Khôi phục collector và xác định dữ liệu nào được gửi lại, dữ liệu nào mất.

Không thử gây gián đoạn telemetry trong production.

### Bước 7: Viết kết luận vận hành

Báo cáo nên phân biệt:

- Điều được xác nhận trực tiếp bằng CLI.
- Xu hướng được xác nhận bằng metrics lịch sử.
- Nguyên nhân chi tiết được hỗ trợ bởi logs/traces.
- Khoảng thời gian thiếu telemetry.
- Những giả thuyết chưa đủ bằng chứng.
- Thay đổi cần thực hiện trong alert, instrumentation hoặc retention.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| docker stats là lịch sử CPU/memory | Đây chủ yếu là số liệu tức thời; cần time-series backend để xem xu hướng |
| kubectl top thay thế Prometheus | Metrics API phục vụ số liệu gần hiện tại, không phải kho lịch sử dài hạn |
| docker logs luôn lưu toàn bộ log | Retention phụ thuộc driver, rotation và vòng đời container |
| kubectl get events lưu vĩnh viễn | Event có retention giới hạn và có thể bị expire |
| Có dashboard nghĩa là mọi telemetry đều đầy đủ | Scrape, collector, network và backend có thể mất dữ liệu |
| Metrics giải thích đầy đủ từng lỗi request | Metrics cho xu hướng; logs/traces cung cấp ngữ cảnh chi tiết |
| Log tập trung tự động có metadata đúng | Agent cần parse và gắn resource attributes/labels phù hợp |
| Thêm mọi ID vào metric label giúp debug | Cardinality cao làm tăng chi phí và có thể gây quá tải backend |
| Collector luôn gửi được log | Buffer có giới hạn; backend chậm có thể gây delay hoặc drop |
| CLI không còn cần khi có observability platform | CLI vẫn cần để xác minh cấu hình và trạng thái runtime tại nguồn |
| Backend tập trung không cần được giám sát | Pipeline, collector và storage cũng cần metrics, alerts và capacity |
| Lưu log càng lâu càng tốt | Retention cần cân bằng điều tra, bảo mật, quy định và chi phí |

## Ghi nhớ

CLI như docker ps, inspect, stats, logs, events và kubectl get/describe/logs/top là công cụ quan sát trực tiếp, nhanh và phù hợp để xác minh trạng thái hoặc điều tra một workload cụ thể. Dữ liệu CLI thường mang tính thời điểm, phạm vi hẹp và retention phụ thuộc runtime, node hoặc API.

Metrics, logs và traces tập trung cung cấp lịch sử, tổng hợp đa node, dashboard, alert và khả năng tương quan. Metrics cho xu hướng và mức độ; logs ghi sự kiện chi tiết; traces nối request qua nhiều service. Collector và agent phải được theo dõi vì chính pipeline telemetry cũng có thể trễ, mất dữ liệu hoặc quá tải.

Quy trình tốt dùng hệ thống tập trung để phát hiện và xác định timeline, sau đó dùng CLI để xác minh runtime, cấu hình và node. Gắn metadata nhất quán, kiểm soát cardinality, bảo vệ dữ liệu nhạy cảm và đặt retention phù hợp. Không coi một lệnh CLI là lịch sử đầy đủ, cũng không coi dashboard là bằng chứng tuyệt đối khi pipeline có khoảng trống.
