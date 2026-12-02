# Metrics endpoint

Metrics endpoint là điểm truy cập mà ứng dụng, exporter hoặc agent dùng để công bố các chỉ số vận hành cho hệ thống giám sát. Với mô hình pull phổ biến, Prometheus hoặc collector định kỳ gửi HTTP request tới endpoint như `/metrics`, đọc các sample và đưa chúng vào hệ thống lưu trữ. Một số nền tảng còn nhận metrics qua OTLP receiver, remote-write receiver hoặc Pushgateway; các endpoint nhận dữ liệu này có chiều truy cập và rủi ro khác với endpoint được scrape.

Metrics endpoint thường được xem là giao diện chỉ đọc và ít nhạy cảm. Tuy nhiên, dữ liệu metrics có thể tiết lộ tên service, phiên bản, topology, trạng thái dependency, đường dẫn API, tenant, loại lỗi, lưu lượng và thời điểm hệ thống gặp sự cố. Endpoint không được bảo vệ còn có thể bị scrape trái phép, dùng để reconnaissance, gây tải lên ứng dụng hoặc khai thác cardinality để làm tăng mạnh bộ nhớ và chi phí của hệ thống monitoring.

Trong quản lý admin và operations attack surface, cần kiểm kê metrics endpoint như một điểm vào vận hành riêng. Phải xác định endpoint nào xuất dữ liệu, endpoint nào nhận telemetry, ai được scrape hoặc push, mạng nào được phép truy cập, metric và label nào được công bố, credential được quản lý ra sao, và quyền nào có thể thay đổi scrape target hoặc pipeline. Metrics endpoint cần đủ khả năng phục vụ monitoring nhưng không trở thành kênh công khai tiết lộ nội bộ hoặc một đường tiêu thụ tài nguyên không giới hạn.

Bài học này hướng dẫn cách phân loại metrics endpoint, bảo vệ đường scrape và ingestion, thiết kế authentication/authorization, TLS/mTLS và network segmentation, giảm rò rỉ thông tin qua metric/label, kiểm soát cardinality và scrape load, bảo vệ Prometheus/OTel/Kubernetes discovery, giám sát thay đổi và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của metrics endpoint trong observability và admin/operations attack surface.
- Phân biệt scrape endpoint, metrics ingestion endpoint, remote-write receiver và query/admin API.
- Lập inventory target, listener, path, port, caller, protocol và data flow.
- Giới hạn network exposure và chỉ cho phép monitoring identity được scrape.
- Bảo vệ endpoint bằng TLS, mTLS, authentication proxy hoặc workload identity.
- Nhận diện thông tin nhạy cảm trong metric name, label, HELP text và exemplar.
- Giảm cardinality không giới hạn và ngăn metric abuse làm cạn tài nguyên.
- Bảo vệ service discovery, scrape configuration và Kubernetes monitoring resources.
- Kiểm soát remote write, Pushgateway, OTLP receiver và exporter.
- Thiết kế logging, audit, alerting và controlled tests cho metrics pipeline.

## 1. Metrics endpoint trong kiến trúc observability

Metrics endpoint thường cung cấp dữ liệu dạng số theo thời gian, ví dụ request count, error count, latency histogram, queue depth, connection pool usage, CPU, memory và trạng thái dependency. Hệ thống monitoring scrape endpoint theo interval rồi lưu sample để truy vấn, dashboard và alert.

Luồng pull tham chiếu:

~~~mermaid
flowchart LR
    A[Application / Exporter] -->|HTTP /metrics| P[Prometheus scraper]
    P --> TS[(Time-series storage)]
    TS --> Q[Query API / Dashboard]
    TS --> R[Alert rules]
    R --> N[Alert manager]
    D[Service discovery] --> P
    C[Scrape configuration and credentials] --> P
    P --> O[Scrape logs and telemetry]
~~~

Trong mô hình push hoặc OTLP, hướng dữ liệu thay đổi:

~~~mermaid
flowchart LR
    W[Workload / Agent] -->|OTLP metrics or remote write| I[Collector / Receiver]
    I --> V[Validation and processing]
    V --> S[(Metrics backend)]
    G[Identity and network policy] --> I
    A[Audit and monitoring] <-->|Events| I
~~~

Cần xác định chính xác loại endpoint đang được triển khai. Một endpoint xuất metrics thường chỉ cần cho phép scraper đọc. Một receiver nhận metrics cần xác thực producer và giới hạn ingestion. Query API có thể cho phép truy vấn toàn bộ dữ liệu; admin API có thể thay đổi runtime hoặc reload cấu hình. Không gộp các endpoint này vào cùng một trust boundary chỉ vì chúng cùng thuộc hệ thống monitoring.

### 1.1. Các loại endpoint thường gặp

| Loại | Ví dụ | Câu hỏi bảo mật |
|---|---|---|
| Application metrics | `/metrics`, `/actuator/prometheus` | Ai được đọc metrics của ứng dụng? |
| Host/container exporter | Node exporter, cAdvisor, exporter riêng | Endpoint có lộ thông tin host/container không? |
| Database/broker exporter | Database, cache, queue exporter | Credential và dữ liệu metadata được bảo vệ thế nào? |
| OTLP receiver | HTTP/gRPC receiver | Workload nào được phép gửi telemetry? |
| Remote-write receiver | Prometheus-compatible ingestion | Ai được ingest sample vào backend? |
| Pushgateway | Metrics cho batch/short-lived jobs | Ai có thể ghi, đọc hoặc xóa grouping key? |
| Query API/UI | Prometheus-compatible query endpoint | Ai được truy vấn dữ liệu và metadata? |
| Admin/config endpoint | Reload, status, debug, runtime config | Có bị expose cùng metrics listener không? |

### 1.2. Metrics không phải bằng chứng authorization

Metrics mô tả hoạt động đã quan sát, không xác minh danh tính của caller và không thay thế audit log. Không dùng một metric như `auth_success_total` làm bằng chứng duy nhất rằng một thao tác được phép; dữ liệu có thể bị thiếu, trễ, sai hoặc bị giả mạo ở ingestion path. Quyết định bảo mật cần dựa trên authentication, authorization và audit event có nguồn đáng tin cậy.

## 2. Metrics attack surface và dữ liệu có thể lộ

Metrics endpoint có thể tiết lộ nhiều thông tin hơn dự kiến dù response chỉ chứa số liệu.

Thông tin có thể lộ gồm:

- Tên service, component, namespace, pod, node hoặc cloud resource.
- Phiên bản ứng dụng, thư viện, database, runtime và exporter.
- Hostname, private IP, port, cluster name hoặc region.
- Route, method, queue, topic, database/schema hoặc dependency name.
- Số lượng user/tenant, tenant identifier hoặc account reference.
- Tên lỗi, exception category và trạng thái hệ thống.
- Request volume, traffic pattern, thời gian cao điểm và lịch triển khai.
- Feature flag, job name, background task và trạng thái nội bộ.
- Trace ID hoặc dữ liệu liên kết trong exemplar nếu cấu hình không phù hợp.

Một số metrics có thể giúp attacker chọn thời điểm tấn công, xác định công nghệ đang dùng hoặc suy ra hệ thống nào đang gặp sự cố. Vì vậy, cần đánh giá cả metric name, label key/value, HELP text và exemplar, không chỉ giá trị số.

### 2.1. Phân loại dữ liệu

| Dữ liệu | Ví dụ | Hướng xử lý |
|---|---|---|
| Operational aggregate | Request count, latency bucket | Thường phù hợp cho monitoring nội bộ |
| Infrastructure metadata | Pod name, node, region | Giới hạn audience và retention |
| Application internals | Dependency name, feature state | Đánh giá mức độ tiết lộ |
| Identity/tenant data | User ID, email, tenant ID | Không đưa vào label thông thường |
| Secrets | Token, password, API key | Tuyệt đối không export |
| High-cardinality identifiers | Request ID, session ID, raw URL | Loại bỏ hoặc aggregate |
| Exemplars | Trace ID, correlation reference | Áp dụng access control và retention tương ứng |

### 2.2. Không đưa secret vào metric

Không tạo metric hoặc label chứa password, token, connection string, signed URL, private key, cookie hay secret reference có thể dùng để truy cập. Không đưa payload, SQL statement hoặc exception message nguyên văn vào label. Nếu cần debug, dùng log/trace có kiểm soát quyền và masking phù hợp.

## 3. Inventory metrics endpoint

Một inventory cần nối endpoint với workload, scraper, backend và quyền quản trị.

Các trường nên ghi nhận:

| Nhóm | Thông tin |
|---|---|
| Asset | Service, exporter, collector, environment, owner |
| Endpoint | Scheme, hostname, interface, port, path, protocol |
| Direction | Scrape/pull, push, OTLP receive, remote write |
| Caller | Prometheus, agent, collector, monitoring account |
| Identity | Service account, workload identity, client certificate |
| Authentication | mTLS, bearer token, basic auth, auth proxy |
| Network | Namespace, subnet, security group, firewall, NetworkPolicy |
| Data | Metric families, labels, HELP text, exemplars |
| Limits | Scrape interval, timeout, response size, sample/cardinality limit |
| Ingestion | Receiver, tenant mapping, write permission, quota |
| Lifecycle | Config owner, certificate expiry, retention, version |
| Operations | Audit, metrics, alert, change reference, last review |

Không lưu token hoặc private key vào inventory. Dùng secret reference, principal ID, certificate fingerprint hoặc key identifier.

### 3.1. Phát hiện endpoint ngoài inventory

Metrics endpoint có thể được bật bởi framework, exporter, sidecar, Helm chart, operator hoặc annotation của Pod. Một endpoint có thể tồn tại trên port riêng dù không được ghi trong API catalog.

Đối chiếu các nguồn:

- Application configuration và framework management settings.
- Container image, startup arguments và exposed ports.
- Kubernetes Service, Pod, EndpointSlice và monitoring CRD.
- Prometheus scrape config và service discovery.
- OpenTelemetry Collector receiver/exporter config.
- Cloud monitoring agent và exporter registry.
- Firewall, security group, load balancer và DNS.
- Network flow log, access log và audit trail.

Không giả định endpoint không xuất hiện trên dashboard là đã tắt. Kiểm tra listener và workload config trong phạm vi được cấp.

## 4. Network exposure và scrape direction

Trong mô hình pull, Prometheus hoặc collector khởi tạo kết nối tới metrics target. Do đó, cần bảo vệ target khỏi caller ngoài danh sách scraper và giới hạn egress của scraper tới target đã đăng ký.

### 4.1. Giới hạn listener

- Bind metrics listener vào interface private hoặc management network khi ứng dụng hỗ trợ.
- Không expose `/metrics` qua public ingress chỉ để tiện giám sát.
- Tách metrics port khỏi public application listener nếu kiến trúc phù hợp.
- Chỉ mở port từ scraper subnet hoặc workload identity được phép.
- Rà soát NodePort, LoadBalancer, Ingress và Gateway route.
- Không mở management/debug endpoint cùng port nếu không cần.
- Kiểm tra container port và host port mapping.
- Xác minh listener không bind `0.0.0.0` ngoài dự kiến.

Bind vào localhost chỉ phù hợp khi scraper chạy cùng host/pod hoặc có proxy/sidecar được thiết kế. Nếu scraper ở nơi khác, cần private path và access control rõ ràng thay vì mở listener rộng.

### 4.2. Ingress và egress

Với target, ingress chỉ cho phép scraper hợp lệ. Với scraper, egress chỉ nên tới target trong inventory. Điều này giảm nguy cơ Prometheus bị dùng để truy cập địa chỉ nội bộ không liên quan thông qua service discovery hoặc cấu hình scrape sai.

Rà soát:

- Security group/firewall source và destination.
- Kubernetes NetworkPolicy ingress/egress.
- VPC/VNet route, peering và private endpoint.
- DNS resolver và hostname được phép.
- Service mesh authorization và mTLS.
- Proxy và NAT path.
- Network policy cho collector/agent.
- Public IP và external load balancer ngoài dự kiến.

Private network không tự xác thực scraper. Một workload nội bộ bị compromise vẫn có thể đọc endpoint nếu không có identity hoặc network policy phù hợp.

## 5. Authentication và authorization

Nếu metrics endpoint chứa metadata nội bộ hoặc dữ liệu nhạy cảm, cần xác minh caller. Một số exporter không hỗ trợ authentication trực tiếp; có thể đặt reverse proxy hoặc service mesh trước endpoint, nhưng phải đảm bảo đường gọi trực tiếp tới exporter bị chặn.

### 5.1. Các cơ chế có thể dùng

- mTLS giữa scraper và target.
- Workload identity hoặc token ngắn hạn.
- Authentication proxy/reverse proxy.
- Basic authentication qua TLS khi nền tảng yêu cầu và secret được quản lý.
- Cloud IAM hoặc signed request cho managed endpoint.
- Network allowlist kết hợp response tối thiểu trong môi trường có threat model phù hợp.

Không dựa vào User-Agent hoặc source header do client tự gửi để xác thực Prometheus. Không dùng một credential admin dùng chung cho mọi scraper.

### 5.2. Authorization read-only

Metrics target thường chỉ cần cho phép GET/HEAD tới path đã định. Không cho phép caller truy cập endpoint reload, debug, config, profiling hoặc admin chỉ vì chúng nằm cùng server.

Nếu dùng auth proxy:

- Chỉ proxy được quyền kết nối trực tiếp tới backend listener.
- Proxy xác thực caller và áp route/method allowlist.
- Backend không public hoặc không thể bị bypass.
- Header identity do client gửi được xóa trước khi proxy tạo context nội bộ.
- Proxy log principal, path, status và request ID mà không log credential.

### 5.3. Scrape credential

Credential cho scraper cần:

- Riêng theo environment hoặc monitoring domain.
- Chỉ có quyền đọc metrics endpoint.
- Lưu trong secret manager hoặc secret store được kiểm soát.
- Không hardcode trong image, manifest public, URL hoặc log.
- Có rotation và thu hồi.
- Có owner và audit truy cập.
- Không dùng lại cho remote-write hoặc admin API.

## 6. TLS và mTLS

Metrics có thể tiết lộ metadata nội bộ, vì vậy traffic giữa scraper và target cần được bảo vệ theo threat model.

### 6.1. TLS

- Dùng HTTPS cho endpoint có dữ liệu nội bộ hoặc đi qua network boundary.
- Xác minh certificate chain và hostname.
- Dùng CA được quản lý và theo dõi certificate expiry.
- Không tắt certificate verification để xử lý lỗi scrape.
- Cấu hình protocol/cipher theo baseline của nền tảng.
- Xác định TLS termination point và hop có plaintext.
- Kiểm tra proxy có xác minh upstream certificate không.

### 6.2. Mutual TLS

mTLS giúp xác minh scraper hoặc workload identity ở tầng kết nối. Cần quản lý trust store, SAN mapping, issuance, renewal, rotation, revocation và audit. Certificate hợp lệ vẫn cần authorization tới đúng endpoint; không cấp quyền truy cập toàn bộ monitoring network chỉ dựa trên một CA quá rộng.

### 6.3. TLS trong scrape configuration

Một cấu hình Prometheus có thể tham chiếu certificate/key từ file được quản lý và đặt `insecure_skip_verify: false`. Ví dụ dưới đây chỉ minh họa cấu trúc; đường dẫn và secret phải được triển khai theo cơ chế bảo mật của môi trường:

~~~yaml
scrape_configs:
  - job_name: application-metrics
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - app-metrics.internal.example:9443
    tls_config:
      ca_file: /etc/prometheus/mtls/ca.crt
      cert_file: /etc/prometheus/mtls/client.crt
      key_file: /etc/prometheus/mtls/client.key
      insecure_skip_verify: false
~~~

Không commit private key vào repository hoặc bake vào image. Nếu hệ thống dùng service discovery, xác minh target được phát hiện có hostname phù hợp với certificate SAN.

## 7. Metric name, label và exemplar hygiene

Prometheus-style metrics thường gồm metric name, labels và sample value. Label giúp phân nhóm dữ liệu nhưng có thể tạo cardinality rất cao hoặc tiết lộ dữ liệu.

### 7.1. Label an toàn

Nên dùng label có tập giá trị giới hạn và ý nghĩa vận hành, ví dụ:

- `method` với tập HTTP method chuẩn.
- `status_class` như 2xx, 4xx, 5xx.
- `route` dùng route template như `/orders/{id}`.
- `region` hoặc `environment` theo catalog đã duyệt.
- `result` với enum có giới hạn.
- `dependency` theo tên service đã đăng ký.

### 7.2. Label nguy hiểm

Tránh label chứa:

- User ID, email, phone hoặc tenant ID.
- Session ID, request ID hoặc trace ID duy nhất cho từng request.
- Raw URL path có ID động.
- Query string hoặc payload.
- SQL query, exception message hoặc stack trace.
- IP/client identifier không có giới hạn.
- File path hoặc object key do người dùng đặt.
- Token, secret hoặc signed URL.

Label value có nhiều giá trị duy nhất sẽ tạo time series mới. Điều này có thể làm tăng memory, storage, CPU và chi phí backend.

### 7.3. Cardinality control

- Ước lượng số series theo metric và label combination.
- Dùng route template thay raw path.
- Aggregate theo status class hoặc operation type.
- Giới hạn label value length và số label.
- Loại bỏ label không cần qua instrumentation hoặc relabeling.
- Dùng metric cardinality budget theo service.
- Theo dõi series mới, churn và top cardinality contributors.
- Không dùng untrusted input làm label trực tiếp.

Relabeling ở scraper có thể loại bỏ label trước khi lưu, nhưng dữ liệu vẫn được tạo ở target và response vẫn tiêu tốn tài nguyên truyền tải. Ưu tiên sửa instrumentation nguồn để tránh tạo cardinality không cần thiết.

### 7.4. Exemplars

Exemplar có thể liên kết sample với trace ID hoặc correlation reference. Không đưa token, user identifier hoặc thông tin nhạy cảm vào exemplar. Kiểm soát quyền truy cập trace backend và xác minh retention/propagation của exemplar.

## 8. Scrape abuse và resource exhaustion

Metrics endpoint có thể thực hiện công việc đáng kể khi tạo histogram, thu thập runtime stats, query dependency hoặc tổng hợp exporter metrics. Scrape quá thường xuyên hoặc response quá lớn có thể làm tăng CPU, memory và network load.

Kiểm soát:

- Đặt scrape interval phù hợp với nhu cầu và khả năng target.
- Đặt scrape timeout nhỏ hơn interval và phù hợp latency thực tế.
- Giới hạn response size, số sample và label theo khả năng scraper.
- Không chạy truy vấn database nặng trong mỗi scrape.
- Cache hoặc precompute metric khi hợp lý.
- Giới hạn concurrent scrape.
- Giám sát scrape duration, scrape errors và response size.
- Rate limit caller nếu nền tảng hỗ trợ mà không làm hỏng scrape cadence.
- Bảo vệ exporter khỏi request flood.
- Tách metric collection tốn tài nguyên khỏi request path nghiệp vụ.

### 8.1. Scrape timeout và interval

Timeout quá ngắn tạo false failure; timeout quá dài có thể giữ connection và worker lâu. Interval quá dày làm tăng tải target và time-series ingestion. Cần đo p95/p99 scrape duration, số target và sample volume trước khi đặt giá trị.

### 8.2. Sample và label limits

Prometheus và các scraper có thể hỗ trợ giới hạn sample, label count, label name/value length hoặc response size tùy phiên bản. Các giới hạn này cần được cấu hình và kiểm thử; không thay thế việc kiểm soát cardinality tại nguồn. Khi limit bị vượt, scrape có thể bị từ chối hoặc sample bị loại theo semantics của phiên bản, nên cần theo dõi scrape error và dropped sample.

### 8.3. Exporter cost

Exporter database, broker, cloud API hoặc hardware có thể gọi dependency trong mỗi lần scrape. Dùng timeout, cache, concurrency limit và quyền read-only. Không cấp exporter quyền admin chỉ để thu thập metrics. Nếu exporter bị truy cập trái phép, giới hạn network egress và credential để tránh nó trở thành pivot tới hệ thống khác.

## 9. Service discovery và target integrity

Prometheus có thể phát hiện target qua static config, DNS, Kubernetes API, cloud API, file service discovery hoặc service registry. Discovery quyết định nơi scraper gửi request; cấu hình sai có thể biến scraper thành client truy cập các endpoint không dự kiến.

### 9.1. Target allowlist

- Chỉ dùng discovery source được quản lý.
- Giới hạn namespace, account, project, region và resource type.
- Áp target relabeling allowlist theo label/port/path đã duyệt.
- Chặn scheme/path/port không hợp lệ.
- Không cho input người dùng trực tiếp tạo scrape target.
- Giới hạn egress của scraper.
- Audit thay đổi discovery config và target labels.
- Theo dõi target mới hoặc target biến mất bất thường.

### 9.2. SSRF và scrape target injection

Nếu attacker có thể tạo resource hoặc label làm target được scrape, Prometheus/collector có thể gửi request tới địa chỉ không dự kiến. Rủi ro tăng khi scraper có network access rộng tới control plane, metadata service hoặc management interface.

Biện pháp:

- Giới hạn quyền tạo ServiceMonitor/PodMonitor hoặc discovery object.
- Chỉ scrape namespace/label được phép.
- Kiểm tra target address và port.
- Không cho phép relabel config biến label không tin cậy thành arbitrary URL.
- Giới hạn egress tới dải network target đã được phê duyệt.
- Không chạy scraper với quyền mạng rộng hơn nhu cầu.
- Theo dõi target được thêm từ nguồn lạ.

Service discovery là control surface. Quyền thay đổi target cần được bảo vệ tương tự quyền thay đổi firewall rule hoặc proxy route.

## 10. Kubernetes monitoring resources và RBAC

Trong Kubernetes, metrics có thể được expose qua Pod port, Service, annotations hoặc custom resources của monitoring operator. Các resource như ServiceMonitor và PodMonitor có thể điều khiển target mà Prometheus sẽ scrape tùy cấu hình operator.

Cần rà soát:

- Service/Pod labels được dùng để discovery.
- Annotations có thể kích hoạt scrape.
- ServiceMonitor/PodMonitor selector và namespace selector.
- Prometheus resource chọn monitoring CRD nào.
- RBAC của operator và Prometheus service account.
- Quyền tạo/sửa monitoring CRD.
- NetworkPolicy cho scraper và target.
- Secret chứa scrape credential và TLS material.
- Port/path có được phép trong policy.
- Config reload và generated scrape config.

### 10.1. Quyền tạo monitoring resource

Một user có thể không có quyền sửa Prometheus config nhưng vẫn có thể tạo ServiceMonitor để yêu cầu scraper truy cập endpoint mới nếu namespace selector cho phép. Điều này có thể tạo SSRF, scrape endpoint nhạy cảm hoặc làm tăng target/cardinality.

Giới hạn create/update/delete monitoring CRD theo namespace và role. Dùng admission policy để giới hạn namespace, label, port, path, scheme và authentication reference.

### 10.2. Service account của Prometheus

Prometheus service account thường cần quyền list/watch một số resource để service discovery. Không cấp cluster-admin theo thói quen. Chỉ cấp quyền đọc resource và namespace cần thiết. Rà soát cả quyền của operator, config reloader và sidecar.

### 10.3. NetworkPolicy minh họa

Ví dụ policy cho phép chỉ Pod có label `app: prometheus` trong namespace `monitoring` scrape cổng 9443 của metrics target:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-prometheus-scrape
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 9443
~~~

Ví dụ phụ thuộc CNI hỗ trợ NetworkPolicy và label thực tế của namespace/Pod. Nếu Prometheus chạy qua sidecar, node agent hoặc service mesh, source identity có thể khác; cần kiểm thử enforcement thay vì sao chép nguyên mẫu.

## 11. Prometheus endpoint và các interface cần tách

Prometheus server có nhiều interface khác nhau. Metrics target `/metrics`, Prometheus web/query API, lifecycle/admin endpoint, federation endpoint và remote-write receiver có thể có risk profile khác nhau.

### 11.1. Target metrics endpoint

Endpoint trên ứng dụng/exporter thường chỉ nên trả metrics đã được chọn. Không expose profiling, pprof, heap dump, debug config hoặc environment dump trên cùng listener nếu không có lý do và access control riêng.

### 11.2. Prometheus web/query API

Query API có thể cho phép đọc toàn bộ time series, label values, target metadata và thông tin vận hành. Nếu dữ liệu có phân vùng theo tenant hoặc environment, query API cần authorization phù hợp. Dashboard login không tự bảo vệ API endpoint nếu API có thể được gọi trực tiếp.

### 11.3. Admin và lifecycle endpoint

Các endpoint như reload, shutdown hoặc runtime configuration có thể thay đổi hành vi hoặc dừng service. Không expose chúng ra public network. Nếu được bật, giới hạn vào management network và identity quản trị được phê duyệt.

### 11.4. Federation

Federation cho phép Prometheus scrape metrics từ Prometheus khác. Giới hạn metric selector, source identity, endpoint và data scope. Không expose toàn bộ metrics chỉ vì một monitoring tier cần một vài aggregate.

## 12. Remote write, OTLP receiver và ingestion endpoint

Endpoint nhận telemetry có threat model khác với scrape target. Nó nhận dữ liệu từ client và có thể tiêu thụ storage, CPU, network và quota.

### 12.1. Remote-write receiver

- Xác thực writer bằng identity riêng.
- Phân quyền theo tenant/project hoặc destination.
- Dùng TLS và mTLS khi phù hợp.
- Giới hạn ingestion rate, sample rate và request size.
- Kiểm tra tenant mapping và label policy.
- Chặn spoofing tenant qua header không được xác minh.
- Theo dõi rejected sample, rate limit và storage growth.
- Không expose receiver công khai nếu không cần.

### 12.2. OTLP receiver

OTLP có thể nhận metrics qua HTTP hoặc gRPC. Cần giới hạn receiver endpoint, xác thực workload, bảo vệ TLS, giới hạn payload/batch size và kiểm soát processor/exporter pipeline. Không cho receiver chuyển tiếp telemetry tới arbitrary endpoint do caller chỉ định.

### 12.3. Pushgateway

Pushgateway thường được dùng cho batch job hoặc workload ngắn hạn cần push metrics. Nó không thay thế pull monitoring tổng quát và có semantics về grouping key/lifecycle riêng.

Kiểm soát:

- Chỉ job được phép mới được push.
- Giới hạn grouping key và metric name.
- Không cho caller xóa group của workload khác.
- Dùng TLS/auth proxy và private network.
- Có quy trình xóa stale metrics.
- Tránh đưa tenant/user ID không giới hạn vào grouping key.
- Audit PUT/POST/DELETE và quyền quản trị.

Push endpoint có thể bị lạm dụng để ghi đè hoặc xóa metrics nếu quyền không được tách theo job/group.

## 13. Metrics exporter và credential tới dependency

Exporter có thể kết nối database, cache, message broker, cloud API hoặc hệ điều hành để thu thập số liệu. Nó là một workload có credential và network permission.

Nguyên tắc:

- Dùng read-only identity chuyên biệt.
- Chỉ cấp quyền xem system/catalog metrics cần thiết.
- Không dùng admin account của database/broker.
- Lưu credential trong secret manager.
- Giới hạn egress tới dependency được phép.
- Không trả connection string hoặc username nhạy cảm trong metrics.
- Cấu hình timeout và cache để tránh query nặng.
- Pin và cập nhật exporter version.
- Kiểm soát plugin/module được bật.
- Audit thay đổi config và credential.

Nếu exporter có thể gọi cloud API, dùng workload identity và scope IAM tối thiểu. Không gán quyền list/read toàn account nếu chỉ cần một tập resource.

## 14. Query, dashboard và multi-tenant metrics

Metrics backend có thể chứa dữ liệu của nhiều team, project hoặc tenant. Việc chia dashboard không tự tạo isolation nếu query API vẫn cho phép truy vấn mọi series.

Cần:

- Xác thực người dùng và service account ở query layer.
- Phân vùng tenant/project bằng cơ chế backend được hỗ trợ.
- Áp dụng authorization ở query API, không chỉ ở UI.
- Kiểm tra label tenant có thể bị spoof hay không.
- Giới hạn query range, concurrency và result size.
- Kiểm soát federation và remote read.
- Tách dữ liệu nhạy cảm khỏi shared metrics store nếu cần.
- Audit query access và export.
- Áp retention theo data classification.

Không dùng một label `tenant` do producer tự khai báo làm security boundary nếu ingestion layer không xác minh mapping giữa principal và tenant.

## 15. Cardinality, label injection và cost abuse

Attacker có thể tác động cardinality nếu endpoint tạo label từ input không tin cậy hoặc writer được phép gửi label tùy ý. Một lượng lớn series mới có thể làm tăng memory, index size, compaction, query latency và chi phí lưu trữ.

Ví dụ label nguy hiểm:

~~~text
http_requests_total{user_id="u-unique-1",path="/orders/100001"} 1
http_requests_total{user_id="u-unique-2",path="/orders/100002"} 1
~~~

Ví dụ aggregate tốt hơn:

~~~text
http_requests_total{method="GET",route="/orders/{id}",status_class="2xx"} 1
~~~

Kiểm soát bổ sung:

- Cardinality budget theo service và metric family.
- Giới hạn số label và chiều dài label.
- Drop label không cần thiết ở instrumentation.
- Reject hoặc normalize untrusted label value.
- Ingestion quota theo principal/tenant.
- Alert khi series creation rate tăng đột biến.
- Theo dõi top metric/label contributor.
- Kiểm soát exemplars và histogram bucket count.
- Không cho client tự tạo metric name tùy ý nếu không có contract.

Không chỉ theo dõi tổng số series. Theo dõi churn, series mới, active series theo tenant và memory/ingestion cost.

## 16. Cache, content type và response handling

Metrics endpoint thường trả text exposition hoặc OpenMetrics. Parser và scraper dựa vào content type, format và response body để xử lý.

Cần:

- Trả content type đúng theo exposition format.
- Giới hạn response body và thời gian tạo.
- Không để proxy cache response sai giữa nhiều instance.
- Dùng `Cache-Control: no-store` khi response không nên được cache.
- Không redirect tới URL do request cung cấp.
- Từ chối method không cần thiết.
- Không để query parameter thay đổi exporter target tùy ý.
- Xử lý encoding và malformed request nhất quán.
- Giữ endpoint read-only và không tạo side effect.

Nếu có cache nội bộ, xác định TTL và cách gắn sample với instance/target. Không để proxy trả metrics của Pod A khi scraper đang kiểm tra Pod B.

## 17. Scrape configuration và secret management

Scrape config xác định target, path, interval, timeout, labels, auth và TLS. Đây là control surface có thể làm thay đổi network reachability và data collection.

Cần:

- Quản lý cấu hình bằng version control/IaC.
- Review target, scheme, port, path và relabeling.
- Giới hạn ai được thêm scrape job hoặc thay credential.
- Không đưa secret trực tiếp vào repository.
- Dùng secret file/reference và quyền đọc tối thiểu.
- Bảo vệ config reload endpoint.
- Audit deployment và config change.
- Có rollback và drift detection.
- Kiểm tra generated config sau operator reconciliation.

Một thay đổi relabeling có thể làm lộ label hoặc thay target. Một target mới có thể khiến Prometheus gửi request tới địa chỉ ngoài scope. Review scrape config như thay đổi firewall/proxy route.

## 18. Observability pipeline và data retention

Metrics có thể được lưu ở Prometheus, Thanos, Cortex/Mimir, VictoriaMetrics, cloud monitoring hoặc nền tảng tương đương. Dữ liệu có thể được replicate, federate, remote-write hoặc export sang data lake.

Cần kiểm kê:

- Scraper và collector.
- Remote-write endpoint và receiver.
- Long-term storage và object storage.
- Query gateway và federation.
- Dashboard, alerting và notification.
- Backup/snapshot và retention.
- Tenant/project mapping.
- KMS key và encryption policy.
- Access control và audit.
- Cross-region data movement.

Metrics chứa metadata vận hành có thể cần retention dài, nhưng không nên giữ vô hạn. Đặt retention theo mục đích, compliance và khả năng điều tra. Xác định deletion propagation cho replica, backup và export.

## 19. Kubernetes workload và application framework

Framework có thể tự bật management endpoint. Ví dụ Spring Boot Actuator, ASP.NET metrics middleware, Go Prometheus handler hoặc exporter sidecar có thể expose port/path khác nhau.

Rà soát:

- Management endpoint có bật ngoài môi trường dự kiến không.
- Chỉ expose endpoint cần thiết; tắt env/config/heapdump/threaddump nếu không dùng.
- Management port có public ingress hoặc Service riêng không.
- Auth policy có áp dụng cho metrics path không.
- Framework có trả build/version/config metadata không.
- Middleware có áp dụng rate limit hoặc network policy không.
- Health và metrics endpoint có bị gộp sai trust boundary không.
- Exporter sidecar có dùng chung network namespace và port không.

Không giả định framework management port chỉ chứa metrics. Nhiều framework có thể expose health, info, env, loggers, mappings hoặc heap/thread dump qua cùng management server.

## 20. Logging, audit và monitoring của chính metrics endpoint

Cần giám sát cả endpoint lẫn pipeline để phát hiện scrape bất thường và thay đổi exposure.

Nên ghi:

- Scrape request source/principal.
- Target, path, status code và latency.
- Response size và sample count.
- Authentication/authorization failure.
- TLS handshake/certificate failure.
- Scrape interval và concurrency.
- Target discovery/add/remove event.
- Config, relabel, ServiceMonitor/PodMonitor changes.
- Remote-write/OTLP ingestion rate và rejected sample.
- Pushgateway write/delete event.
- Query/API access và export event.
- Admin/reload/role change.

Không log bearer token, basic auth secret, private key hoặc toàn bộ metric response nếu có thể chứa dữ liệu nhạy cảm. Dùng structured logs, masking, retention và access control.

### 20.1. Metrics hữu ích

| Chỉ số | Mục đích |
|---|---|
| Scrape success/failure | Theo dõi target availability |
| Scrape duration | Phát hiện endpoint chậm hoặc quá tải |
| Scrape response size | Phát hiện response tăng bất thường |
| Samples per scrape | Theo dõi sample volume |
| Active time series | Theo dõi cardinality và storage pressure |
| New series/churn rate | Phát hiện label injection hoặc instrumentation change |
| Target count | Phát hiện discovery drift |
| Unauthorized scrape attempts | Phát hiện caller ngoài allowlist |
| TLS/auth failure | Theo dõi lỗi trust và credential |
| Remote-write ingest rate | Phát hiện push abuse hoặc tăng tải |
| Rejected samples | Theo dõi quota/validation issue |
| Queue/backlog in collector | Theo dõi telemetry pipeline |
| Query latency/concurrency | Phát hiện query abuse |
| Config drift | Phát hiện thay đổi scrape/target ngoài baseline |

Đặt baseline theo workload, scrape interval và release cadence. Alert nên phân biệt lỗi target, lỗi auth, lỗi parser, vượt quota và cardinality growth.

## 21. Ví dụ: metrics endpoint cho ứng dụng Kubernetes

Một `orders-api` chạy trong namespace `commerce` cung cấp metrics trên cổng HTTPS riêng. Prometheus trong namespace `monitoring` scrape endpoint theo ServiceMonitor. Chỉ Prometheus service account được truy cập; endpoint không được expose qua public Ingress.

| Thành phần | Cấu hình | Kiểm soát |
|---|---|---|
| Application | `/metrics` trên port 9443 | Metrics tối thiểu, label có giới hạn |
| Service | ClusterIP riêng cho metrics | Không tạo NodePort/LoadBalancer |
| Prometheus | Scrape qua HTTPS | mTLS hoặc identity được phê duyệt |
| ServiceMonitor | Chọn đúng namespace/label | RBAC giới hạn người tạo/sửa |
| NetworkPolicy | Chỉ cho Prometheus Pod tới 9443 | CNI enforcement được kiểm thử |
| Metrics backend | Lưu sample theo retention | Query access theo role |
| Audit | Ghi target/config/access changes | Mask credential và payload |

Service minh họa:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-metrics
  namespace: commerce
  labels:
    app.kubernetes.io/name: orders-api
    monitoring: enabled
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: https-metrics
      port: 9443
      targetPort: metrics
      protocol: TCP
~~~

ServiceMonitor minh họa cho Prometheus Operator; tên namespace selector và TLS configuration cần được điều chỉnh theo operator/version:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: monitoring
spec:
  namespaceSelector:
    matchNames:
      - commerce
  selector:
    matchLabels:
      monitoring: enabled
  endpoints:
    - port: https-metrics
      path: /metrics
      scheme: https
      interval: 30s
      scrapeTimeout: 10s
~~~

ServiceMonitor chỉ chọn Service theo label và mô tả scrape endpoint; nó không tự bảo đảm authentication hoặc mTLS. Cần cấu hình TLS/auth reference theo CRD và operator đang dùng, bảo vệ Secret, đồng thời xác minh Prometheus thực sự scrape đúng target và không có đường truy cập trực tiếp khác.

### 21.1. Metric mẫu

Một metric aggregate có thể trông như sau:

~~~text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders/{id}",status_class="2xx"} 1240
http_requests_total{method="POST",route="/orders",status_class="5xx"} 3
~~~

Ví dụ không chứa user ID, tenant ID, raw URL hoặc request token. Trong hệ thống multi-tenant, cần quyết định liệu label tenant có thật sự cần thiết; nếu có, chỉ dùng identifier đã được phê duyệt và có cardinality budget, không dùng làm cơ chế authorization.

## 22. Mẫu hồ sơ kiểm soát metrics endpoint

YAML sau minh họa inventory cho một metrics endpoint của ứng dụng. Các giá trị cần thay bằng cấu hình đã xác minh.

~~~yaml
metrics_endpoint:
  id: orders-api-metrics
  owner: commerce-platform-team
  environment: production
  target:
    workload: orders-api
    namespace: commerce
    listener: private_https
    port: 9443
    path: /metrics
    protocol: prometheus_exposition
    direction: scrape_pull
  exposure:
    public_ingress: false
    allowed_scrapers:
      - prometheus-production
    network_policy: explicit_allow
    direct_nodeport: forbidden
  identity:
    authentication: workload_identity_or_mtls
    authorization: read_metrics_only
    credential_source: managed_secret
    rotation: required
  transport:
    tls: required
    certificate_validation: required
    mutual_tls: policy_defined
  data:
    classification: internal
    metric_allowlist: application_operational_metrics
    sensitive_labels: forbidden
    user_or_tenant_identifiers: forbidden_by_default
    exemplars: policy_defined
  limits:
    scrape_interval_seconds: 30
    scrape_timeout_seconds: 10
    response_size: policy_defined
    sample_limit: policy_defined
    label_cardinality_budget: policy_defined
  operations:
    service_discovery: approved_monitoring_resources
    config_as_code: required
    audit_target_changes: true
    audit_access: true
    log_credentials_or_full_payload: false
  review:
    last_verified: "2026-11-28"
    test_suite: metrics-endpoint-security
~~~

Các trường như `allowed_scrapers`, `metric_allowlist` và `label_cardinality_budget` là metadata kiểm soát tham chiếu, không phải field chuẩn của Kubernetes Service hoặc Prometheus. Cần ánh xạ sang NetworkPolicy, RBAC, scrape config, admission policy và backend quota tương ứng.

## 23. Kiểm thử metrics endpoint trong phạm vi được duyệt

Kiểm thử dùng workload, scraper identity, target và dữ liệu tổng hợp được cấp. Không scrape endpoint production ngoài scope, không flood metrics target hoặc ingestion receiver và không tạo cardinality lớn trên backend thật.

### 23.1. Inventory và exposure

- Liệt kê metrics endpoint, exporter, receiver, Pushgateway và query/admin interface.
- Xác minh path, port, protocol, interface và listener.
- Kiểm tra public Ingress, NodePort, LoadBalancer và direct Pod/host path.
- Xác minh chỉ scraper được phê duyệt truy cập target.
- Kiểm tra management/debug endpoint không bị expose cùng listener.
- Đối chiếu DNS, firewall, NetworkPolicy và cloud security group.

### 23.2. Authentication và TLS

- Caller hợp lệ scrape được endpoint.
- Caller không có identity bị từ chối.
- Credential sai/hết hạn bị từ chối.
- Certificate sai hostname, hết hạn hoặc không tin cậy bị từ chối.
- Kiểm tra backend không thể bị bypass qua đường mạng khác.
- Xác minh credential không xuất hiện trong log/config export.
- Kiểm tra rotation và thu hồi trong môi trường test.

### 23.3. Data exposure và label hygiene

- Kiểm tra metric name, label, HELP text và exemplar.
- Xác minh không có token, password, PII hoặc raw payload.
- Kiểm tra raw URL path đã được thay bằng route template.
- Kiểm tra user/request/session ID không được dùng làm label.
- Đánh giá cardinality của metric family và label combination.
- Xác minh response không chứa config dump hoặc stack trace.

### 23.4. Scrape và ingestion abuse

- Kiểm tra interval, timeout và concurrency trong giới hạn test.
- Xác minh response size/sample limit hoạt động.
- Mô phỏng exporter chậm trong môi trường test.
- Kiểm tra target mới ngoài allowlist không được scrape.
- Xác minh egress của scraper không tới metadata/control plane endpoint.
- Kiểm tra remote-write/OTLP receiver xác thực writer và áp quota.
- Kiểm tra Pushgateway ACL, grouping key và delete permission.
- Xác minh cardinality spike được phát hiện và xử lý.

### 23.5. Kubernetes discovery và control plane

- Xác minh Prometheus service account chỉ có RBAC cần thiết.
- Kiểm tra role không được phép không thể tạo/sửa ServiceMonitor hoặc PodMonitor.
- Xác minh namespace/label selector không chọn workload ngoài scope.
- Kiểm tra ConfigMap/Secret và config reloader permissions.
- Audit target/config change và drift detection.
- Xác minh NetworkPolicy thực sự được CNI thực thi.

### 23.6. Điều kiện dừng

Dừng kiểm thử nếu target thuộc hệ thống ngoài scope, endpoint tiết lộ secret/dữ liệu thật, scrape gây tăng tải vượt ngưỡng, target injection tạo request tới địa chỉ không được phép hoặc ingestion làm tăng cardinality/storage ngoài kế hoạch. Ghi target ID, principal, path, thời điểm và kết quả; không ghi credential hoặc toàn bộ payload. Báo đầu mối theo Rules of Engagement.

## 24. Sai lầm thường gặp

**Expose `/metrics` ra Internet vì response chỉ có số liệu.** Metric và label có thể tiết lộ topology, phiên bản và hoạt động nội bộ. Giới hạn private network và scraper identity.

**Cho rằng endpoint read-only không có rủi ro.** Endpoint có thể bị dùng cho reconnaissance, scrape abuse và cardinality pressure. Áp access control và resource limits.

**Dùng chung listener cho metrics, debug và admin.** Caller scrape có thể tiếp cận endpoint nhạy cảm khác. Tách listener/path và authorization.

**Tin source IP hoặc User-Agent là authentication.** Header và network location không xác minh principal. Dùng mTLS/workload identity hoặc auth proxy.

**Đưa user ID hoặc raw path vào label.** Cardinality tăng và có thể lộ dữ liệu cá nhân. Dùng route template và aggregate.

**Chỉ drop high-cardinality label ở scraper.** Target vẫn tạo và truyền sample lớn. Sửa instrumentation ở nguồn và đặt budget.

**Scrape quá thường xuyên.** Endpoint hoặc dependency bị quá tải. Đặt interval, timeout và concurrency theo năng lực thực tế.

**Cho phép discovery không giới hạn.** Prometheus có thể bị khiến truy cập endpoint nội bộ ngoài dự kiến. Giới hạn namespace, target và egress.

**Cấp cluster-admin cho Prometheus.** Service discovery chỉ cần quyền đọc resource nhất định. Dùng RBAC tối thiểu.

**Không bảo vệ remote-write hoặc OTLP receiver.** Attacker có thể giả mạo metrics, làm tăng chi phí hoặc gây sai lệch dashboard. Xác thực writer, phân vùng tenant và quota.

**Để Pushgateway mở cho mọi workload.** Caller có thể ghi đè hoặc xóa metrics của job khác. Áp ACL theo identity và grouping key.

**Dùng metrics làm audit log.** Metrics aggregate không giữ đầy đủ actor, event và bằng chứng. Dùng audit log chuyên biệt.

**Tin dashboard login bảo vệ query API.** API có thể được gọi trực tiếp. Áp authorization ở query backend/API.

**Không kiểm soát metric từ exporter bên thứ ba.** Exporter có thể lộ metadata hoặc dùng credential quá rộng. Review version, quyền, labels và egress.

## 25. Quy trình rà soát metrics endpoint

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê application metrics endpoint, exporter, OTLP receiver, remote-write receiver, Pushgateway và query/admin interface.
2. Ghi owner, workload, listener, path, port, protocol, direction và caller.
3. Phân loại public/private exposure và đối chiếu firewall, DNS, Service, Ingress/Gateway, NetworkPolicy.
4. Xác minh scraper/producer identity, authentication, authorization, TLS và certificate lifecycle.
5. Rà soát metric name, label, HELP text, exemplar và data classification.
6. Đánh giá cardinality, sample volume, response size, scrape interval và timeout.
7. Kiểm tra service discovery, target allowlist, relabeling và egress restriction.
8. Rà soát Kubernetes monitoring CRD, namespace selector, RBAC và Secret access.
9. Kiểm tra remote write, OTLP, Pushgateway, query API và multi-tenant isolation.
10. Xác minh exporter credential, downstream permission, version và resource limits.
11. Kiểm tra logging, audit, metrics pipeline, retention và config drift.
12. Thực hiện controlled tests với target và identity được cấp.
13. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
14. Cập nhật attack surface inventory khi endpoint, scraper, label, ingestion path hoặc exposure thay đổi.

Mỗi metrics endpoint cần có owner, purpose, caller, network path, identity, protocol, metric scope, label policy, cardinality budget, scrape interval, response limit và evidence kiểm thử. Mỗi ingestion endpoint cần thêm writer identity, tenant mapping, quota, retention và destination. Khi các thông tin này được duy trì, tổ chức có thể xác định ai đang đọc hoặc ghi telemetry, dữ liệu nào bị lộ và thay đổi nào có thể làm tăng attack surface.

## Kết luận

Metrics endpoint cung cấp dữ liệu quan trọng cho vận hành nhưng cũng là giao diện có thể tiết lộ topology, phiên bản, trạng thái và hoạt động nội bộ. Bảo vệ endpoint cần phân biệt scrape target với ingestion, query và admin interface; giới hạn network path và caller identity; dùng TLS/mTLS và quyền read-only; kiểm soát metric name, label, exemplar và cardinality; bảo vệ service discovery, scrape config, Kubernetes RBAC, remote write, OTLP và Pushgateway; đồng thời giám sát scrape load, target drift và access event. Metrics nên phản ánh dữ liệu aggregate cần thiết và không chứa secret hoặc định danh cá nhân. Khi inventory được duy trì cùng identity, network, data scope và limits, tổ chức có thể giữ được khả năng quan sát mà giảm nguy cơ reconnaissance, scrape abuse và chi phí do cardinality bất thường.
