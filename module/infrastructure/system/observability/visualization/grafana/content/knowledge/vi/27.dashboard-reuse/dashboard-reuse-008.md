# Rà soát dashboard cộng đồng theo metric, phiên bản và nhu cầu

> **Chương:** Tái sử dụng dashboard  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Bài học tập trung vào việc đánh giá, tùy biến và kiểm chứng dashboard do cộng đồng chia sẻ trước khi dùng trong hệ thống thật; kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác biệt giữa **dashboard mẫu**, **dashboard tương thích** và **dashboard đã được nghiệm thu cho vận hành**.
2. Xác định câu hỏi vận hành, người xem và hành động cần hỗ trợ trước khi tìm dashboard cộng đồng.
3. Lập inventory metric names, kiểu metric, labels, exporters, scrape jobs và datasource đang tồn tại trong môi trường thực.
4. Kiểm tra dashboard mẫu có dựa vào metric schema, labels, recording rules hoặc exporters mà hệ thống chưa có hay không.
5. Đánh giá tính tương thích của Grafana server, panel types, datasource plugins, Prometheus/Loki/Tempo backends và các tính năng phụ thuộc phiên bản.
6. Đọc các thành phần quan trọng của dashboard JSON: UID, datasource references, queries, variables, transformations, panels, field options, annotations và links.
7. Phân biệt **No data do không khớp schema** với **No data do telemetry mất hoặc dịch vụ thật sự không có hoạt động**.
8. Rà soát nguồn gốc, giấy phép, nội dung links, plugins, quyền datasource và nguy cơ tiết lộ dữ liệu khi nhập một dashboard bên ngoài.
9. Phân tích rủi ro hiệu năng: cardinality, truy vấn rộng, regex, histogram, high-frequency refresh và số lượng series.
10. Chuyển đổi dashboard mẫu sang metric schema hiện hữu mà vẫn giữ đúng đơn vị, phép tính và ngữ nghĩa đo lường.
11. Đặt tiêu chí PASS/FAIL/BLOCKED, thực hiện thử nghiệm trong lab trước khi import/provision production và ghi bằng chứng.
12. Quản lý UID, phiên bản nguồn, changelog, owner và quy trình cập nhật để dashboard đã chọn có thể tái sử dụng bền vững.

**Câu hỏi trọng tâm:** “Dashboard cộng đồng này có thật sự trả lời câu hỏi của đội vận hành bằng dữ liệu, phiên bản và quyền truy cập đang có, hay chỉ tạo một giao diện trông hợp lý?”

## 2. Dashboard cộng đồng là điểm khởi đầu, không phải giải pháp đã kiểm chứng

Trong hệ sinh thái Grafana, các cộng đồng và nhà cung cấp chia sẻ dashboard JSON hoặc mẫu dashboard cho hệ điều hành, Kubernetes, database, ứng dụng, message broker, tracing và nhiều nguồn khác. Một dashboard có thể có thiết kế hữu ích nhưng chứa những giả định không đúng với hệ thống của bạn.

Ví dụ một dashboard “Application HTTP Overview” có thể giả định:

- Ứng dụng dùng một client instrumentation phát metric http_server_requests_seconds_count;
- Labels có tên application, uri, method, status;
- Prometheus được scrape qua job cụ thể;
- Histogram duration có classic buckets với label le;
- Grafana có sẵn panel plugin hoặc transformation được dùng;
- Variables được định nghĩa theo bộ labels đó;
- Panel 5xx ratio tính từ HTTP server metrics ở tầng application.

Trong khi môi trường thực lại dùng http_requests_total, service, route, status_code; hoặc dữ liệu đến từ OpenTelemetry Collector qua remote-write, với schema khác.

**Không nên nhấn Import rồi coi mọi panel trống là do ứng dụng chưa chạy.** Cần đối chiếu dữ liệu, phiên bản và mục tiêu.

### 2.1. Ba trạng thái cần phân biệt

| Trạng thái | Dấu hiệu | Có nên dùng production? |
|---|---|---|
| Mẫu tham khảo | Có JSON, ảnh preview hoặc mô tả | Chưa |
| Tương thích sơ bộ | Import được; một số panel trả dữ liệu | Chưa đủ |
| Đã nghiệm thu | Queries đúng semantics, dữ liệu tin cậy, quyền đúng, hiệu năng ổn, có owner | Có thể triển khai theo quy trình |

Một dashboard có nhiều lượt tải hoặc được cộng đồng sử dụng rộng rãi không tự động phù hợp với hệ thống cụ thể.

### 2.2. Ba trục đánh giá chính

~~~mermaid
flowchart TD
    A["Dashboard cộng đồng"] --> B["Nhu cầu: ai xem, quyết định gì?"]
    A --> C["Dữ liệu: metric, label, exporter, datasource"]
    A --> D["Tương thích: Grafana, plugin, backend, tính năng"]
    B --> E["Kiểm tra bảo mật, hiệu năng, semantics"]
    C --> E
    D --> E
    E --> F{"Đạt điều kiện? "}
    F -->|Có| G["Lab import → sửa thích nghi → test → quản trị"]
    F -->|Không| H["Loại, thay mẫu khác hoặc bổ sung telemetry"]
~~~

Không có một trục nào đủ để quyết định. Dashboard phù hợp nghiệp vụ nhưng thiếu metrics cần thiết vẫn không sử dụng được; dashboard có đủ metrics nhưng sai cách tính error ratio vẫn nguy hiểm.

## 3. Bắt đầu từ người xem và câu hỏi, không từ screenshot

Trước khi mở kho dashboard, viết một bản yêu cầu ngắn.

### 3.1. Mẫu xác định nhu cầu

| Trường | Ví dụ |
|---|---|
| Audience | On-call SRE và ứng dụng checkout |
| Mục đích | Phát hiện và khoanh vùng checkout 5xx, latency, pool saturation |
| Quyết định | Có rollback, mở trace/log, gọi nhóm payment hay database? |
| Scope | Production, nhiều regions, service checkout |
| Tín hiệu phải có | RPS, 5xx ratio, p95, error breakdown, dependency latency |
| Tín hiệu có thì tốt | Exemplars, deployment annotations, traces, Loki logs |
| Time window | 15 phút gần nhất và 24 giờ lịch sử |
| Ràng buộc | Viewer phải xem được, chi phí truy vấn giới hạn |
| Owner | Nhóm checkout/observability |
| Mức độ thay đổi | Dashboard-as-code có review và rollback |

### 3.2. Chọn mẫu theo câu hỏi

| Nhu cầu | Dashboard nên ưu tiên | Thường không cần |
|---|---|---|
| Host saturation | CPU, memory, disk, network theo instance | Raw application traces mọi request |
| Kubernetes workload | Replicas, restarts, resource usage, namespace | Database query plan chi tiết nếu không liên quan |
| Application RED | Request rate, errors, duration theo service/route | Chỉ host CPU không có user impact |
| Database health | Connections, transactions, lock waits, replication | Một bảng RPS HTTP không có DB metrics |
| Message processing | Consumer lag, throughput, failures, queue depth | Chỉ graph pod count |
| Correlation | Metrics → logs/traces theo service/time/trace ID | Nhiều panels không có liên kết hoặc scope |

Dashboard có 40 panels không tốt hơn dashboard có 8 panels trả lời đúng câu hỏi.

### 3.3. Phân biệt panel bắt buộc và panel tùy chọn

Hãy xếp mức:

- **Must-have:** Thiếu thì dashboard không đáp ứng nhiệm vụ.
- **Should-have:** Tăng khả năng khoanh vùng nhưng có thể triển khai bổ sung.
- **Nice-to-have:** Bổ sung sự thuận tiện hoặc trình bày.

Nếu dashboard không có error ratio trong khi mục tiêu là phân tích incident 5xx, việc nó có 20 panel về CPU không bù được khoảng trống đó.

## 4. Nguồn dashboard và thông tin phải ghi nhận

Một mẫu có thể đến từ thư viện dashboard của Grafana, repository mã nguồn của exporter, tài liệu của một vendor, hoặc kho nội bộ đã được review. Cần lưu **provenance** thay vì chỉ giữ file JSON không rõ nguồn.

### 4.1. Hồ sơ ứng viên

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Tên dashboard | Tên tại nguồn |
| Trang nguồn/repository | URL hoặc identifier được phép lưu |
| Tác giả/maintainer | Nhóm hoặc tổ chức chịu trách nhiệm |
| Phiên bản/revision | Release, tag, commit hoặc revision |
| Ngày rà soát | Ngày nhóm kiểm tra bản hiện tại |
| Giấy phép/điều khoản | Có quyền dùng, sửa và phân phối nội bộ không? |
| Grafana version được nêu | Chỉ ghi nếu nguồn thực sự khai báo |
| Datasource yêu cầu | Prometheus, Loki, Tempo hoặc loại khác |
| Exporters/recording rules | Dependencies mà dashboard giả định |
| Plugins/panel types | Tính năng built-in hay plugin bên ngoài |
| Risks/notes | Links lạ, queries nặng, thiếu labels, auth |
| Trạng thái | Candidate/Rejected/Adapted/Accepted/Deprecated |

Nếu giấy phép hoặc provenance không rõ, cần kiểm tra với policy của tổ chức trước khi đưa dashboard vào source of truth.

### 4.2. Ảnh preview chỉ nói lên hình thức

Một screenshot không chứng minh:

- Metric tồn tại;
- Value mapping đúng;
- Dữ liệu đang cập nhật;
- Panel sử dụng đúng unit;
- Datasource có quyền;
- Backend hỗ trợ query;
- Variables chạy với multi-value;
- Query scale tốt ở production.

Đánh giá bằng JSON, câu truy vấn và dữ liệu lab thực, không bằng ảnh.

### 4.3. Không suy tính tương thích chỉ từ độ phổ biến

Lượt tải, stars hay tuổi đời có thể là tín hiệu về mức được biết tới, nhưng không phải bằng chứng kỹ thuật. Một mẫu nổi tiếng vẫn có thể dựa vào metric cũ hoặc một plugin đã thay đổi cách hoạt động.

## 5. Lập inventory môi trường đích trước khi chọn dashboard

Không thể đánh giá metric compatibility nếu chưa biết môi trường có gì.

### 5.1. Danh sách cần thu thập

1. Grafana server version, edition và organization.
2. Danh sách datasource, loại, UID và quyền.
3. Prometheus/backend metrics version và phạm vi tenant.
4. Loki/Tempo nếu dashboard có logs/traces.
5. Exporter/agent/version: node exporter, kube-state-metrics, database exporter, SDK, Collector hoặc loại khác.
6. Scrape jobs, scrape interval và target health.
7. Metrics thực có, metric type, units, labels.
8. Recording rules và relabeling.
9. Retention, query limits, cardinality budgets.
10. Mức truy cập của Viewer/on-call và cách provisioning.

### 5.2. Đầu tiên xác nhận datasource

Trong Grafana Explore, chọn đúng datasource. Với Prometheus:

~~~promql
up
~~~

Quan sát labels job và instance, thời gian sample, các target được scrape. Metric up đo trạng thái scrape target; nó **không** thay thế tình trạng hoạt động nghiệp vụ của ứng dụng.

### 5.3. Kiểm tra metric cụ thể thay vì đoán

Ví dụ mẫu yêu cầu node_cpu_seconds_total:

~~~promql
node_cpu_seconds_total
~~~

Nếu không có dữ liệu:

- Datasource có đúng môi trường không?
- Node exporter đã deploy và được scrape chưa?
- Job/instance selector có khớp không?
- Metric tên khác do pipeline/rename hay không?
- Time range có bao trùm dữ liệu?
- User có quyền đọc tenant/datasource này không?

Không tạo một metric từ giả định của dashboard nếu chưa có telemetry.

### 5.4. Ghi metric mapping

| Chỉ số logic | Metric mẫu giả định | Metric thực có | Quyết định |
|---|---|---|---|
| HTTP request rate | http_server_requests_seconds_count | http_requests_total | Viết lại query và labels |
| HTTP errors | status label | status_code label | Chuyển selector |
| HTTP duration | http_server_requests_seconds_bucket | http_request_duration_seconds_bucket | Kiểm tra histogram units/buckets |
| Host CPU | node_cpu_seconds_total | node_cpu_seconds_total | Có thể dùng sau khi xác nhận labels |
| DB pool pending | hikaricp_connections_pending | Metric khác hoặc chưa có | Thêm mapping hoặc BLOCKED |
| Traces | Tempo attributes | resource.service.name khác key | Sửa data link/query |

Một mapping phải xác nhận **cùng đại lượng và ngữ nghĩa**, không chỉ tên gần giống.

## 6. Rà soát metric names, type và đơn vị

Đây là bước quan trọng hơn việc chỉnh màu.

### 6.1. Tên metric không phải chuẩn chung cho mọi framework

HTTP server metrics có thể mang nhiều tên khác nhau tùy framework, OpenTelemetry instrumentation hoặc exporter. Không thay tên metric bằng tìm-và-thay hàng loạt nếu labels, units hoặc boundaries khác nhau.

### 6.2. Counter, gauge và histogram

| Metric type | Ví dụ | Phép xử lý thường hợp lý | Sai lầm thường gặp |
|---|---|---|---|
| Counter | request_total | rate(), increase() rồi aggregate | Dùng giá trị tích lũy làm RPS |
| Gauge | memory_bytes, queue_depth | Giá trị hiện tại, sum/max/avg theo mục tiêu | Dùng rate() như counter mà không xét semantics |
| Classic histogram | request_duration_seconds_bucket | rate từng bucket, sum by(le, dimensions), histogram_quantile | Bỏ le hoặc avg quantiles |
| Native histogram | Histogram sample native | Dùng hàm và backend tương thích | Giả định luôn có chuỗi _bucket |
| Summary quantiles | Client-side quantile | Xem theo instance/phạm vi định nghĩa | Cộng hoặc avg quantiles để tạo p95 tổng |

### 6.3. Phép tính RPS

Nếu metric thực là counter http_requests_total:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Đơn vị: requests/second ước lượng theo cửa sổ 5 phút. Rate phải áp dụng lên từng counter series trước khi sum để nhận biết reset.

### 6.4. Error ratio

Nếu label thật là status_code:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Tử số và mẫu số phải có cùng grouping và scope. Format phần trăm trong Grafana phải phù hợp: expression trả ratio 0–1 thì dùng unit percent thích hợp, không nhân 100 hai lần.

### 6.5. p95 từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Metric ví dụ đo giây. Nếu dashboard mẫu đo milliseconds hoặc metric thực có đơn vị khác, phải kiểm tra chứ không chỉ đổi unit hiển thị.

### 6.6. Không sửa thành 0 khi metric vắng

Một query No data có thể do thiếu instrumentation, selector sai, target down hoặc permission. Zero-fill tùy tiện có thể biến lỗi quan sát thành biểu đồ “khỏe”. Trạng thái No data cần được phân biệt với zero hợp lệ.

## 7. Rà soát labels và group keys

Ngay cả khi tên metric đúng, query vẫn có thể sai vì labels.

### 7.1. Nhãn thường phải đối chiếu

| Khái niệm | Ví dụ ở dashboard mẫu | Ví dụ môi trường thực |
|---|---|---|
| Application | application | service |
| Kubernetes workload | deployment | app hoặc workload |
| HTTP route | uri | route |
| HTTP status | status | status_code |
| Region | availability_zone | region |
| Environment | env | environment |
| Instance | pod | instance |
| DB pool | pool_name | pool |

Đây chỉ là những cặp minh họa. Không giả định các nhãn tự tương đương nếu biểu thị đối tượng khác.

### 7.2. Giữ đúng mức tổng hợp

Dashboard overview muốn RPS theo service:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Nếu thay nhãn source bằng job mà trong hệ thống một job scrape nhiều services, kết quả không còn là RPS theo service.

### 7.3. by và without

- sum by(service) chủ động chỉ giữ service.
- sum without(instance, pod) bỏ đúng hai labels đó và giữ mọi labels còn lại; các nhãn mới như route/status_code có thể làm output phân mảnh.

Cần review phép aggregation khi chuyển một dashboard từ metric schema này sang schema khác.

### 7.4. Variable options cũng cần đổi

Nếu dashboard mẫu lấy options từ label application nhưng metrics thực chỉ có service, variable dropdown sẽ rỗng. Sửa variable query/source và kiểm tra panels tham chiếu variable đó.

### 7.5. Chuẩn hóa route template

Tránh route chứa raw IDs như /users/1234. Label route nên dùng template hoặc giá trị được giới hạn cardinality, nếu exporter hỗ trợ. Dashboard mẫu sử dụng raw path có thể tạo series count rất lớn.

## 8. Các metric dependencies thường bị bỏ qua

Dashboard cộng đồng có thể cần nhiều hơn một exporter.

### 8.1. Host metrics

Dashboard host thường cần node exporter hoặc nguồn metric tương đương. Node CPU, disk, memory và network không tự xuất hiện khi chỉ có ứng dụng phát request metrics.

### 8.2. Kubernetes metrics

Dashboard workload có thể cần:

- Kubelet/cAdvisor usage metrics;
- kube-state-metrics cho desired/available replicas, pod state và resource declarations;
- metrics từ control-plane hoặc cluster components;
- quyền truy vấn tương ứng.

Không coi một query trả No data là “không có pods lỗi” khi kube-state-metrics chưa được cài hoặc scrape.

### 8.3. Database metrics

Dashboard PostgreSQL/MySQL có thể cần exporter và quyền đọc database views. Không phải mọi exporter hoặc version đều phát cùng metric names.

### 8.4. Application metrics

RPS, error ratio, request duration và dependency metrics thường cần SDK/framework instrumentation. Nếu ứng dụng không phát HTTP histogram, không thể tạo p95 chính xác chỉ từ request count.

### 8.5. Recording rules

Một dashboard mẫu có thể dùng metric đã được precompute, ví dụ một recording rule theo service. Nếu rule không tồn tại, query không có dữ liệu dù raw metrics có đủ. Cần xác định rule definition, scope, labels, unit và khả năng tái tạo một cách có kiểm soát.

Không thêm recording rules vào production chỉ để làm dashboard mẫu đẹp, trước khi đánh giá chi phí và ngữ nghĩa.

## 9. Kiểm tra phiên bản Grafana và plugin

### 9.1. Những thứ cần kiểm tra riêng

- Grafana server full version/build/edition;
- Datasource plugin IDs và versions;
- Panel plugin hoặc visualization plugin nếu mẫu dùng;
- Alerting/data links/transformations feature availability;
- Prometheus/Loki/Tempo backend versions và API features;
- Exporter/agent/library versions;
- Dashboard JSON schemaVersion và các fields do exporter tạo;
- Các tính năng phụ thuộc deployment mode/feature flags.

**Không suy luận version plugin từ tên datasource, hoặc suy mọi backend capability chỉ từ version Grafana.**

### 9.2. Ma trận kỹ thuật

| Thành phần | Ứng viên yêu cầu | Môi trường thực | Kết luận cần ghi |
|---|---|---|---|
| Grafana core | Version/feature từ source | Full build thực | Compatible/Need test/Blocked |
| Visualization | Time series, Table, plugin khác | Panel types đã cài | Available/Unsupported |
| Prometheus datasource | Query + data links/exemplars nếu dùng | Plugin/UID thực | PASS/FAIL |
| Loki datasource | Log panel/derived fields nếu dùng | Plugin/UID thực | PASS/FAIL/NA |
| Tempo datasource | Traces/trace links nếu dùng | Plugin/UID thực | PASS/FAIL/NA |
| Backend metrics | PromQL/range/histogram support | Prometheus-compatible backend | Verified/Blocked |
| Exporter | Metric schema, version | Instrumentation hiện hữu | Matched/Needs mapping |
| Permissions | Viewer dashboard/data source | RBAC và tenant thực | Allowed/Denied |

### 9.3. Tính năng built-in và third-party

Nếu dashboard dùng panel type không có sẵn, cần biết:

- Plugin ID và nhà phát triển;
- Nguồn chính thức hoặc được tổ chức chấp thuận;
- Chữ ký/plugin policy tương thích;
- Grafana core version requirement;
- Khả năng bảo trì và tình trạng nâng cấp;
- Quyền plugin được yêu cầu;
- Lựa chọn panel built-in thay thế.

Không cài plugin lạ vào production chỉ vì dashboard JSON có yêu cầu. Cần review an ninh và compatibility.

### 9.4. Tránh khẳng định minimum version thiếu căn cứ

Khi chưa có version cụ thể của mẫu và stack, ghi “phụ thuộc phiên bản/plugin, phải kiểm thử” thay vì tự bịa một minimum version. Đọc release notes của đúng version khi quy trình cho phép và ghi kết quả đã test trong ma trận.

### 9.5. Mẫu không có trường phiên bản rõ ràng

Đừng suy rằng dashboard dùng được trên mọi bản Grafana. Import thử trong lab, kiểm tra migration warnings, unknown panel types, fieldConfig, transformations, deprecated options và kết quả query.

## 10. Tương thích datasource Prometheus, Loki, Tempo

Dashboard mẫu có thể chỉ có Prometheus hoặc phối hợp nhiều signals.

### 10.1. Prometheus

Kiểm tra:

- Datasource name và UID;
- PromQL syntax/backend support;
- Scrape jobs, labels, recording rules;
- Min interval, step, $__rate_interval;
- Query result type instant/range;
- Metrics freshness.

### 10.2. Loki

Nếu có log panel, kiểm tra:

- Loki datasource UID;
- Stream labels so với parsed fields;
- LogQL query và parser stages;
- Retention và tenant;
- Field extraction/derived fields;
- Time range, quyền Viewer.

Ví dụ LogQL:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Không coi query này là universal. Nếu env nằm trong JSON chứ không phải stream label, phải đưa điều kiện vào tầng filter phù hợp.

### 10.3. Tempo

Nếu có traces/links, kiểm tra:

- Tempo datasource UID;
- TraceQL syntax;
- Span/resource attributes;
- Sampling, retention, tenant;
- Trace ID links;
- Service identity mapping.

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Một panel dashboard có link sang Tempo nhưng không có trace trong backend là thiếu dữ liệu hoặc correlation, không nhất thiết là lỗi dashboard UID.

### 10.4. Cross-signal mapping

| Ý nghĩa | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | service | service_name | resource.service.name |
| Environment | environment | env | deployment.environment (nếu có) |
| Region | region | region | cloud.region (nếu có) |
| Trace ID | Exemplar metadata nếu có | trace_id field nếu log ghi | Trace identifier |

Tất cả đều là ví dụ. Phải xác nhận schema thực tế và bảo toàn time range khi drill-down.

## 11. Đọc dashboard JSON trước khi import

Dashboard JSON là artifact cấu hình; review như một change kỹ thuật.

### 11.1. Những vùng cần xem

| Vùng JSON/thiết kế | Cần kiểm tra |
|---|---|
| uid, title | Có trùng UID nội bộ? Title có đúng đối tượng? |
| id | Không dùng numeric ID từ source làm identity ở đích |
| schemaVersion | Có phù hợp Grafana đang chạy và import path? |
| panels[].type | Panel built-in hay plugin cần cài? |
| panels[].targets | PromQL, LogQL, TraceQL, datasource references |
| fieldConfig | Units, thresholds, value mappings |
| transformations | Grouping, join keys, reduces, organize fields |
| templating.list | Variables và label values |
| annotations | Nguồn annotation, tags, permissions |
| links | External URLs, dashboard UID targets, variables |
| datasource references | Mapped UIDs có đúng môi trường? |
| refresh/time | Có quá nặng hoặc quá ngắn? |

Cấu trúc JSON thực tế thay đổi theo Grafana version, panel/plugin và loại export. Bảng là checklist đọc logic, không phải schema cố định.

### 11.2. Rà soát query trong targets

Tìm các điểm rủi ro:

- Query toàn bộ cluster khi panel chỉ cần một service;
- Regex matcher quá rộng;
- Time window quá ngắn so với scrape interval;
- Histogram query mất label le;
- Error numerator và denominator không cùng scope;
- Instant query dùng khi muốn time series hoặc ngược lại;
- Query metric name không tồn tại;
- Recording rule chưa được deploy;
- Label value hardcode theo môi trường mẫu.

### 11.3. Rà soát transformations

Một panel có thể query đúng nhưng transformation làm sai kết quả:

- Join frames theo row position thay vì service/instance key;
- Reduce Last not null khiến giá trị cũ trông như hiện tại;
- Ẩn label xác định nhóm trước khi join;
- Convert unit không đúng;
- Group by field khác với ý nghĩa trong title;
- Filter fields làm mất một datasource.

Sau import, kiểm tra Query Inspector và output frame sau transformations.

### 11.4. Rà soát links và annotations

Một URL trong mẫu có thể trỏ đến:

- Grafana instance của tác giả;
- Một runbook nội bộ của tác giả;
- External documentation không được phê duyệt;
- Datasource UID hoặc folder UID không tồn tại;
- Một endpoint nhận query parameters chứa thông tin nhạy cảm.

Trước khi dùng trong môi trường thật, thay hoặc bỏ links không thuộc phạm vi được phép.

## 12. Rà soát bảo mật và provenance

Một dashboard cộng đồng là một dependency ngoài tổ chức; xử lý theo chính sách supply-chain và least privilege.

### 12.1. Trước khi tải hoặc sử dụng artifact

Ghi nguồn chính thức/repository, license, maintainer, revision, nội dung thay đổi và người review. Nếu không xác minh được xuất xứ hoặc quyền sử dụng, đánh dấu cần xem xét trước khi triển khai.

### 12.2. Các rủi ro cần rà soát

- Plugin chưa được chấp thuận hoặc không có nguồn rõ;
- External links có thể gửi variables qua URL;
- Query tới datasource không thuộc scope cho phép;
- Text/custom panels chứa nội dung HTML/links cần review;
- Query gây tải quá lớn;
- Biến chứa ID cá nhân hoặc token;
- Dashboard import ghi đè UID đã được sở hữu;
- Datasource có credential/quyền vượt mức cần thiết;
- Tenant filter hoặc RBAC bị hiểu nhầm như biến UI.

### 12.3. Variables không phải boundary bảo mật

Chọn environment=prod hoặc tenant=A chỉ là filter UI; nó không cấp hoặc thu hồi quyền. Quyền phải được thực thi bởi Grafana RBAC/folder, datasource permissions và backend tenant authorization.

### 12.4. Không đưa secrets vào JSON/URL

Không lưu passwords, API keys, bearer tokens hoặc connection strings chứa credential trong:

- Panel description;
- Data link URLs;
- Dashboard variables;
- Dashboard JSON được commit;
- Screenshots hoặc bug reports.

Dùng datasource credentials được quản lý theo đúng quy trình.

## 13. Rà soát hiệu năng và cardinality

Dashboard mẫu có thể chạy nhanh trên demo vài hosts nhưng gây tốn tài nguyên ở production với nhiều services/labels.

### 13.1. Những yếu tố làm tải tăng

- Query không filter environment/cluster/service;
- Regex match quá rộng, đặc biệt All;
- Metric có labels high cardinality;
- Panels hiển thị quá nhiều series;
- Repeated panels theo hàng trăm variable values;
- Chạy đồng thời hàng chục queries;
- Refresh mỗi vài giây;
- Query range dài với step nhỏ;
- Histogram buckets nhiều labels;
- Transformations nặng ở Grafana;
- Data links hoặc logs query kéo lượng dữ liệu lớn.

### 13.2. Ước lượng số series

Ví dụ lý thuyết:

- 30 services;
- 8 regions;
- 40 routes;
- 5 status groups.

Số tổ hợp tiềm năng:

\[
30 \times 8 \times 40 \times 5 = 48\,000
\]

Đây chưa tính instance/pod. Không phải mọi tổ hợp đều có dữ liệu, nhưng minh họa vì sao một panel giữ tất cả dimensions có thể trở nên nặng.

### 13.3. Tổng hợp sớm khi hợp lý

Dashboard overview có thể dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Thay vì trả từng instance, route, status cho Grafana rồi mới Group by bằng transformation. Nhưng giữ khả năng drill-down khi cần điều tra chi tiết.

### 13.4. Topk không luôn giải quyết backend cost

topk giới hạn series kết quả được chọn tại từng evaluation, nhưng backend vẫn cần xử lý các series đầu vào phù hợp để tính topk. Cần lọc scope và sửa cardinality ở nguồn nếu query quá lớn.

### 13.5. Time range, step và rate window

- Không hardcode rate window nhỏ hơn mức sample thực tế khi không đủ samples.
- Với Grafana và Prometheus, $__rate_interval thường hữu ích cho rate query nếu datasource cấu hình đúng scrape interval.
- Kiểm tra Min interval/Min step theo datasource và panel khi cần.
- Query Inspector có thể giúp xem step, query, response và lỗi.
- Không nhầm đồ thị ít điểm với “hệ thống ổn định”.

### 13.6. Benchmark trong lab

Ghi:

| Chỉ số | Cần quan sát |
|---|---|
| Query duration | Có vượt budget của nhóm? |
| Returned series | Có quá nhiều series cho panel? |
| Returned samples | Time range/step có hợp lý? |
| Dashboard load | Các panels có tải đồng thời gây chậm? |
| Backend timeout | Có query rejected hoặc timeout? |
| Refresh interval | Có phù hợp tính khẩn cấp và hạ tầng? |
| Memory/browser | Table/repeated panels có khiến UI khó dùng? |

Đánh giá trong conditions gần môi trường thật và với data volume đại diện.

## 14. Rà soát ngữ nghĩa biểu đồ và trạng thái dữ liệu

Một dashboard đẹp vẫn có thể dẫn tới quyết định sai nếu đơn vị, phép tổng hợp hoặc threshold không khớp.

### 14.1. Title nói đúng query không?

Ví dụ panel tên “Checkout Error Rate” nhưng query:

~~~promql
sum(rate(http_requests_total{status_code=~"5.."}[5m]))
~~~

Nếu không filter service=checkout, panel đang tổng tất cả services trong datasource. Cần thêm selector hoặc đổi title theo scope.

### 14.2. Unit

- Request rate: requests/s;
- Duration metric có hậu tố seconds: seconds hoặc format milliseconds sau chuyển đổi hiển thị;
- Error ratio 0–1: unit percent thích hợp;
- Memory/disk: bytes/binary bytes theo metric;
- CPU utilization: ratio hoặc cores tùy metric;
- Queue depth: count, không phải requests/s.

### 14.3. Thresholds

Threshold màu/alert trong mẫu có thể chỉ là demo. Ví dụ p95 > 500 ms là cảnh báo trong một service nhưng bình thường ở batch API khác. Cần map ngưỡng vào SLO, baseline và chính sách vận hành.

### 14.4. No data, zero và stale

- **No data:** Query không có series/points hoặc datasource lỗi.
- **Zero:** Có sample hợp lệ bằng 0.
- **Stale:** Giá trị cũ còn được hiển thị do reducer hoặc quy tắc xử lý.
- **Error:** Query/provider trả lỗi.

Không tô màu xanh cho No data và kết luận service khỏe.

### 14.5. Histogram và percentile

Nếu dashboard dùng p95 “trung bình p95 của các pods”, công thức có thể sai. Đối với classic histogram, thường cần cộng buckets theo group rồi mới histogram_quantile. Với native histogram hoặc summary phải xem API, query và semantics cụ thể.

## 15. Quy trình rà soát ứng viên theo giai đoạn

~~~mermaid
flowchart TD
    A["Định nghĩa nhu cầu"] --> B["Lập metric/label inventory"]
    B --> C["Lọc ứng viên theo datasource/exporter"]
    C --> D["Kiểm tra source, license, plugin, version"]
    D --> E{"Có hard blockers?"}
    E -->|Có| F["Reject / BLOCKED và ghi nguyên nhân"]
    E -->|Không| G["Import vào lab riêng"]
    G --> H["Map datasources, variables, metrics"]
    H --> I["Test query semantics / performance / security"]
    I --> J{"Đạt acceptance criteria?"}
    J -->|Không| K["Sửa có kiểm soát hoặc loại"]
    J -->|Có| L["Pin UID, owner, revision và deploy"]
    L --> M["Regression / maintenance"]
~~~

### 15.1. Giai đoạn A — Nhu cầu

Viết danh sách Must-have/Should-have/Nice-to-have và audience.

### 15.2. Giai đoạn B — Nguồn dữ liệu

Lập metric dictionary gồm name, type, labels, unit, exporter và scrape health.

### 15.3. Giai đoạn C — Sàng lọc mẫu

Loại sớm những mẫu buộc phải có nguồn không thể triển khai hoặc sai domain.

### 15.4. Giai đoạn D — Kiểm tra trust/compatibility

Ghi provenance, license, Grafana/plugin/backend version và nguy cơ an ninh.

### 15.5. Giai đoạn E — Import vào lab

Không import trực tiếp production khi chưa xác định UID collision và plugin requirements.

### 15.6. Giai đoạn F — Sửa thích nghi

Sửa queries, labels, variables, units, data links và folder/datasource mappings. Ghi diff và lý do.

### 15.7. Giai đoạn G — Nghiệm thu

Test với dữ liệu thật/fixture đại diện, Query Inspector, Viewer, multi-value, No data, time ranges và load.

### 15.8. Giai đoạn H — Duy trì

Pin source revision/UID, Git ownership, deployment review, rollback và lịch kiểm tra sau upgrade.

## 16. Bảng điểm đánh giá ứng viên

Dùng điểm số như công cụ so sánh, **không thay thế các điều kiện bắt buộc**.

| Nhóm đánh giá | Điểm tối đa | Câu hỏi chính |
|---|---:|---|
| Nhu cầu vận hành | 25 | Đủ panel bắt buộc và hướng hành động? |
| Metric/label/semantics | 30 | Query đúng đại lượng, schema, unit, grouping? |
| Version/plugin/backend | 15 | Có khả năng chạy trên stack thực và đã thử? |
| Bảo mật/provenance | 15 | Nguồn, license, plugins, RBAC và links an toàn? |
| Hiệu năng/vòng đời | 15 | Chạy ở scale thực, có owner/Git/rollback? |
| **Tổng** | **100** | |

### 16.1. Hard gates

Bất kể tổng điểm, phải BLOCK hoặc REJECT nếu:

- Không rõ quyền sử dụng hoặc nguồn không được phê duyệt;
- Bắt buộc plugin bị policy cấm;
- Panel bắt buộc dựa vào metric không thể cung cấp;
- Công thức SLO/error/latency sai mà chưa được sửa;
- Query lộ dữ liệu ngoài tenant/quyền;
- Query gây nguy cơ vượt tài nguyên mà chưa kiểm soát;
- UID import sẽ ghi đè đối tượng khác không có phê duyệt.

### 16.2. Cách dùng điểm

Ví dụ policy nội bộ **minh họa**, không phải tiêu chuẩn Grafana:

- 85–100: Ưu tiên thẩm định cuối nếu không vướng hard gate.
- 70–84: Có tiềm năng nhưng cần sửa và retest.
- Dưới 70: Cân nhắc mẫu khác hoặc tự thiết kế.
- Hard gate fail: Không được đưa production bất kể điểm.

Nhóm có thể điều chỉnh trọng số theo mức độ rủi ro, nhưng phải ghi policy trước khi chấm để tránh thiên lệch theo screenshot.

## 17. Mẫu ma trận compatibility thực hành

| Tiêu chí | Dashboard ứng viên | Môi trường lab | Môi trường prod | Kết quả |
|---|---|---|---|---|
| Grafana server | Phiên bản đã công bố hoặc Unknown | Build thực | Build thực | PASS/BLOCKED |
| Panel plugins | IDs/versions yêu cầu | Cài đặt? | Được duyệt? | PASS/FAIL |
| Datasource | Prometheus + Loki? | UIDs thực | UIDs thực | PASS/FAIL |
| Metric requests | http_server_requests_seconds_count | http_requests_total | http_requests_total | NEEDS_MAPPING |
| Metric histogram | Classic bucket | Có/Không | Có/Không | PASS/BLOCKED |
| Status label | status | status_code | status_code | NEEDS_MAPPING |
| Service label | application | service | service | NEEDS_MAPPING |
| Recording rules | Có/Không | Đã có? | Đã có? | PASS/BLOCKED |
| Variables | application, namespace | service, environment | service, environment | NEEDS_MAPPING |
| Alerting/link | UID/variables | Đúng target? | Đúng target? | PASS/FAIL |
| Permissions | Viewer | Test | Test | PASS/FAIL |
| Performance | Refresh/series/step | Benchmark | Budget | PASS/FAIL |
| Source/license | Link và revision | Đã review | Được duyệt | PASS/BLOCKED |

Mỗi PASS cần bằng chứng. Mỗi NEEDS_MAPPING cần query hoặc config sửa và retest.

## 18. Tình huống minh họa: chuyển dashboard HTTP từ framework khác

### 18.1. Dashboard ứng viên

Một dashboard giả định tên “HTTP Service Overview” có query:

~~~promql
sum by (application) (
  rate(http_server_requests_seconds_count{
    application=~".+"
  }[5m])
)
~~~

Nó dùng label application và metric của một instrumentation schema cụ thể.

### 18.2. Môi trường đích

Ứng dụng thực phát:

~~~promql
http_requests_total
~~~

với labels:

~~~text
service="checkout"
environment="prod"
region="ap-southeast-1"
route="/api/orders"
method="POST"
status_code="200"
instance="checkout-1"
~~~

### 18.3. Query thích nghi

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~".+"
  }[5m])
)
~~~

Điểm cần kiểm chứng:

- Cùng đo incoming server requests hay một bên đếm client requests?
- Có nhiều lớp gateway/app cùng đếm không?
- Counters có reset được xử lý không?
- service identity có ổn định giữa deployments không?
- Dashboard có cần region hay route breakdown không?

Thay tên metric không đủ nếu hai bên đếm ở hai tầng khác nhau.

### 18.4. Error ratio thích nghi

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

Nếu application định nghĩa lỗi bao gồm timeout hoặc business exceptions không nằm trong 5xx, cần thay công thức theo SLO definition được phê duyệt.

### 18.5. Latency

Mẫu có thể tính p95 từ http_server_requests_seconds_bucket. Hệ thống thực có http_request_duration_seconds_bucket. Trước khi đổi:

1. Xác nhận cả hai đo cùng phần request lifecycle.
2. Kiểm tra unit seconds.
3. Kiểm tra classic histogram và label le.
4. Xác nhận bucket boundaries.
5. Kiểm tra grouping theo service/region.
6. So kết quả với Explore và trace duration mẫu.

### 18.6. Kết quả sơ bộ

Nếu request count và errors tương thích nhưng histogram chưa được instrument, dashboard chỉ có thể nghiệm thu phần Rate/Errors; phần Duration phải BLOCKED hoặc thay bằng nguồn hợp lệ. Không tự hiển thị 0 ms như một p95 hợp lệ.

## 19. Tình huống minh họa: dashboard host có CPU sai đơn vị

### 19.1. Query từ mẫu

Một dashboard tính:

~~~promql
sum by (instance) (
  rate(node_cpu_seconds_total{mode!="idle"}[5m])
)
~~~

Kết quả có thể xấp xỉ tổng số CPU cores đang bận theo instance, không phải một phần trăm 0–100 nếu máy có nhiều cores.

### 19.2. Nếu mục tiêu là CPU busy fraction

Một cách tính minh họa từ idle fraction:

~~~promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
~~~

Giá trị gần 0–1, có thể format phần trăm phù hợp. Cần hiểu exporters, CPUs offline/online, labels và unit. Không gọi giá trị cores busy là percentage mà không chuyển đổi.

### 19.3. Điều cần review

- Series theo mode/cpu/instance có đúng không?
- Query có gộp các CPUs và mode đúng semantics?
- Panel hiện 100% khi toàn CPU bận hay hiện số cores busy?
- Instance filter có bao gồm node không mong muốn?
- Histogram/time range không liên quan nhưng step/window vẫn cần đủ samples.

**Bài học:** Sửa metric name và labels không đủ; phải so cả đơn vị vật lý và công thức.

## 20. Variables, links và datasource mapping sau import

### 20.1. Variables

Một dashboard community có thể định nghĩa:

- datasource;
- job;
- cluster;
- namespace;
- application;
- instance.

Nếu môi trường dùng service và environment, cần sửa variable names/queries và mọi panel tham chiếu.

### 20.2. Multi-value và Include All

Một selector single-value:

~~~promql
http_requests_total{service="checkout"}
~~~

Không thể trực tiếp dùng một giá trị chứa nhiều services theo cách so sánh equality đơn giản. Khi multi-select, dùng regex matcher và formatter Grafana phù hợp, kiểm tra query sau interpolation trong Query Inspector.

Ví dụ minh họa:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"$service"}[$__rate_interval])
)
~~~

Cần xác minh biến service được định nghĩa với định dạng multi-value phù hợp trong phiên bản Grafana thực tế; không mặc định mọi expansion đều an toàn cho regex.

### 20.3. UID và các liên kết nội bộ

Một dashboard community có thể mang UID của dashboard gốc và links sang những UIDs khác. Khi import:

- Kiểm tra UID trùng dashboard nội bộ hay không;
- Quyết định giữ UID nếu thực sự update cùng dashboard logic;
- Với bản mới độc lập, cấp UID mới và pin trong source of truth;
- Kiểm tra panel IDs và dashboard links;
- Thay links trỏ về Grafana instance của tác giả;
- Giữ vars/time context cho drill-down.

### 20.4. Datasource UID ở nhiều environments

| Thành phần | Lab | Production |
|---|---|---|
| Dashboard UID logic | checkout-health | checkout-health |
| Prometheus UID | prometheus-lab | prometheus-prod |
| Loki UID | loki-lab | loki-prod |
| Tempo UID | tempo-lab | tempo-prod |

Dù dashboard logic UID giữ nguyên giữa các instances/organizations tách biệt, datasource UIDs cần được map theo môi trường. Không để import dùng UID datasource của mẫu rồi truy vấn sai backend.

## 21. Quy trình import trong môi trường lab

### 21.1. Trước import

1. Ghi provenance, license, source revision.
2. Kiểm tra JSON và plugins yêu cầu.
3. Kiểm tra UID conflict.
4. Chọn folder lab và datasource thực.
5. Sao lưu dashboard bị ảnh hưởng nếu có khả năng update.
6. Không dùng Admin permissions rộng hơn cần thiết.
7. Không để JSON chứa credentials hoặc external links chưa review.

### 21.2. Import

Dùng giao diện Import dashboard hoặc cơ chế API/provisioning phù hợp với phiên bản. Điền datasource mappings có chủ đích. Không bật overwrite để bỏ qua cảnh báo UID collision.

### 21.3. Lần mở đầu tiên

Đánh giá:

- Panel nào báo Missing plugin?
- Panel nào báo No data?
- Panel nào query error?
- Variable dropdown có options?
- Units/value mappings có hợp lý?
- Datasource target có đúng?
- Links và annotations có thuộc hệ thống?
- Có panel quá nặng hoặc unresponsive?

### 21.4. Trình tự sửa

Ưu tiên sửa theo lớp:

1. Datasource và quyền;
2. Metric names/recording rules;
3. Labels/filter/grouping;
4. Variables;
5. Công thức/units;
6. Panel types/transformations;
7. Data links/annotations;
8. Performance/refresh;
9. Titles/descriptions;
10. Provisioning/source-of-truth.

Sửa hàng loạt mà không readback từng lớp sẽ khó biết nguồn gây thay đổi.

### 21.5. Readback sau mỗi nhóm sửa

Mở Explore với cùng query, time range, environment và tenant. So output trực tiếp với panel. Kiểm tra Query Inspector và transformation outputs.

### 21.6. Không dùng production làm nơi thử nghiệm lần đầu

Một dashboard có query rất nặng, repeated panels hoặc plugins không rõ nguồn có thể ảnh hưởng shared Grafana/backend. Cần sandbox/lab với dữ liệu đại diện trước khi rollout.

## 22. Bộ kiểm thử nghiệm thu

| Test ID | Mục tiêu | PASS khi |
|---|---|---|
| Q-01 | Nguồn gốc | Có source, revision, license và người review |
| Q-02 | Grafana/plugins | Panel types/plugins được hỗ trợ |
| Q-03 | Datasources | Mọi datasource UIDs đúng environment |
| Q-04 | Metrics | Must-have metrics tồn tại và có samples mới |
| Q-05 | Labels | Variables/selector/grouping theo schema thực |
| Q-06 | Counter semantics | Rate/increase được dùng đúng |
| Q-07 | Histogram/latency | Units, le, quantiles phù hợp |
| Q-08 | Error ratio | Tử và mẫu cùng scope/labels |
| Q-09 | No data | Không biến missing telemetry thành Healthy |
| Q-10 | Query cost | Response time và series count trong budget |
| Q-11 | Variables | Single/multi/All có kết quả đúng |
| Q-12 | Transformations | Join by key, reduce, fields đúng |
| Q-13 | Cross-signal | Loki/Tempo links giữ đúng service/time |
| Q-14 | Data links | Không có external URLs/UIDs sai |
| Q-15 | Viewer access | Đúng folder/datasource permissions |
| Q-16 | Tenant isolation | Không truy vấn ngoài tenant |
| Q-17 | UID | Import không ghi đè dashboard khác |
| Q-18 | Refresh/time range | Panel ổn với các khoảng thời gian cần dùng |
| Q-19 | Import reproducibility | JSON/source revision tái tạo được |
| Q-20 | Rollback | Có backup và revert path |
| Q-21 | Owner | Có nhóm nhận trách nhiệm bảo trì |
| Q-22 | Upgrade regression | Có test sau đổi Grafana/plugin/exporter |

PASS cần bằng chứng query, screenshots đã redact, timestamp hoặc issue đã review. BLOCKED phải nêu prerequisite thiếu; NOT APPLICABLE phải giải thích vì sao bỏ qua.

## 23. Khi nào nên tự thiết kế thay vì tiếp tục sửa mẫu?

Chọn tự thiết kế hoặc dùng template nội bộ khi:

- Mẫu thiếu phần lớn panels Must-have;
- Query semantics sai quá nhiều hoặc khó xác minh;
- Metric schema khác biệt hoàn toàn;
- Dashboard phụ thuộc plugin không được phê duyệt;
- Query performance khó đáp ứng;
- Source/license không rõ;
- Nhiều links/variables hardcoded khiến sửa chi phí cao;
- Không có owner và lịch bảo trì;
- Dashboard có dữ liệu nhạy cảm hoặc tenant boundaries đặc biệt;
- Một dashboard đơn giản hơn sẽ trả lời câu hỏi nhanh hơn.

### 23.1. Chi phí sửa so với xây mới

| Yếu tố | Sửa community dashboard | Tự thiết kế |
|---|---|---|
| Layout có sẵn | Lợi thế | Phải tạo |
| Metric schema phù hợp | Sửa ít nếu khớp | Thiết kế đúng từ đầu |
| Số plugins lạ | Có thể phát sinh dependency | Có thể tránh |
| Semantic correctness | Cần audit mọi query | Vẫn phải kiểm chứng |
| Long-term maintenance | Theo dõi upstream + local fork | Tự quản lý |
| Update upstream | Có thể phát sinh merge conflicts | Không phụ thuộc upstream |
| Time-to-value | Nhanh khi ứng viên gần đúng | Có thể nhanh hơn khi mismatch lớn |

Không cần một ngưỡng định lượng chung; sử dụng Hard gates và effort estimate của nhóm.

## 24. Quản lý vòng đời của bản đã tùy biến

Một dashboard cộng đồng sau khi thích nghi là một artifact nội bộ có owner, không nên chỉ được gọi là “dashboard tải về”.

### 24.1. Pin bản nguồn

Lưu:

- Source URL/repository;
- Upstream revision/tag/commit;
- Original JSON được cho phép lưu;
- Local diff;
- Grafana/plugin/backend versions đã test;
- Lý do sửa metric/label/threshold;
- Datasource mapping;
- Dashboard UID nội bộ;
- Owner và ngày review.

### 24.2. Không cập nhật upstream trực tiếp vào production

Khi upstream ra revision mới:

1. Đọc changelog/diff.
2. Xác định mục tiêu thay đổi có phù hợp không.
3. Kiểm tra metric schema và plugin requirements.
4. Merge/rebase trong branch được review.
5. Chạy Q-01 đến Q-22 tương ứng.
6. Kiểm tra UID/variables/links không đổi ngoài ý muốn.
7. Deploy staging/lab và quan sát.
8. Promote theo policy.
9. Ghi rollback source revision.

### 24.3. UID và source revision khác nhau

Dashboard UID định danh **dashboard logic**. Upstream release/tag và local Git commit định danh **phiên bản nội dung**. Không cấp UID mới mỗi lần update vì có thể làm gãy links từ runbooks, alerts và các dashboards khác.

### 24.4. Provisioning

Nếu dashboard được quản lý bằng file provisioning, cập nhật JSON ở nguồn chuẩn. UI edits có thể bị chặn hoặc ghi đè sau sync tùy provider settings. Kiểm tra folder UID, datasource references và behavior của phiên bản.

### 24.5. Deprecation

Khi mẫu đã lỗi thời hoặc có dashboard thay thế:

- Công bố replacement dashboard UID;
- Migrate alerts, runbooks, links và bookmarks được quản lý;
- Kiểm tra consumers;
- Đặt thời gian chuyển đổi;
- Backup và rollback;
- Xóa chỉ sau review.

## 25. Lab: rà soát hai dashboard ứng viên cho service checkout

### 25.1. Bối cảnh

Một nhóm đang xây dashboard checkout trên Grafana với Prometheus, Loki và Tempo. Team có hai ứng viên giả định:

- **Ứng viên A — Application RED:** RPS, error ratio, latency, dependency overview; yêu cầu một số metric names khác schema của checkout.
- **Ứng viên B — Host/Pod Health:** CPU, memory, restarts, disk; dùng dữ liệu node/kube exporters nhưng không có user-facing RED.

Mục tiêu là dashboard giúp on-call phát hiện và khoanh vùng 5xx/latency của checkout, sau đó xem logs/traces.

### 25.2. Nhiệm vụ 1 — Chốt Must-have

Viết ít nhất năm câu hỏi:

1. Checkout RPS là bao nhiêu?
2. Error ratio 5xx đang tăng ở region nào?
3. p95 latency có vượt SLO không?
4. Dependency nào tăng duration?
5. Từ điểm lỗi có mở được log/trace theo service/time không?

Đánh dấu host CPU và pod restarts là Should-have, không phải thay thế RED.

### 25.3. Nhiệm vụ 2 — Lập metric inventory

Trong Explore Prometheus (chỉ với dữ liệu lab):

~~~promql
up
~~~

~~~promql
http_requests_total
~~~

~~~promql
http_request_duration_seconds_bucket
~~~

Quan sát service, environment, region, status_code, route, instance và le nếu có. Nếu không có một metric, ghi rõ No data/missing instrumentation.

### 25.4. Nhiệm vụ 3 — Lập compatibility matrix

Với mỗi ứng viên, điền:

| Tiêu chí | Ứng viên A | Ứng viên B |
|---|---|---|
| Must-have RED | Có/sửa một phần | Thiếu |
| Metric names khớp | Cần mapping | Cần node/kube exporters |
| Histogram có thật | Kiểm tra | Không áp dụng cho RED |
| Plugins | Kiểm tra JSON | Kiểm tra JSON |
| Grafana version | Test | Test |
| Loki/Tempo drill-down | Cần cấu hình | Không phải trọng tâm |
| Query cost | Benchmark | Benchmark |
| Quyền và source | Review | Review |

Từ đó đưa ra lựa chọn và lý do, không chỉ chọn ứng viên đẹp hơn.

### 25.5. Nhiệm vụ 4 — Review JSON offline

Trong phạm vi công cụ đọc JSON được tổ chức cho phép, kiểm tra fields uid, panels, targets, datasource, templating, transformations, links và fieldConfig.

Không chạy script ngoài hoặc cài plugin chưa được duyệt chỉ để đọc dashboard JSON.

### 25.6. Nhiệm vụ 5 — Import lab có kiểm soát

1. Tạo folder lab.
2. Xác minh UID ứng viên không trùng dashboard khác.
3. Chọn đúng datasource UIDs.
4. Import bằng workflow phù hợp.
5. Ghi warnings về plugin/query/schema.
6. Lưu source revision và dashboard UID mới được đăng ký.

Nếu có collision, không overwrite dashboard của người khác.

### 25.7. Nhiệm vụ 6 — Map metric names

Ví dụ thay query từ metric ứng viên không tồn tại sang counter đã xác minh:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

Kiểm tra semantics request direction, grouping và units trước khi đánh dấu PASS.

### 25.8. Nhiệm vụ 7 — Kiểm tra error ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

Kiểm tra denominator không bằng zero và numerator missing series được xử lý rõ. So dữ liệu với Explore ở cùng time range.

### 25.9. Nhiệm vụ 8 — Kiểm tra p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="lab"
    }[5m])
  )
)
~~~

Kiểm tra duration unit, bucket compatibility, labels và kết quả. Nếu metric chưa có, ghi BLOCKED, không chèn một số giả vào panel.

### 25.10. Nhiệm vụ 9 — Variables và links

Thử:

- service=checkout;
- environment=lab;
- region một giá trị và nhiều giá trị;
- time range 15 phút và 24 giờ;
- link metrics → Loki;
- link metrics/logs → Tempo nếu có trace ID;
- Viewer permission.

Ghi field mapping giữa service labels ở từng datasource.

### 25.11. Nhiệm vụ 10 — Performance benchmark

Đo query duration/series trong Query Inspector, đổi time range/refresh, thử All nếu được phép. Nếu dashboard trở nên nặng, sửa selector, aggregation hoặc số panels trước khi nghiệm thu.

### 25.12. Nhiệm vụ 11 — Bảng nghiệm thu

| Test | Kết quả | Bằng chứng |
|---|---|---|
| Query RPS đúng | PASS/FAIL | PromQL + sample/labels |
| Error ratio đúng | PASS/FAIL | Tử/mẫu cùng scope |
| p95 đúng | PASS/BLOCKED | Histogram hiện hữu |
| Variables | PASS/FAIL | Query Inspector |
| Loki/Tempo links | PASS/BLOCKED | Target query/context |
| Query cost | PASS/FAIL | Duration/series count |
| UID/permissions | PASS/FAIL | Viewer test |
| Provenance/license | PASS/BLOCKED | Source/revision |
| Rollback | PASS/FAIL | JSON/Git revision |

### 25.13. Nhiệm vụ 12 — Quyết định

Viết báo cáo gồm:

- Ứng viên được chọn hoặc quyết định tự thiết kế;
- Điểm và Hard gates;
- Metric/label mapping đã sửa;
- Các panel bị loại/bổ sung;
- Grafana/plugin/backend versions đã thử;
- Rủi ro còn lại;
- Owner, UID, source revision;
- Kế hoạch promote và rollback.

## 26. Case study: dashboard database hiển thị “0 connections” sai

### 26.1. Hiện tượng

Một dashboard cộng đồng theo dõi PostgreSQL được import. Panel “Current connections” hiển thị 0 ở production. Người trực hiểu rằng database không có kết nối, trong khi ứng dụng vẫn xử lý traffic.

### 26.2. Những khả năng cần phân biệt

- Metric name của dashboard khác tên exporter thực.
- Query filter database label không tồn tại.
- Datasource UID trỏ nhầm cluster.
- Exporter target đã down.
- Người xem không có quyền truy vấn tenant.
- Query dùng default variable value không khớp.
- Panel áp dụng transformation zero-fill lên No data.
- Database role/replica khác phạm vi panel.
- Query dùng recording rule chưa deploy.

### 26.3. Cách điều tra

1. Mở Query Inspector để xem PromQL và datasource thực.
2. Chạy query gốc trong Explore.
3. Kiểm tra metric names và labels.
4. Kiểm tra up/last sample freshness.
5. Kiểm tra variable interpolation.
6. Xác minh backend/tenant/cluster.
7. Mở kết quả trước transformation.
8. So metric database server với app pool metrics nếu có.
9. Sửa mapping và unit.
10. Kiểm chứng bằng dữ liệu độc lập.

### 26.4. Sửa đúng

Nếu metric thực không có trong exporter, dashboard phải báo thiếu prerequisite hoặc cần bổ sung telemetry. Nếu chỉ sai label, sửa selector, không zero-fill. Nếu metric tồn tại nhưng datasource sai, sửa UID mapping và test quyền.

### 26.5. Bài học

Một panel “0” có thể đáng lo hơn panel trống nếu nó che mất thiếu telemetry. Dashboard cộng đồng phải được nghiệm thu theo metric schema và No data behavior, không chỉ theo màu biểu đồ.

## 27. Troubleshooting khi một dashboard mẫu “không chạy”

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| Dashboard import được nhưng mọi panel No data | Datasource/metric names | Inventory và query Explore |
| Chỉ một số panels No data | Metrics/exporter/recording rules riêng | Ghi prerequisites thiếu |
| Plugin not found | Panel plugin ID/version | Review policy, chọn built-in alternative |
| Variables dropdown rỗng | Label query/metric/permissions | Sửa label mapping |
| Query parse error | PromQL/LogQL/version | Test trong Explore, kiểm tra syntax |
| p95 trả trống | Histogram bucket/le/schema | Xem metric type, grouping |
| Error ratio quá cao | Numerator/denominator khác scope | Đồng nhất labels/filters |
| CPU > 100% không mong đợi | Cores busy bị format percent | Review semantics/unit |
| Dashboard chậm | Series/cardinality, regex, refresh | Query Inspector/benchmark |
| Viewer không xem được | Folder/datasource RBAC | Kiểm tra permission |
| Link mở dashboard tác giả | Hardcoded URL | Thay link đích nội bộ |
| Data link mất service filter | Variable/label names khác | Sửa mapping và thử |
| Tempo link No data | Trace ID/retention/tenant | Kiểm tra trace backend |
| Reload làm mất chỉnh sửa | File provisioning ghi đè UI | Sửa source of truth |
| Import báo UID exists | UID collision | Kiểm tra ownership, không overwrite |
| Sau upgrade panel khác kết quả | Plugin/schema/transform thay đổi | Regression so với bản đã test |
| Dashboard có dữ liệu cũ | Query/panel Last not null | Kiểm tra freshness/staleness |
| Nhiều duplicates | Pipeline sinh UID mới | Pin UID và dọn theo policy |

## 28. Bài tập tự đánh giá

### Bài tập A — Chọn theo nhu cầu

Một dashboard “Kubernetes Cluster Overview” hiển thị 50 panels về node health; dashboard “Checkout RED” có 8 panels về RPS/errors/p95. On-call cần điều tra checkout 5xx. Chọn dashboard nào làm điểm khởi đầu và vì sao?

### Bài tập B — Metric type

Một panel dùng rate(memory_usage_bytes[5m]) để hiện “Memory used now”. Giải thích vì sao có thể sai và nêu cách chọn query phù hợp với gauge.

### Bài tập C — Error ratio

Dashboard dùng sum(rate(errors_total[5m])) / sum(rate(requests_total[5m])) và đặt title “By service”. Vì sao thiếu grouping? Viết công thức giữ service và nêu điều kiện numerator/denominator.

### Bài tập D — Label mismatch

Mẫu query dùng application và uri, telemetry thực dùng service và route. Cần sửa những chỗ nào ngoài PromQL target, ví dụ variables, legends, links và transformations?

### Bài tập E — Version compatibility

Mẫu có một panel plugin không được cài. Nêu các bước xác định plugin ID, version requirement, policy phê duyệt và khả năng thay bằng Time series/Table built-in.

### Bài tập F — Recording rule

Dashboard gọi metric service:http_5xx:rate5m, nhưng Prometheus không có metric này. Có thể kết luận traffic không có lỗi không? Cần điều tra những gì?

### Bài tập G — Cardinality

Dashboard giữ labels service, route, pod, status_code, region và hiển thị 15.000 series. Hãy đề xuất scope/grouping để overview gọn hơn nhưng vẫn có drill-down.

### Bài tập H — CPU unit

Một query cộng rate node_cpu_seconds_total theo instance và panel format percent. Với host 8 cores, tại sao kết quả có thể lớn hơn 100%? Đề xuất query CPU busy fraction.

### Bài tập I — Histogram

Dashboard tính avg(p95 từng pod) để hiển thị p95 toàn service. Vì sao sai? Cách dùng classic histogram buckets đúng là gì?

### Bài tập J — No data

Database exporter down nhưng panel zero-fill hiển thị 0 connections và màu xanh. Nêu hậu quả và cách hiển thị Unknown/stale.

### Bài tập K — Bảo mật

Community dashboard chứa data link tới domain ngoài tổ chức và yêu cầu plugin chưa duyệt. Nhóm cần xử lý thế nào trước khi import production?

### Bài tập L — UID collision

Dashboard JSON mẫu có UID trùng dashboard nội bộ đã có. Vì sao không nên import overwrite? Khi nào cần cấp UID mới, khi nào giữ UID cũ?

### Bài tập M — Multi-environment

Lab dùng prom-lab còn prod dùng prom-prod. Dashboard logic giống nhau. Nêu cách quản lý dashboard UID và datasource mapping riêng.

### Bài tập N — Scorecard

Một ứng viên đạt 94/100 nhưng query trả dữ liệu tenant khác và plugin chưa được phê duyệt. Có được nghiệm thu không? Giải thích Hard gates.

### Bài tập O — Nâng cấp

Một dashboard được test trên phiên bản cũ rồi cập nhật Grafana/backend. Nêu tối thiểu sáu test regression cần chạy.

## 29. Checklist nghiệm thu cuối cùng

- [ ] Đã xác định audience, câu hỏi và quyết định vận hành.
- [ ] Có Must-have/Should-have/Nice-to-have rõ ràng.
- [ ] Đã ghi nguồn, maintainer, revision và license.
- [ ] Đã rà soát plugin IDs và chính sách cài đặt.
- [ ] Đã ghi Grafana core và datasource plugin versions thực.
- [ ] Đã ghi backend metrics/logs/traces versions theo stack.
- [ ] Đã xác minh exporters/agents/SDK có trong môi trường.
- [ ] Đã kiểm tra must-have metric names trong Explore.
- [ ] Đã phân biệt counter/gauge/histogram/summary.
- [ ] Đã xác nhận metric units và semantics.
- [ ] Đã kiểm tra service, job, instance, region, route, status labels.
- [ ] Đã sửa variable queries theo schema thật.
- [ ] Counter dùng rate/increase đúng cửa sổ.
- [ ] Error ratio có tử/mẫu cùng scope/grouping.
- [ ] Classic histogram p95 giữ le trước histogram_quantile.
- [ ] Không avg quantiles riêng để tạo percentile tổng.
- [ ] Không coi No data/stale là zero hoặc Healthy.
- [ ] Panel titles, units, legends và thresholds phản ánh đúng query.
- [ ] Datasource UID được map đúng environment/tenant.
- [ ] Loki/Tempo links được test theo service/time/trace ID.
- [ ] Dashboard/data links không trỏ sang host lạ.
- [ ] Plugin bên ngoài được review và phê duyệt.
- [ ] Không có API keys, tokens, PII trong JSON/URLs.
- [ ] Viewer RBAC và datasource permissions được kiểm tra.
- [ ] Query cardinality, latency, sample/series count được đo.
- [ ] Refresh interval và default time range hợp lý.
- [ ] Multi-value/All được test trong Query Inspector.
- [ ] Transformations không làm rơi key/ghép sai dữ liệu.
- [ ] Dashboard UID không ghi đè object khác.
- [ ] Có source of truth, owner, changelog và local diff.
- [ ] Có kế hoạch cập nhật upstream và rollback.
- [ ] Đã chạy lab smoke tests với dữ liệu đại diện.
- [ ] Hard gates đều PASS trước khi promote.
- [ ] Quyết định Accept/Adapt/Reject có bằng chứng.

## 30. Ghi nhớ

**Dashboard cộng đồng là một bản thiết kế tham khảo, không phải bằng chứng đã tương thích.** Ba câu hỏi phải được trả lời độc lập là: (1) Nó phục vụ đúng nhu cầu vận hành nào? (2) Những metric, labels, exporter và recording rules mà nó yêu cầu có thực sự hiện diện với semantics đúng? (3) Grafana, datasource plugins và backends hiện tại có hỗ trợ các panels, queries và links đó không?

Trước khi sử dụng, hãy đọc JSON, đối chiếu metric schema, kiểm tra phiên bản và plugins, đánh giá nguồn gốc/giấy phép/bảo mật, đo chi phí query và thử end-to-end trong lab. Sau khi thích nghi, bảo toàn UID nội bộ cho cùng dashboard logic, ghi source revision và chủ sở hữu, kiểm thử variables/time/permissions/No data và triển khai có rollback. **Giá trị của dashboard không nằm ở số panel hay ảnh preview, mà ở độ chính xác của câu trả lời và khả năng hỗ trợ hành động khi hệ thống gặp sự cố.**
