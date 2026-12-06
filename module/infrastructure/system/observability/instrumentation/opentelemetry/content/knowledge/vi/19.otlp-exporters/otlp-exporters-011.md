# Chọn exporter theo khả năng của Collector hoặc backend

Exporter quyết định telemetry được chuyển đến đâu và theo giao thức nào. Trong ứng dụng Java/Spring Boot, OpenTelemetry SDK có thể xuất dữ liệu trực tiếp đến backend hoặc gửi OTLP đến OpenTelemetry Collector. Collector sau đó có thể giữ nguyên OTLP, chuyển đổi định dạng, lọc dữ liệu, định tuyến nhiều đích hoặc dùng exporter chuyên biệt của nhà cung cấp.

Việc chọn exporter cần dựa trên hai phía cùng lúc: **Collector có component exporter nào trong bản phân phối đang chạy** và **backend đích thực sự nhận được signal nào qua giao thức nào**. Một exporter có trong tài liệu nhưng không được đóng gói trong Collector image hiện tại sẽ không dùng được. Ngược lại, backend hỗ trợ OTLP không có nghĩa mọi phiên bản hoặc mọi signal đều được bật ở endpoint đó.

Bài này hướng dẫn chọn exporter cho traces, metrics và logs trong kiến trúc Java/Spring Boot → Collector → backend. Trọng tâm gồm OTLP-native backend, exporter chuyên biệt, Prometheus Remote Write, fan-out, khả năng tương thích dữ liệu, xác thực, độ tin cậy, chi phí vận hành và cách kiểm chứng trước khi triển khai.

## Phân biệt exporter của ứng dụng và exporter của Collector

Hai vị trí có exporter nhưng vai trò khác nhau:

- **Exporter trong ứng dụng** nhận dữ liệu từ OpenTelemetry SDK và gửi ra khỏi JVM. Trong phần lớn kiến trúc, ứng dụng dùng OTLP exporter để gửi đến Collector.
- **Exporter trong Collector** nhận dữ liệu đã qua receiver/processors rồi chuyển đến backend. Collector có thể dùng OTLP exporter, exporter theo giao thức khác hoặc exporter do nhà cung cấp cung cấp.

~~~mermaid
flowchart LR
    A["Spring Boot<br/>OpenTelemetry SDK"] --> B["OTLP exporter<br/>trong JVM"]
    B --> C["Collector<br/>OTLP receiver"]
    C --> D["Batch / filter / transform"]
    D --> E["Exporter A<br/>OTLP"]
    D --> F["Exporter B<br/>Prometheus Remote Write"]
    D --> G["Exporter C<br/>Vendor-specific"]
    E --> H["Backend nhận OTLP"]
    F --> I["Metrics backend"]
    G --> J["Backend chuyên biệt"]
~~~

Giữ giao thức OTLP giữa ứng dụng và Collector giúp ứng dụng ít phụ thuộc vào backend cuối. Khi thay đổi backend, nhóm vận hành thường chỉ cần đổi cấu hình Collector, miễn là backend mới có exporter tương thích và dữ liệu có thể được ánh xạ phù hợp.

Gửi trực tiếp từ SDK đến backend có thể hợp lý với một hệ thống nhỏ hoặc backend OTLP-native có endpoint ổn định. Tuy nhiên, cách này đưa credentials, retry policy, endpoint và thay đổi backend vào cấu hình từng ứng dụng. Với nhiều service, Collector thường tạo ranh giới quản trị tốt hơn.

## Quyết định theo khả năng nhận dữ liệu của backend

Trước khi chọn component, hãy lập bảng khả năng của backend:

| Câu hỏi | Điều cần xác minh |
|---|---|
| Backend nhận OTLP không? | Có OTLP/gRPC, OTLP/HTTP hay cả hai |
| Nhận signal nào? | Traces, metrics, logs; có thể không hỗ trợ đồng đều |
| Có yêu cầu endpoint riêng? | Host, port, path, tenant hoặc ingest endpoint |
| Có yêu cầu xác thực? | API key, bearer token, mTLS, cloud identity hoặc headers |
| Có giới hạn dữ liệu? | Payload size, request rate, cardinality, retention |
| Có yêu cầu mapping? | Semantic conventions, metric naming, resource attributes, histogram |
| Có hỗ trợ tính năng cần thiết? | Exemplars, trace context trong logs, histogram, temporality |
| Có yêu cầu định tuyến? | Region, tenant, project hoặc data stream |

Đừng chọn exporter chỉ dựa trên tên sản phẩm. Kiểm tra tài liệu ingest của backend, phiên bản dịch vụ, endpoint được cấp cho workspace/project và signal đã được bật. Một endpoint nhận traces không nhất thiết nhận metrics hoặc logs.

## Các nhóm exporter thường gặp

| Nhóm exporter | Đầu nhận | Signal thường gặp | Khi phù hợp |
|---|---|---|---|
| OTLP gRPC | OTLP receiver qua gRPC/HTTP2 | Traces, metrics, logs tùy backend | Backend hoặc gateway nhận OTLP/gRPC |
| OTLP HTTP | OTLP receiver qua HTTP | Traces, metrics, logs tùy backend | Backend nhận OTLP/HTTP hoặc mạng ưu tiên HTTP |
| Prometheus Remote Write | Remote Write receiver/API | Metrics | Backend metrics hỗ trợ Prometheus Remote Write |
| Prometheus scrape endpoint | Prometheus server scrape | Metrics | Mô hình pull-based, Collector hoặc ứng dụng expose endpoint metrics |
| Vendor-specific exporter | API/gateway của nhà cung cấp | Tùy component | Cần authentication, mapping hoặc tính năng riêng của backend |
| Debug exporter | Console/log output | Dữ liệu phục vụ debug | Phát triển và xác minh pipeline, không phải nơi lưu trữ production |

Không phải mọi nhóm exporter đều có trong mọi bản Collector. Một số component thuộc Collector Contrib hoặc bản phân phối của nhà cung cấp; một số component chỉ hỗ trợ một signal. Kiểm tra danh sách component của đúng binary/image trước khi viết cấu hình.

## Khi nào nên chọn OTLP exporter?

OTLP là lựa chọn phù hợp khi backend hoặc gateway đích hỗ trợ OTLP và không cần chuyển đổi đặc biệt. Có hai component thường gặp trong Collector:

- **otlp:** gửi qua gRPC.
- **otlphttp:** gửi qua HTTP.

Ví dụ cấu hình Collector chuyển traces, metrics và logs đến một endpoint OTLP/gRPC:

~~~yaml
exporters:
  otlp/observability:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/observability]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/observability]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/observability]
~~~

insecure: true chỉ phù hợp với mạng phát triển cô lập hoặc kết nối đã được bảo vệ theo cách khác. Production nên cấu hình TLS và xác thực theo backend. Endpoint ví dụ cần được thay bằng endpoint thật, bao gồm đúng port và yêu cầu của dịch vụ.

Nếu backend nhận OTLP/HTTP:

~~~yaml
exporters:
  otlphttp/observability:
    endpoint: https://telemetry.example.net
    headers:
      X-Tenant-ID: team-orders
~~~

Với exporter OTLP/HTTP, endpoint thường là base URL; exporter thêm đường dẫn theo signal. Nếu backend yêu cầu path riêng hoặc prefix, xác minh semantics của exporter và tài liệu backend trước khi cấu hình. Không thêm /v1/traces vào base endpoint dùng chung nếu exporter đã tự thêm path.

OTLP pass-through giữ mô hình dữ liệu OpenTelemetry xuyên suốt, giảm nguy cơ mất thuộc tính khi chuyển đổi. Tuy nhiên, vẫn cần kiểm tra backend có hỗ trợ đúng loại metric, log record, resource attribute và semantic convention mà ứng dụng phát ra.

## Khi nào cần exporter chuyên biệt?

Exporter chuyên biệt phù hợp khi backend không nhận OTLP trực tiếp hoặc cần một giao thức/API riêng. Ví dụ, backend metrics có thể nhận Prometheus Remote Write; một nền tảng quan sát có thể cung cấp exporter để thêm tenant header, ánh xạ resource hoặc gửi dữ liệu vào data stream cụ thể.

Trước khi chọn, xác minh:

1. Component có trong Collector distribution đang chạy không?
2. Component hỗ trợ signal cần gửi không?
3. Component đang được duy trì và tương thích với Collector version nào?
4. Nó giữ lại hay chuyển đổi attributes, timestamps, exemplars và metric temporality ra sao?
5. Có giới hạn hoặc thay đổi schema nào so với OTLP không?
6. Backend yêu cầu API key, region, tenant hoặc endpoint nào?

Không thêm exporter chỉ vì tên component có vẻ đúng. Cần kiểm tra tài liệu component và backend. Một exporter traces-only không thể được gắn vào metrics pipeline; Collector sẽ từ chối cấu hình hoặc dữ liệu không đi đến nơi mong muốn.

## Chọn Prometheus Remote Write cho metrics

Prometheus Remote Write phù hợp khi backend metrics nhận dữ liệu theo giao thức Remote Write. Đây là đường xuất metrics, không phải exporter thay thế cho traces hoặc logs.

Ví dụ cấu hình:

~~~yaml
exporters:
  prometheusremotewrite/metrics:
    endpoint: https://metrics.example.net/api/v1/write
    headers:
      X-Scope-OrgID: team-orders

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheusremotewrite/metrics]
~~~

Ví dụ giả định backend cung cấp Remote Write endpoint và chấp nhận header tenant. Tên header, authentication, TLS và path phải lấy từ tài liệu backend. Component prometheusremotewrite không nhận traces hoặc logs.

Khi chuyển metrics từ OTLP sang Prometheus Remote Write, kiểm tra:

- Tên metric có được chuẩn hóa hoặc đổi suffix không.
- Resource attributes được chuyển thành labels như thế nào.
- Attributes nào bị loại hoặc không phù hợp với label model.
- Histogram được biểu diễn dưới dạng classic histogram hay dạng backend hỗ trợ khác.
- Delta/cumulative temporality được xử lý thế nào.
- Exemplars và trace ID có được giữ không.
- Cardinality và số time series có vượt giới hạn backend không.

Không giả định phép chuyển đổi là hoàn toàn không mất dữ liệu. Metric model của OpenTelemetry và Prometheus có điểm tương đồng nhưng không đồng nhất. Hãy so sánh số liệu và dimensions trước/sau khi chuyển.

## Chọn Prometheus scrape thay cho Remote Write

Một lựa chọn khác là expose metrics endpoint để Prometheus chủ động scrape. Mô hình này phù hợp khi tổ chức đã vận hành Prometheus pull-based và muốn Prometheus quản lý scrape interval, service discovery và relabeling.

Phân biệt:

| Mô hình | Ai chủ động kết nối? | Trường hợp sử dụng |
|---|---|---|
| Prometheus scrape | Prometheus gọi endpoint metrics | Service hoặc Collector expose metrics |
| Remote Write | Collector đẩy metrics đến backend | Backend nhận dữ liệu push qua Remote Write |
| OTLP metrics | SDK/Collector gửi OTLP | Backend hoặc gateway hỗ trợ OpenTelemetry Metrics |

Không cấu hình đồng thời scrape và Remote Write cho cùng một tập metrics đến cùng backend nếu không có mục đích rõ ràng. Điều đó có thể khiến cùng một measurement xuất hiện dưới nhiều đường ingestion hoặc với labels khác nhau.

## Chọn exporter riêng cho từng signal

Không bắt buộc cả ba signal phải dùng cùng một exporter. Collector cho phép mỗi pipeline dùng exporter phù hợp:

~~~yaml
exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true

  prometheusremotewrite/metrics:
    endpoint: https://metrics-backend.example.net/api/v1/write

  otlphttp/logs:
    endpoint: https://logs-backend.example.net

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheusremotewrite/metrics]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/logs]
~~~

Đây là ví dụ kiến trúc minh họa. Mỗi exporter cần component tương ứng có trong Collector distribution; backend cần nhận đúng giao thức, signal và headers. Cấu hình TLS và authentication đã được rút gọn để tập trung vào lựa chọn exporter.

Việc tách pipeline theo signal cho phép:

- Gửi traces đến trace backend.
- Gửi metrics đến hệ thống metrics.
- Gửi logs đến log backend.
- Áp dụng processor và chính sách retention riêng cho từng signal.
- Thay đổi backend của một signal mà không cần thay đổi hai signal còn lại.

Khi tách đích, cần kiểm tra khả năng liên kết chéo. Ví dụ logs và traces ở hai backend khác nhau vẫn cần cùng Trace ID/Span ID và Resource attributes để người vận hành có thể chuyển từ log sang trace.

## Chọn Collector distribution có component cần dùng

OpenTelemetry Collector có nhiều bản phân phối. Bản core, contrib, Kubernetes distribution hoặc bản do nhà cung cấp đóng gói có tập component khác nhau. Một component exporter có thể:

- Có sẵn trong distribution hiện tại.
- Chỉ có trong Collector Contrib.
- Chỉ có trong distribution riêng của vendor.
- Không có trong image đang dùng và cần build custom Collector.
- Bị đổi cấu hình hoặc loại bỏ ở một phiên bản mới.

Trước khi cấu hình exporter, xác minh binary đang chạy:

1. Xác định image name, tag và Collector version.
2. Kiểm tra danh sách component được build vào binary.
3. Đối chiếu exporter cần dùng với tài liệu component tương ứng.
4. Kiểm tra cấu hình exporter theo version đó.
5. Chạy validation cấu hình bằng chính binary/image dự kiến triển khai.
6. Kiểm tra image production và image staging có cùng tập component hay không.

Nếu exporter không có trong binary, cấu hình YAML không thể tự tải component về. Cần chọn exporter có sẵn, dùng distribution phù hợp hoặc build Collector tùy chỉnh bằng OpenTelemetry Collector Builder. Việc build custom làm tăng trách nhiệm cập nhật, vá bảo mật và kiểm thử component.

Không chọn một bản Collector chỉ vì có exporter cần dùng mà bỏ qua chính sách hỗ trợ, lịch cập nhật và độ tin cậy của distribution. Với component quan trọng, xác định ai duy trì nó và cách nâng cấp an toàn.

## Fan-out đến nhiều backend

Collector có thể gửi cùng một signal đến nhiều exporter trong cùng pipeline. Ví dụ vừa gửi traces đến backend chính vừa gửi đến một hệ thống lưu trữ phụ:

~~~yaml
exporters:
  otlp/primary:
    endpoint: primary-traces:4317
    tls:
      insecure: true
  otlp/secondary:
    endpoint: secondary-traces:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/secondary]
~~~

Fan-out hữu ích cho migration, backup hoặc nhiều nhóm sử dụng chung telemetry. Tuy nhiên, nó nhân đôi lưu lượng, chi phí lưu trữ và số request export. Nếu backend phụ chậm hoặc lỗi, cần đánh giá tác động lên pipeline chung và cấu hình queue/retry phù hợp.

Không nhầm fan-out có chủ đích với duplicate ngoài ý muốn. Trong fan-out, mỗi backend nhận một bản theo thiết kế; duplicate xảy ra khi cùng backend nhận nhiều bản từ các đường khác nhau mà không có chủ đích.

Nếu một backend không được phép nhận toàn bộ attributes hoặc dữ liệu nhạy cảm, dùng pipeline riêng với processor lọc/redact trước khi export. Không gửi cùng một payload đến mọi đích rồi trông chờ backend tự loại bỏ dữ liệu không được phép.

## Đánh giá khả năng tương thích của dữ liệu

Exporter kết nối được về mặt mạng chưa đủ để bảo đảm backend diễn giải đúng telemetry. Cần kiểm tra khả năng tương thích ở cấp dữ liệu:

| Dữ liệu | Câu hỏi tương thích |
|---|---|
| Resource attributes | Backend có giữ service.name, service.version, environment và instance identity không? |
| Span attributes | Có giới hạn số lượng, kích thước hoặc kiểu value không? |
| Span events/links | Có được giữ nguyên không? |
| Metrics | Backend nhận Sum, Gauge, Histogram và ExponentialHistogram nào? |
| Temporality | Delta/cumulative có được hỗ trợ hoặc chuyển đổi đúng không? |
| Exemplars | Có giữ trace ID để liên kết metrics với traces không? |
| Logs | Severity, body, attributes và trace context có được giữ không? |
| Timestamps | Độ chính xác và đơn vị thời gian có được giữ không? |
| Semantic conventions | Tên attribute/metric có được giữ hoặc ánh xạ đúng không? |

Một số exporter chuyển dữ liệu sang mô hình đích có ít khả năng biểu diễn hơn OTLP. Ví dụ, khi đưa metric attributes thành Prometheus labels, cần giới hạn cardinality; khi chuyển log sang hệ thống chỉ có message string, cấu trúc body và attributes có thể cần mapping.

Hãy dùng dữ liệu kiểm thử có đủ trường đại diện: Resource, attributes, exception, span links, histogram, exemplars và trace correlation. Kiểm tra dữ liệu sau khi backend ingest, không chỉ kiểm tra exporter báo không có lỗi.

## Bảo mật và xác thực theo backend

Exporter phải đáp ứng cơ chế bảo mật của đích:

- TLS xác thực server và bảo vệ dữ liệu trên đường truyền.
- mTLS xác thực cả client và server.
- API key hoặc bearer token xác thực workload/tenant.
- Header định tuyến chọn project, region hoặc tenant.
- Secret manager cung cấp credentials ở runtime.

Mỗi exporter có thể có cách cấu hình authentication khác nhau. Collector có thể dùng authentication extension hoặc headers riêng theo component. Không giả định cấu hình headers của OTLP exporter sẽ dùng nguyên trạng cho exporter vendor-specific.

Không lưu token, API key hoặc private key trong repository, image hoặc log. Hạn chế quyền đọc secret và thiết kế rotation không làm mất telemetry trong lúc triển khai. Nếu nhiều backend dùng credentials khác nhau, quản lý riêng từng exporter và tránh chia sẻ một token có quyền quá rộng.

## Độ tin cậy, queue và backpressure

Mỗi exporter có thể có timeout, retry, sending queue và cơ chế xử lý lỗi riêng. Khi backend chậm, queue có thể đầy; khi retry kéo dài, bộ nhớ và độ trễ export có thể tăng. Cần đánh giá tổng thể:

- Export timeout và retry backoff.
- Sending queue size và số consumer.
- Batch processor trước exporter.
- Memory limiter và giới hạn payload.
- Thời gian backend ngừng hoạt động mà hệ thống cần chịu được.
- Hành vi khi Collector restart hoặc pod bị terminate.
- Khả năng mất dữ liệu khi queue đầy hoặc shutdown không flush.

Không tăng queue vô hạn để che backend chậm. Queue lớn làm tăng bộ nhớ và có thể khiến Collector bị OOM. Hãy xác định mục tiêu mất dữ liệu cho phép, thời gian gián đoạn cần chịu và năng lực xử lý sau khi backend hồi phục.

Nếu một pipeline gửi đến nhiều exporter, một đích chậm có thể ảnh hưởng đến việc xử lý chung tùy cấu hình và implementation. Với yêu cầu cách ly lỗi cao, cân nhắc tách pipeline hoặc Collector tier riêng để backend phụ không ảnh hưởng backend chính.

## Chi phí và giới hạn ingest

Exporter phù hợp về kỹ thuật vẫn có thể không phù hợp về chi phí. Backend có thể tính phí theo số span, metric series, log bytes, ingest volume hoặc retention. Mỗi exporter bổ sung cũng tiêu thụ network, CPU và bộ nhớ.

Trước khi chọn, ước lượng:

- Số request/giây và số span trung bình mỗi trace.
- Số metric series và tần suất collection.
- Log records/giây và kích thước trung bình.
- Số attributes và cardinality.
- Tỷ lệ sampling và retention.
- Số backend nhận fan-out.
- Phí ingest, lưu trữ, query và egress.

Nếu cần giảm chi phí, áp dụng sampling hoặc filtering ở vị trí phù hợp. Với traces, head sampling có thể giảm dữ liệu ngay tại SDK; tail sampling ở Collector cần nhận đủ span cần xét. Với metrics, giảm cardinality và chọn instrument/dimensions có ích. Với logs, điều chỉnh level và lọc dữ liệu nhạy cảm hoặc ít giá trị.

Không dùng exporter như một biện pháp thay thế cho chính sách dữ liệu. Exporter gửi dữ liệu đến đích; quyết định dữ liệu nào được thu thập và giữ lại cần được thiết kế riêng.

## Ví dụ lựa chọn theo tình huống

| Tình huống | Lựa chọn khởi đầu | Lý do và điều kiện |
|---|---|---|
| Backend nhận OTLP cho cả ba signal | OTLP exporter từ Collector | Giữ nguyên mô hình OpenTelemetry, cấu hình đơn giản |
| Backend chỉ nhận traces qua OTLP | OTLP cho traces; chọn đích riêng cho metrics/logs | Không gửi signal mà endpoint không hỗ trợ |
| Metrics backend chỉ nhận Prometheus Remote Write | prometheusremotewrite cho metrics | Kiểm tra label mapping, temporality và histogram |
| Hệ thống dùng Prometheus scrape | Expose endpoint metrics và cấu hình scrape | Phù hợp pull-based service discovery |
| Backend cần vendor API hoặc tenant routing riêng | Exporter chuyên biệt hoặc OTLP gateway của vendor | Xác minh component, signal và authentication |
| Cần gửi traces đến hai nơi trong giai đoạn migration | Fan-out OTLP từ Collector | Theo dõi chi phí và lỗi của từng đích |
| Backend không có component exporter trong Collector image | Chọn distribution có component hoặc custom build | Kiểm tra hỗ trợ và vòng đời bảo trì |
| Ứng dụng có nhiều service và có thể đổi backend | OTLP từ SDK đến Collector | Giữ cấu hình backend tập trung, giảm phụ thuộc ứng dụng |

Đây là điểm bắt đầu để đánh giá, không phải cấu hình áp dụng tự động cho mọi backend. Luôn xác minh khả năng nhận dữ liệu của phiên bản backend và component Collector đang triển khai.

## Kiểm chứng exporter trước khi production

Quy trình kiểm chứng nên đi từ cấu hình đến dữ liệu thực tế:

1. Ghi lại Collector distribution, version và component exporter dự kiến.
2. Xác nhận backend nhận đúng transport và signal.
3. Dùng cấu hình tối thiểu với một pipeline và một exporter.
4. Validate cấu hình bằng binary/image Collector sẽ triển khai.
5. Gửi một trace, metric và log có marker thử nghiệm riêng.
6. Kiểm tra Resource, scope, attributes, timestamps, histogram và trace correlation ở backend.
7. Thử credential sai, endpoint sai và backend tạm ngừng để xác nhận cảnh báo/retry.
8. Đo queue, memory, export latency và dropped data dưới tải gần production.
9. Nếu dùng fan-out hoặc conversion, so sánh số lượng và nội dung trước/sau từng nhánh.
10. Triển khai canary, theo dõi rồi mới mở rộng.

Một cấu hình được Collector chấp nhận chỉ chứng minh YAML và component hợp lệ ở mức cấu hình. Nó không chứng minh backend nhận đủ signal hoặc giữ nguyên semantics. Kiểm tra ingest thực tế là bước bắt buộc.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Collector báo exporter không tồn tại | Component không có trong distribution hiện tại | Xác minh binary/image và chọn distribution hoặc custom build |
| Pipeline không khởi động | Exporter không hỗ trợ signal hoặc cấu hình sai schema | Đối chiếu component docs và signal pipeline |
| Export thành công nhưng backend không có traces | Sai project/tenant, endpoint hoặc backend chưa bật traces ingest | Kiểm tra endpoint, headers, auth và backend signal |
| Metrics bị thiếu dimensions | Exporter/backend mapping loại Resource attributes hoặc labels | Kiểm tra mapping và allowlist attributes |
| Histogram/percentile sai | Backend không hỗ trợ aggregation/temporality như nguồn phát | Kiểm tra conversion, temporality và bucket mapping |
| Logs mất trace context | Exporter hoặc backend không giữ Trace ID/Span ID | Kiểm tra LogRecord trước và sau pipeline |
| HTTP 401/403 | Token hoặc quyền backend sai | Kiểm tra secret, scope và headers |
| Queue tăng liên tục | Backend chậm, retry hoặc ingest limit | Kiểm tra capacity, timeout, batch và queue |
| Một backend lỗi làm pipeline bị ảnh hưởng | Nhiều exporter dùng chung pipeline hoặc tài nguyên | Cân nhắc tách pipeline/Collector và đặt giới hạn |
| Dữ liệu xuất hiện hai lần | Fan-out hoặc nhiều pipeline gửi đến cùng backend | Theo dõi từng exporter và đường ingest |

## Checklist chọn exporter

- Xác định backend nhận OTLP/gRPC, OTLP/HTTP hay giao thức riêng.
- Xác minh backend hỗ trợ traces, metrics, logs độc lập.
- Chọn exporter của ứng dụng chủ yếu theo điểm nhận gần nhất; trong kiến trúc nhiều service thường là OTLP đến Collector.
- Kiểm tra Collector distribution, version và component exporter có sẵn.
- Chọn exporter chuyên biệt chỉ khi có yêu cầu giao thức, mapping hoặc tính năng cụ thể.
- Với Prometheus Remote Write, chỉ dùng cho metrics và kiểm tra label/cardinality mapping.
- Với Prometheus scrape, xác định endpoint expose và service discovery.
- Có thể dùng exporter khác nhau theo signal khi backend khác nhau.
- Kiểm tra Resource, scope, semantic conventions, histogram, temporality và exemplars sau ingest.
- Cấu hình TLS, authentication, tenant và secret rotation riêng theo đích.
- Đánh giá queue, retry, timeout, backpressure và dropped data.
- Tính chi phí ingest, retention, egress và fan-out.
- Validate bằng đúng Collector image trước rollout.
- Gửi dữ liệu thử nghiệm và kiểm tra tại backend, sau đó canary.

Chọn exporter là quyết định về khả năng tương thích giữa nguồn telemetry, Collector và backend. Khi backend nhận OTLP đầy đủ, OTLP exporter thường giữ dữ liệu OpenTelemetry nhất quán và giảm phụ thuộc ứng dụng. Khi backend yêu cầu giao thức khác, exporter chuyên biệt hoặc Prometheus Remote Write có thể phù hợp, nhưng cần kiểm tra mapping, signal support và component có trong Collector distribution. Đánh giá cả dữ liệu, bảo mật, độ tin cậy và chi phí trước khi triển khai giúp pipeline Java/Spring Boot vận hành ổn định khi backend hoặc nhu cầu quan sát thay đổi.
