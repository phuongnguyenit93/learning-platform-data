# Tiếp nhận OTLP qua Datadog Agent

Ứng dụng đã dùng OpenTelemetry SDK có thể gửi telemetry tới OTLP endpoint của Datadog Agent, rồi để Agent chuyển dữ liệu tới Datadog. Đường này không yêu cầu chạy một OpenTelemetry Collector riêng chỉ để tiếp nhận OTLP, nhưng vẫn cần cấu hình đúng cả phía receiver lẫn exporter.

Bài học dùng một lab Java/Spring Boot gửi traces bằng OTLP HTTP/protobuf trên cùng host với Agent, sau đó mở rộng sang metrics, logs và topology container/Kubernetes. Các đường dẫn, tên service và version trong ví dụ cần được điều chỉnh theo môi trường thực tế.

## 1. Xác định đúng đường dữ liệu

```text
Ứng dụng có OTel instrumentation + SDK
    ↓ OTLP/gRPC hoặc OTLP/HTTP
OTLP receiver bên trong Datadog Agent
    ↓ xử lý và chuyển tiếp theo cấu hình Agent
Datadog
    ├─ Trace Explorer
    ├─ Metrics Explorer
    └─ Log Explorer khi logs được bật và giữ phù hợp
```

OTLP endpoint là một khả năng của core Datadog Agent; không phải Collector process độc lập. Tài liệu Datadog yêu cầu triển khai Agent nhận OTLP theo host tạo dữ liệu, thay vì dùng Agent trên một host khác làm gateway tập trung tùy ý. [Tài liệu Datadog Agent OTLP Endpoint](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/).

Hai vế phải cùng đúng:

| Phía | Điều kiện |
| --- | --- |
| Agent | Có receiver hỗ trợ, đang lắng nghe đúng protocol/endpoint |
| Ứng dụng | Có SDK/instrumentation hoạt động, exporter gửi tới đúng receiver |

Bật receiver không tự làm ứng dụng phát telemetry. Đặt exporter trong ứng dụng không tự mở cổng ở Agent.

## 2. Chọn một signal và protocol để kiểm chứng đầu tiên

Bắt đầu bằng một luồng nhỏ có thể giải thích. Ví dụ chỉ gửi traces qua HTTP/protobuf, xác nhận end to end, rồi mới bật các signal còn lại.

| Protocol | Cổng thường dùng | Điểm cần khớp |
| --- | --- | --- |
| OTLP/gRPC | 4317/TCP | gRPC exporter tới gRPC receiver |
| OTLP/HTTP | 4318/TCP | HTTP exporter, encoding và URL theo signal |

Không mặc định 8126 của trace receiver Datadog truyền thống nhận được mọi OTLP payload. Cũng không dùng phép thử TCP mở cổng để kết luận receiver đã giải mã và chuyển tiếp dữ liệu thành công.

Mỗi signal có pipeline export và điều kiện riêng. Traces về được không chứng minh metrics và logs đã được bật. Logs còn cần cấu hình tiếp nhận riêng ở Agent cùng nguồn log instrumentation ở ứng dụng.

OTLP/HTTP JSON cũng không được giả định tương đương HTTP/protobuf ở mọi phiên bản SDK/receiver. Chọn protocol được cả hai bên xác nhận hỗ trợ.

## 3. Chuẩn bị Agent và ứng dụng

Trước khi thay cấu hình, ghi:

```text
Datadog Agent version và cách triển khai
Application runtime/SDK/instrumentation version
Signal cần gửi
Protocol và endpoint
Service/env/version
Host hoặc node của ứng dụng và Agent
Nguồn credentials/site của Agent
Các đường telemetry đang chạy song song
```

Agent phải có khả năng OTLP ingest của signal đang dùng và được cấu hình gửi tới đúng Datadog site. Phiên bản hỗ trợ traces/metrics và logs không nhất thiết giống nhau; kiểm tra yêu cầu hiện hành theo signal.

Ứng dụng phải có implementation SDK và exporter phù hợp. Chỉ phụ thuộc OTel API không đủ để phát dữ liệu; chỉ có application logs ra stdout cũng không có nghĩa SDK đã tạo OTLP log records.

Với Java lab của bài, dùng upstream `opentelemetry-javaagent.jar` đã chọn và kiểm tra compatibility. Không nạp thêm `dd-java-agent.jar` vào cùng JVM trong ví dụ chỉ để gửi tới Datadog Agent. Hai Java agents/instrumentation pipelines chồng nhau có thể tạo dữ liệu trùng hoặc context khác ý định. [Tài liệu OpenTelemetry Java Agent](https://opentelemetry.io/docs/zero-code/java/agent/).

## 4. Bật OTLP HTTP receiver trên host Agent

Phần cấu hình minh họa trong `datadog.yaml` của Agent:

```yaml
otlp_config:
  receiver:
    protocols:
      http:
        endpoint: 127.0.0.1:4318
  logs:
    enabled: false
```

Đây là phần cần hợp nhất vào cấu hình Agent hiện có, không phải thay toàn bộ file đang chứa site, credentials và các integration khác. Tránh tạo hai key `otlp_config` cạnh nhau trong YAML rồi kỳ vọng chúng tự được gộp đúng.

Ví dụ bind loopback chỉ phù hợp khi ứng dụng truy cập cùng network namespace/đường local tương ứng. Nếu ứng dụng nằm trong container riêng, xem phần topology trước khi dùng địa chỉ này.

Sau khi thay, áp dụng restart/rollout Agent theo cách triển khai đang quản lý. Kiểm tra cấu hình hiệu lực và log/status của các process Agent liên quan. Ở deployment tách core Agent và trace Agent thành các container/process nhận env riêng, bảo đảm phần cấu hình OTLP được cấp tới các thành phần theo hướng dẫn deployment.

Không suy receiver đã hoạt động chỉ vì file YAML tồn tại. Cần bằng chứng listener/config được nạp và không có lỗi bind hoặc parse.

## 5. Cấu hình ứng dụng Java gửi một trace stream

Ví dụ Bash cho lab cùng host, chỉ bật traces để cô lập bước đầu:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=dev,service.version=2.7.1 \
OTEL_TRACES_EXPORTER=otlp \
OTEL_METRICS_EXPORTER=none \
OTEL_LOGS_EXPORTER=none \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 \
java -javaagent:/opt/opentelemetry/opentelemetry-javaagent.jar \
  -jar /opt/orders/orders-api.jar
```

Ví dụ giả định Java agent đã chuẩn bị và autoconfiguration của phiên bản đang dùng hỗ trợ các biến này. Một SDK tự khởi tạo bằng code có thể cần cấu hình exporter/provider bằng cơ chế của chính nó.

`none` được chọn có chủ đích cho metrics/logs trong bước thử này; khi mở signal khác phải cấu hình lại. Nó không phải yêu cầu chung rằng Agent chỉ được nhận traces.

Tách được nguồn cấu hình giúp chẩn đoán:

| Giá trị | Nằm ở đâu trong ví dụ? |
| --- | --- |
| Service và resource attributes | Môi trường ứng dụng |
| Exporter/protocol/đích OTLP | Môi trường hoặc cấu hình SDK ứng dụng |
| Listener endpoint | Cấu hình Datadog Agent |
| API key/site gửi backend | Cấu hình/secret của Datadog Agent |

Không cần đưa API key Datadog vào biến exporter của ứng dụng chỉ để gửi tới local Agent theo mô hình này.

## 6. Hiểu base endpoint và endpoint theo signal

Với exporter tuân thủ OTLP/HTTP configuration, hai kiểu sau có cách xử lý URL khác nhau:

```text
Base endpoint:
  OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318

Trace endpoint cụ thể:
  OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces
```

Base endpoint được dùng để xây đường theo signal, chẳng hạn `/v1/traces`, `/v1/metrics`, `/v1/logs`. Endpoint theo signal được dùng trực tiếp theo đặc tả; không mặc định SDK luôn tự thêm suffix cho nó. [Tài liệu OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

Các lỗi thường gặp:

| Cấu hình | Vấn đề có thể có |
| --- | --- |
| Base endpoint đã thêm `/v1/traces` rồi SDK thêm tiếp đường signal | URL khác receiver mong đợi |
| Trace-specific endpoint chỉ để root khi exporter dùng nguyên URL | Gửi vào `/` thay vì trace path cần dùng |
| `grpc` trỏ HTTP receiver | Sai protocol dù host/port có thể kết nối |
| gRPC endpoint thêm HTTP signal path | Không đúng cách gRPC exporter chọn service method |
| Signal-specific endpoint cũ còn tồn tại | Ghi đè ý định thay base endpoint |

Khi có 404, 415, lỗi gRPC hoặc timeout, đọc cả protocol, URL hiệu lực và lỗi exporter. Đừng chỉ đổi từ 4317 sang 4318 mà giữ nguyên mọi giả định khác.

## 7. Phương án gRPC khi hai bên hỗ trợ

Nếu chọn gRPC, receiver Agent có thể dùng phần tương ứng:

```yaml
otlp_config:
  receiver:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
```

Phía ứng dụng chọn đồng bộ:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4317
```

Chỉ chọn một phương án cho lần kiểm chứng đầu, trừ khi có nhu cầu thực sự bật cả hai. Nếu bật đồng thời, hợp nhất `http` và `grpc` dưới cùng cây `protocols`, bảo đảm không trùng listener và từng client dùng đúng đích.

TLS/proxy cần được cấu hình theo đường thực tế và khả năng SDK/receiver. Dùng `https` hay một biến insecure không phải cách chữa chung cho lỗi mạng; chúng thay cách kết nối và kiểm chứng chứng chỉ.

Với lab local của bài, HTTP không mã hóa chỉ chạy trên đường local đã chọn. Với giao tiếp giữa các workload, thiết kế mạng và bảo vệ endpoint theo phạm vi triển khai; không cần publish OTLP receiver ra Internet để chứng minh ingest hoạt động.

## 8. Kiểm chứng traces qua bốn lớp

### Lớp ứng dụng

Chạy một endpoint nghiệp vụ thử đã có và ghi thời điểm. Ví dụ route đọc dữ liệu demo:

```bash
curl --fail http://127.0.0.1:8080/api/catalog/demo
```

Thay bằng route thật; URL không tồn tại chỉ tạo 404 không chứng minh luồng nghiệp vụ cần quan sát đã chạy. Xác nhận SDK đang instrument framework/client được sử dụng.

### Lớp export

Đọc thông tin runtime/exporter và lỗi gửi. Process chạy rất ngắn cần lifecycle flush/shutdown phù hợp; một request vừa hoàn tất không có nghĩa batch đã xuất ngay lập tức.

### Lớp Agent

Xác nhận Agent đã nhận loại dữ liệu và không có lỗi decode, bind, queue hoặc forwarding liên quan. Nếu status/log có counter phù hợp, quan sát sự thay đổi trong cửa sổ thử thay vì chỉ nhìn một trạng thái “running”.

### Lớp Datadog

Tìm theo service/environment/thời gian; kiểm tra version và mở trace. Xem resource/route, parent-child cùng dependency. Một service card xuất hiện không chứng minh đúng request thử đã tới hoặc context đã liên tục.

Một ca đạt cần có chuỗi bằng chứng từ request mới tới trace đúng metadata, không chỉ một kết nối TCP thành công.

## 9. Bật metrics sau khi trace path đã rõ

Để thử metrics, bật exporter trong SDK theo cơ chế được hỗ trợ, chẳng hạn đổi:

```text
OTEL_METRICS_EXPORTER=otlp
```

Sau đó chọn một measurement có giá trị và thời điểm kiểm chứng được. SDK/instrumentation phải thực sự tạo metric; không kỳ vọng đổi exporter sẽ tự sinh mọi counter nghiệp vụ.

Kiểm tra:

| Điều | Câu hỏi |
| --- | --- |
| Tên metric | Có bị đổi/mapping theo đường ingest không? |
| Kiểu | Sum/counter, gauge hoặc histogram có đúng ý nghĩa? |
| Temporality | Delta/cumulative và reset khi process restart được xử lý thế nào? |
| Đơn vị | Giây, milliseconds, bytes hoặc đơn vị nghiệp vụ? |
| Attributes/resource | Tag cần phân tích có hiện đúng không? |
| Thời gian export | Có chờ đúng khoảng thu/batch của SDK không? |

Đừng cộng các điểm cumulative như những count độc lập, hoặc đạo hàm thêm một rate đã được xử lý. Kiểm tra phép chuyển OTel metric vào Datadog trước khi đưa vào monitor. [Tài liệu OTLP Metric Types](https://docs.datadoghq.com/metrics/open_telemetry/otlp_metric_types/).

Dùng tập tag có số giá trị được kiểm soát. Order ID hoặc URL chứa ID động không nên thành nhãn của mọi metric chỉ để thuận tiện tìm một request.

## 10. Bật logs cần cả receiver và nguồn log

Nếu muốn nhận OTLP logs trên host Agent, phần cấu hình cần bật cả log collection và OTLP logs ingestion. Ví dụ hợp nhất với HTTP receiver:

```yaml
logs_enabled: true

otlp_config:
  receiver:
    protocols:
      http:
        endpoint: 127.0.0.1:4318
  logs:
    enabled: true
```

Phía ứng dụng cần logging instrumentation/bridge hoặc API path tạo OTel log records và exporter tương ứng. Bật:

```text
OTEL_LOGS_EXPORTER=otlp
```

chưa chắc thu mọi câu `println`, file log hoặc logging framework nếu runtime integration không hỗ trợ/cấu hình nguồn đó.

Tạo một log thử có nội dung không nhạy cảm, timestamp rõ và service/env/version. Kiểm tra Log Explorer cùng parsing/index/retention phù hợp. Nếu cần correlation, kiểm tra trace/span context thực sự có trong OTel log records và được xử lý đúng.

Tránh thu cùng log qua hai đường ngoài ý định, chẳng hạn vừa tail stdout/file vừa export chính record đó qua OTLP. Chọn một đường chính hoặc thiết kế phân tách rõ; nếu không, số log và mức sử dụng có thể tăng gấp đôi mà không có thêm bằng chứng.

## 11. Container: nhìn endpoint từ phía ứng dụng

Với app container và Agent container cùng host/mạng riêng phù hợp:

```text
Ứng dụng container
  OTEL_EXPORTER_OTLP_ENDPOINT=http://datadog-agent:4318
  OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

Agent container
  DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT=0.0.0.0:4318
```

`datadog-agent` trong ví dụ phải là tên DNS/service thực sự resolve được trên network đã cấu hình. Receiver bind non-loopback trong container để nhận từ app container khác; không vì thế mà cần mở cổng ra public host interface.

Nếu dùng OTLP logs, Agent container còn cần các cờ tương ứng:

```text
DD_LOGS_ENABLED=true
DD_OTLP_CONFIG_LOGS_ENABLED=true
```

Phạm vi env cần đúng process/container của Agent. Với deployment tách core và trace Agent, làm theo hướng dẫn để các receiver settings tới đúng thành phần, không chỉ đặt trên application container.

Nếu app vẫn trỏ `localhost:4318`, nó đang tìm receiver trong network namespace của chính nó. Trước khi sửa firewall, kiểm tra listener thực tế nằm ở đâu và app dùng tên/IP nào.

## 12. Kubernetes: đưa dữ liệu tới Agent cùng node theo kiến trúc hỗ trợ

Với Node Agent, cần một đường từ application pod tới Agent của node đó, cùng receiver port được cấu hình phù hợp. Không mặc định một Service cân bằng tải tới Agent bất kỳ trên node khác đáp ứng mô hình OTLP endpoint này.

Một ví dụ phần env application dùng node IP:

```yaml
env:
  - name: HOST_IP
    valueFrom:
      fieldRef:
        fieldPath: status.hostIP
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://$(HOST_IP):4318
```

Đây chỉ là phần ứng dụng. Agent chart/operator/DaemonSet còn phải bật receiver và cung cấp đường port/network trên node theo hướng dẫn triển khai. Không chép block này rồi kỳ vọng tự tạo hostPort, receiver hoặc network policy.

Kiểm tra mỗi node có workload thử:

```text
Pod được schedule ở node nào?
HOST_IP hiệu lực là gì?
Agent trên node đó có receiver phù hợp không?
Pod có kết nối tới đúng node port không?
Metadata container/host có được nhận diện đúng không?
```

Khi reschedule pod, đường local-to-node phải tiếp tục đúng. Một phép thử thành công trên một node chưa chứng minh mọi node pool hoặc OS/architecture có cùng cấu hình.

## 13. Kiểm tra service, environment, version và hostname

OTLP resource attributes và cơ chế nhận diện của Agent cùng quyết định cách dữ liệu được gắn với service/host. Việc nhận được payload chưa chứng minh mọi tag đã chính xác.

Đối chiếu:

| Thuộc tính/phạm vi | Điều cần kiểm tra |
| --- | --- |
| Service | Đúng ứng dụng, không rơi vào tên mặc định |
| Environment | Phân biệt dev/staging/prod trong query |
| Version | Khớp artifact đang chạy và rollout |
| Host/node | Không tạo host trùng hoặc gắn nhầm host khác |
| Container/resource identity | Đủ để liên hệ workload và infrastructure khi cần |

Dùng resource detectors/attributes được hỗ trợ cho môi trường; không tự điền hostname theo một tên thuận tiện nếu nó làm đứt liên kết với host của Agent.

Nếu có dashboard cũ dùng metric/tag Datadog SDK, kiểm tra lại trên dữ liệu OTel nhận được. Tên, resource mapping và semantics có thể khác. [Tài liệu Hostname and Tagging](https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/).

Một query rỗng có thể do sai identity hoặc scope, không phải do không có dữ liệu. Tìm rộng có kiểm soát trong cửa sổ thử rồi thu hẹp theo metadata thực tế.

## 14. Hiểu giới hạn APM và tính năng khi ingest OTLP

OTLP ingest giải quyết đường đưa telemetry tới Datadog. Nó không tự bật các khả năng runtime mà upstream SDK không cung cấp hoặc pipeline này không hỗ trợ.

Trước khi thay Datadog SDK bằng upstream OTel SDK, kiểm tra những khả năng nhóm đang dùng: Continuous Profiler, Live Debugger, DBM correlation, remote sampling, runtime metrics hoặc các tính năng bảo vệ ứng dụng. Chúng có thể có yêu cầu/giới hạn khác theo SDK và đường ingest. [Tài liệu Datadog and OpenTelemetry Compatibility](https://docs.datadoghq.com/opentelemetry/compatibility/).

Cũng cần kiểm tra nguồn APM metrics và vị trí sampling. Nếu SDK đã loại một phần traffic trước export, Agent không tự phục hồi spans đã bỏ. Không lấy retained/indexed spans làm mẫu số toàn request mà chưa biết semantics.

“Thấy một trace trong Datadog” là tiêu chí ingest cơ bản. Nghiệm thu migration cần thêm đúng identity, không duplicate, metrics đúng, logs đúng cùng các tính năng vận hành bắt buộc.

## 15. Chẩn đoán theo biểu hiện

| Dấu hiệu | Giả thuyết cần kiểm tra |
| --- | --- |
| Connection refused | Receiver chưa nạp, bind sai địa chỉ, sai port hoặc process chưa chạy |
| Timeout | Sai route/DNS, policy mạng, overload hoặc endpoint không tới được |
| HTTP 404 | Base/signal path, proxy hoặc receiver protocol không khớp |
| HTTP 415/lỗi giải mã | Encoding/content type hoặc phiên bản payload không được hỗ trợ |
| gRPC error trên cổng HTTP | Sai cặp exporter/receiver |
| Traces có, metrics không | Metric exporter/provider, interval và mapping |
| Traces/metrics có, logs không | Log source/exporter, hai lớp bật logs ở Agent và index/search |
| SDK báo export nhưng backend rỗng | Agent forwarding, site/credentials, query time và dữ liệu bị giới hạn |
| Một số node có dữ liệu | Cấu hình Agent hoặc đường app-to-node không đồng nhất |
| Số liệu tăng bất thường | Hai SDK/exporters hoặc hai đường thu cùng signal |
| Tag sai hoặc host bị trùng | Resource detector/hostname mapping và phạm vi Agent |

Đọc lỗi exporter và Agent theo cùng cửa sổ. Một status code từ proxy không chắc là phản hồi của Agent. Một SDK không báo lỗi cũng không chứng minh dữ liệu đã được index searchable tại backend.

Không dùng `curl GET /` tới OTLP HTTP port làm phép thử dữ liệu đầy đủ. OTLP cần request/method/payload theo protocol; health của listener và ingest telemetry là hai bài kiểm tra khác nhau.

## 16. Theo dõi volume và độ tin cậy của đường ingest

Sau khi kiểm chứng từng signal, đo dưới traffic đại diện:

- CPU/memory và restart của Agent.
- Export failures, retry, queue/drop nếu nguồn diagnostics cung cấp.
- Bytes/spans/metric series/log volume theo phạm vi có thể đo.
- Độ trễ dữ liệu xuất hiện và mức thiếu dữ liệu ở các ca kiểm soát.
- Tác động lên ứng dụng cùng startup/flush behavior.

Retry và batch không bảo đảm không mất dữ liệu trong mọi tình huống. Giới hạn queue, process exit, receiver overload hoặc sự cố kéo dài đều cần được xem trong thiết kế vận hành.

Khi thêm OTLP logs hoặc metrics, xác định rõ những đường thu cũ vẫn còn. Đừng cộng hai request counters có semantics khác hoặc xem log duplicate là số request lỗi mới.

Các metric cardinality và lượng span/log tăng nên gắn với câu hỏi vận hành. Giữ bộ tag có ích, hạn chế payload/ID động và chọn sampling/retention có thể giải thích theo từng tầng.

## 17. Bài thực hành

Dùng một ứng dụng thử đã có upstream OpenTelemetry instrumentation cùng Datadog Agent trên topology được hỗ trợ.

Thực hiện:

1. Ghi phiên bản SDK/Agent, topology và signal muốn gửi.
2. Bật một receiver HTTP/protobuf local và xác minh config Agent hiệu lực.
3. Cấu hình ứng dụng chỉ gửi traces, tạo request mới và tìm trace đúng metadata.
4. Thử một lỗi endpoint/path trong môi trường lab, nhận diện bằng exporter/receiver evidence rồi sửa lại.
5. Bật metrics, gửi một measurement có giá trị biết trước và kiểm tra kiểu/đơn vị/tag.
6. Bật logs ở cả Agent lẫn nguồn OTel logging, tạo log giả và kiểm tra không thu trùng.
7. Nếu dùng container/Kubernetes, giải thích đường mạng từ app tới Agent cùng host/node.
8. Kiểm tra service/env/version cùng hostname/container identity.
9. Ghi các feature Datadog đã được chứng minh và các giới hạn còn lại.
10. Theo dõi volume, lỗi export và tác động tài nguyên trong một cửa sổ có tải đại diện.

Bài thực hành đạt mục tiêu khi có thể chứng minh từng signal đi đúng từ SDK tới receiver rồi tới Datadog, phân biệt lỗi export với lỗi receiver/indexing và giải thích được topology cùng giới hạn của đường OTLP qua Agent.