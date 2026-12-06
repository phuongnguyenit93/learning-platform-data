# Mô hình tin cậy của Prometheus và phạm vi người có thể truy vấn dữ liệu

## 1. Tình huống mở đầu: dashboard chỉ hiển thị một service, người xem có đọc được service khác?

Một hệ thống có Prometheus thu thập số liệu từ ba nhóm sản phẩm:

~~~text
Prometheus prod
├─ team="payments"   → thanh toán, doanh thu, thanh toán thất bại
├─ team="identity"   → xác thực, đăng nhập, tài khoản
└─ team="platform"   → node, container, Kubernetes
~~~

Nhóm payments nhận một Grafana dashboard chỉ vẽ:

~~~promql
sum(rate(http_requests_total{team="payments"}[5m]))
~~~

Người quản trị giới hạn quyền xem dashboard đó và nghĩ rằng nhóm payments **không thể đọc** các số liệu thuộc identity. Nhưng nếu người dùng vẫn có quyền gọi cùng **Grafana data source** hoặc gọi trực tiếp **Prometheus HTTP API**, một câu truy vấn khác có thể trả:

~~~promql
http_requests_total{team="identity"}
~~~

Vấn đề ở đây không phải PromQL chạy sai. Đó là việc đã nhầm:

- **Dashboard access:** ai được mở một trang, panel hoặc dashboard?
- **Query access:** ai được gửi PromQL bất kỳ đến datasource/TSDB?
- **Data authorization:** backend có thực sự chỉ cho một principal đọc tập time series được phép?

**Kết luận sớm:** Prometheus server theo mô hình cơ bản **không phải một kho dữ liệu đa tenant có RBAC theo từng time series**. Tài liệu *Security model* của Prometheus giả định người truy cập HTTP endpoint có thể xem **toàn bộ time series của database** và nhiều thông tin vận hành/debug. Phân vùng bằng tên dashboard, nhãn `team` hay bộ lọc PromQL thông thường **không tự tạo ranh giới bảo mật**.

Bài thuộc chương **Bảo mật**, module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi module bao gồm time series, scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Bài này tập trung xuyên suốt vào **trust boundaries** và câu hỏi: **ai có thể đọc dữ liệu nào, bằng đường nào, và ai có thể thay đổi nguồn dữ liệu hoặc hành vi Prometheus?**

### Kết quả học tập

Sau bài, bạn có thể:

1. Giải thích mô hình tin cậy chính thức của Prometheus và phân biệt **được truy vấn** với **được sửa cấu hình**.
2. Liệt kê những dữ liệu có thể lộ qua `/api/v1/query`, `/api/v1/query_range`, `/api/v1/series`, `/api/v1/labels`, metadata/status APIs và giao diện.
3. Phân biệt authentication (AuthN), authorization (AuthZ), transport encryption, network isolation và query/data isolation.
4. Xác định vì sao **Grafana dashboard permissions** không tương đương **Prometheus datasource permissions**.
5. Hiểu Basic Auth/TLS trực tiếp của Prometheus cấp **truy cập toàn web server**, không cung cấp per-series ACL.
6. Thiết kế boundary cho nhiều teams/tenants: instance/data source riêng, gateway kiểm soát query hoặc backend có multi-tenancy được chứng thực.
7. Phân tích mức tin cậy của scrape targets, service discovery, relabeling, `honor_labels`, Pushgateway và remote write.
8. Khóa hoặc cô lập lifecycle/admin/ingest endpoints, tránh hiểu nhầm “API đọc” là vô hại về tài nguyên.
9. Tổ chức secret management, TLS, RBAC và NetworkPolicy trong Kubernetes.
10. Thực hành lab **chỉ đọc và không tiết lộ bí mật** để kiểm chứng quyền truy vấn; xây runbook, checklist và tiêu chí nghiệm thu.

## 2. Giả định nền tảng của mô hình tin cậy

### 2.1. Prometheus là hệ thống quan sát, không phải kho bí mật

Theo [Prometheus — Security model](https://prometheus.io/docs/operating/security/), cách triển khai và các thành phần có những giả định rõ:

- Người không tin cậy có thể truy cập HTTP endpoint/logs **được xem là có thể đọc toàn bộ time series và thông tin vận hành/debug** do endpoint cung cấp.
- Chỉ **người quản trị đáng tin** được quyền thay đổi command line, configuration, rules, runtime và môi trường của Prometheus.
- Người vận hành exporter/scrape target **có thể không đáng tin**; hệ thống phải giới hạn khả năng nguồn dữ liệu mạo danh target khác.
- Service discovery và relabeling có thể mở rộng quyền tác động tới target selection cho ai kiểm soát discovery metadata.
- Các thành phần HTTP Prometheus/exporter/Alertmanager **không nên được đặt công khai trên Internet** khi chưa thiết kế và triển khai bảo vệ thích hợp.
- Dữ liệu metric và service discovery metadata **không được Prometheus coi là bí mật theo mặc định**.
- Quá nhiều series hoặc truy vấn tốn tài nguyên có thể làm cạn CPU/RAM/disk và gây mất khả dụng.

Đây là **giả định thiết kế**, không phải lời bảo đảm rằng mọi truy cập không xác thực đều an toàn. Nếu dữ liệu của bạn cần bảo mật, bạn phải áp dụng **các lớp kiểm soát bên ngoài hoặc tách biệt dữ liệu trước khi người không được phép có thể truy vấn**.

### 2.2. Ba lớp cần phân biệt

| Lớp | Câu hỏi | Ví dụ cơ chế |
| --- | --- | --- |
| **Authentication** | Request đến từ ai/công cụ nào? | mTLS identity, OIDC proxy, Basic Auth, workload identity |
| **Authorization** | Identity đó được làm gì và xem tập dữ liệu nào? | Gateway RBAC, datasource permission, tenant-aware backend, isolated instance |
| **Encryption** | Dữ liệu và credentials có được bảo vệ trên đường truyền? | HTTPS/TLS, mTLS |

Một Prometheus dùng HTTPS và Basic Auth có thể xác thực người dùng và bảo vệ vận chuyển. Nhưng nó **không tự biết** người thuộc team payments chỉ được query `{team="payments"}`; yêu cầu giới hạn theo series phải được thực thi **tại boundary cho phép query**, thường bằng kiến trúc dữ liệu/authorization chuyên dụng.

### 2.3. Bốn nhóm principal

| Principal | Phạm vi truy cập mong muốn | Nguy cơ nếu cấp quá rộng |
| --- | --- | --- |
| Người xem dashboard | Chỉ dashboards/data được phép theo policy | Query được toàn TSDB nếu datasource rộng |
| Grafana/service account truy vấn | Query đúng datasources/tenants | Một token bị lộ mở quyền đọc dữ liệu tập trung |
| Prometheus scrape client | Chỉ được lấy endpoint `/metrics` cần thiết | Dùng cùng token mạnh truy cập nhầm hệ thống khác |
| Platform/Prometheus administrator | Sửa config, rules, endpoints và storage có kiểm soát | Có thể đổi scrape targets, labels, dữ liệu, endpoints; blast radius lớn |

Một **exporter** và một **service discovery controller** có thể không trực tiếp là query user nhưng vẫn quyết định Prometheus ghi **dữ liệu gì** vào TSDB. Đây là trust boundary của **integrity** chứ không chỉ confidentiality.

### 2.4. Sơ đồ trust boundaries

~~~mermaid
flowchart LR
    APPS["Services / exporters"] -->|"scrape HTTPS + auth"| P["Prometheus TSDB"]
    SD["Service discovery / labels"] -->|"target metadata"| P
    ADM["Trusted operators / GitOps"] -->|"config + rules + flags"| P
    P -->|"query HTTP API"| GATE["Authenticated query gateway"]
    GATE -->|"policy checks"| GF["Grafana / authorized clients"]
    P -->|"remote write / federation"| REM["External backend / upstream"]
    P -->|"alerts"| AM["Alertmanager"]
    U["Other users"] -. "DENY direct access" .-> P
~~~

Sơ đồ chỉ mô tả **một kiến trúc có thể chọn**. Một gateway không tự trở thành per-series authorization chỉ vì nó đặt trước Prometheus; gateway phải **thực thi chính sách trên mọi đường đọc**, còn cách đảm bảo điều đó cần được thiết kế và kiểm thử.

## 3. Ai có thể truy vấn toàn bộ dữ liệu? Phạm vi theo HTTP API

### 3.1. Query API là quyền đọc dữ liệu thực, không chỉ giao diện

Prometheus có các endpoint biểu thức:

~~~http
GET /api/v1/query?query=up
GET /api/v1/query_range?query=up&start=...&end=...&step=...
~~~

Theo [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/), `query` thực thi instant query và `query_range` đánh giá biểu thức qua một khoảng thời gian. Nếu principal được phép gọi query endpoint của một Prometheus mà **không có dữ liệu được tách biệt hoặc bộ lọc bảo mật đúng**, principal có thể thay selector:

~~~promql
# Chỉ team A (theo ý người làm dashboard):
sum(rate(http_requests_total{team="a"}[5m]))

# Bỏ giới hạn:
sum(rate(http_requests_total[5m]))

# Xem riêng team khác:
http_requests_total{team="b"}
~~~

Không nên xem `team="a"` trong query của một panel là ACL. Đó chỉ là **một biểu thức mà người dùng đã gửi**.

### 3.2. Metadata và series discovery cũng là quyền đọc nhạy cảm

Ngoài sample values, API cung cấp các cách xem tên và labels:

~~~http
GET /api/v1/labels
GET /api/v1/label/__name__/values
GET /api/v1/series?match[]=up
GET /api/v1/metadata
~~~

Khi được truy cập trên một instance chưa chia data boundary, chúng có thể tiết lộ **hệ thống nào được giám sát**, các label như `job`, `instance`, `namespace`, `pod`, `cluster`, `team` và những metric families hiện diện. Dù metric values không chứa PII, tên label values có thể lộ topology/môi trường/nội bộ. Kiểm tra định dạng tham số theo version; ví dụ `match[]` có thể lặp và nên URL-encode.

### 3.3. Trạng thái và cấu hình

Các API khác:

~~~text
/api/v1/status/config
/api/v1/status/flags
/api/v1/targets
/api/v1/rules
/api/v1/alerts
/metrics
~~~

Chúng có thể hiển thị trạng thái cấu hình, targets, labels, errors, runtime flags hoặc alert annotations. Prometheus có cơ chế tránh công khai những **trường cấu hình được đánh dấu là secret** ở một số bề mặt, nhưng không được suy rằng **mọi trường khác đều được bảo mật**. Đừng đưa mật khẩu, token hoặc email vào label values, metric HELP, tên target, annotations hoặc các trường không được định nghĩa là secret.

### 3.4. Truy vấn có thể chỉ trả một phần lịch sử do retention

Người dùng có quyền query một Prometheus có thể truy vấn **tất cả series mà engine hiện truy cập được**, không có nghĩa engine có dữ liệu từ trước khi nó bắt đầu scrape. Phạm vi vật lý còn phụ thuộc:

- TSDB retention và các samples đã ingest.
- Service discovery, scrape/relabeling và recording rules.
- Remote read/query integration hoặc backend mà Prometheus được cấu hình dùng.
- Federated samples đã được đưa vào aggregator.
- Policy/network/tenant boundaries nếu truy cập qua một query gateway/backend bảo vệ.

**Phạm vi dữ liệu** không được nhầm với **phạm vi thời gian**. Query thất bại vì dữ liệu quá cũ không chứng minh query authorization đúng.

### 3.5. Read-only không đồng nghĩa rẻ hoặc không gây hại

Một query dù không ghi dữ liệu có thể tải vào RAM rất nhiều series và samples, gây áp lực CPU/IO/query queue:

~~~promql
count({__name__=~".+"})
~~~

Biểu thức chỉ để minh họa **scope rộng**, **không chạy trên production** để thử tải. Rất nhiều series hoặc query range bước nhỏ có thể vượt tài nguyên. Chỉ cấp read access cho identities đáng tin phù hợp, đặt budgets và theo dõi resource usage.

### 3.6. Bảng quyền theo endpoint

| HTTP route | Dữ liệu/khả năng | Nhóm quyền nên cấp |
| --- | --- | --- |
| `/api/v1/query` | PromQL instant toàn queryable dataset | Người/ứng dụng được ủy quyền xem dataset |
| `/api/v1/query_range` | PromQL lịch sử, có thể tốn tài nguyên | Như trên, kèm cost/rate controls |
| `/api/v1/labels`, `/series`, `/metadata` | Liệt kê metrics/topology | Cùng data boundary, không coi metadata là công khai |
| `/api/v1/status/*`, `/targets`, `/rules` | Vận hành, cấu hình/labels/trạng thái | Role vận hành hoặc policy có review |
| `/metrics` | Self-metrics của Prometheus | Monitoring components đúng quyền |
| `/federate` | Expose selected series cho upstream | Chỉ trusted aggregators |
| `/api/v1/write` | Remote write receiver khi bật | Trusted senders với ingest policy |
| `/api/v1/admin/tsdb/*` | Các thao tác admin TSDB khi bật | Chỉ admin đã xác thực/kiểm soát chặt |
| `/-/reload`, `/-/quit` | Reload/stop khi lifecycle bật | Chỉ automation/admin đặc biệt |

Đây là **ma trận chính sách đề xuất**. Prometheus Basic Auth trực tiếp **không** cung cấp ma trận phân quyền chi tiết này; để triển khai, cần policy tại gateway/backend/network và xác minh mọi đường đi thực tế.

## 4. Vì sao dashboard permission không phải data authorization?

### 4.1. “Viewer chỉ thấy dashboard A” là một giả định nguy hiểm

Trong Grafana, quyền xem dashboard/folder điều khiển **dashboard UI resources**. Một data source có endpoint Prometheus chứa nhiều teams là đối tượng khác. Nếu principal có thể thực hiện PromQL tùy ý trên datasource, việc dashboard mặc định thêm `{team="a"}` không ngăn họ đặt `{team="b"}`.

Tài liệu [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) mô tả data source query permissions, với các tính năng nâng cao tùy Grafana edition/Cloud. Theo mặc định thường gặp, người dùng trong cùng tổ chức có thể query datasources thuộc tổ chức; không được coi folder/dashboard restrictions là ranh giới data access.

### 4.2. Grafana datasource dùng service account có quyền gì?

~~~text
User → Grafana session → Grafana query service
                         → Prometheus datasource credential
                         → Prometheus /api/v1/query
~~~

Nếu Grafana giữ **một credential toàn quyền đọc Prometheus**, và backend không có per-tenant filtering, principal nào được quyền query datasource đó có thể lấy dữ liệu theo scope của credential. Việc credential **không hiện trong trình duyệt** không giải quyết authorization: Grafana server thay mặt user gửi request.

### 4.3. Phân quyền datasource phụ thuộc edition và cấu hình

Grafana có các cấp quyền và tính năng quản lý datasource; một số chức năng **data source permissions** hoặc **label-based access control (LBAC)** được cung cấp trên Enterprise/Cloud và tùy datasource/config/version. Không giả định một Grafana OSS installation mặc định có đầy đủ per-tenant LBAC hay mọi query đường vòng đều được lọc.

Nếu dùng LBAC hoặc datasource policy, hãy chứng minh nó được thực thi **tại mọi query path** được phép, không chỉ dashboard. Hơn nữa, người dùng không được phép phải **không thể** gọi trực tiếp Prometheus để bỏ qua Grafana.

### 4.4. Bốn cách phân vùng thực tế

| Kiến trúc | Boundary | Khi nào cân nhắc | Giới hạn |
| --- | --- | --- | --- |
| **Prometheus riêng theo trust domain** | Tách TSDB + network/auth | Teams có ranh giới bảo mật mạnh, ít shared query | Tăng số instances/quản trị |
| **Query gateway AuthN/AuthZ** | Policy trước Prometheus | Muốn một điểm cấp quyền query | Chỉ an toàn khi policy cover mọi endpoint/query, không bypass trực tiếp |
| **Multi-tenant metrics backend** | Tenant isolation tại backend/query API | Nhiều teams/clusters, yêu cầu per-tenant query | Phụ thuộc product/version/config, ingest identity và auth header |
| **Grafana permission/LBAC** | Datasource policy theo edition | Kiểm soát người dùng truy vấn qua Grafana | Không tự chặn đường direct Prometheus/API khác |

**Một nguyên tắc:** boundary phải nằm tại **nơi principal không thể vượt qua bằng cách đổi PromQL, đổi URL, gọi API metadata hoặc dùng credential shared**.

### 4.5. Đừng dùng nhãn `team` hoặc `tenant` làm password

~~~text
payments_requests_total{team="payments",tenant="customer-a"} 15000
~~~

Nhãn này mô tả dữ liệu, không xác thực ai gửi query. Tương tự, việc exporter tự khai `tenant="customer-a"` không chứng minh người vận hành exporter thuộc customer-a. Nếu backend yêu cầu tenant identity, nó cần được áp từ **nguồn đáng tin** theo chính sách, không lấy nguyên label do exporter không tin cậy phát ra.

## 5. Tin cậy của dữ liệu đi vào: exporter, discovery và nhãn

### 5.1. Một exporter có thể gây sai dữ liệu dù không truy cập query API

Giả sử một service thuộc nhóm thực tập tự xuất:

~~~text
service_requests_total{team="payments",environment="prod",status="200"} 500000
~~~

Nếu Prometheus không có policy namespace/label ownership, người vận hành exporter có thể khiến TSDB chứa số liệu **trông giống** production payments, dù đó là workload thử nghiệm. Nguy cơ:

- Dashboard cộng sai traffic/error rate.
- Recording rules ghi sai KPI.
- Alerting rules routing sai team/severity.
- Một bên tạo vô số labels gây cardinality explosion hoặc fake business metric.

Đây là vấn đề **integrity**. Người đọc được toàn bộ TSDB là vấn đề **confidentiality**; cả hai cần thiết kế.

### 5.2. Quy tắc xử lý label collision của scrape

Prometheus gắn target labels như `job`, `instance` và labels do service discovery/relabeling sinh ra. Một exporter có thể tự đưa label cùng tên vào sample. Mặc định `honor_labels: false` trên phần lớn scrape jobs giúp **target labels được ưu tiên**; sample labels trùng có thể được chuyển thành `exported_job`/`exported_instance`.

Ví dụ:

~~~text
Target labels (trusted):
  job="sandbox-app"
  instance="sandbox:8000"
  environment="staging"

Exporter output (untrusted):
  demo_requests_total{job="payments-prod",
                      instance="checkout-prod:8000",
                      environment="prod"} 100
~~~

Với `honor_labels: false`, Prometheus ưu tiên nhãn target:

~~~text
demo_requests_total{
  job="sandbox-app",
  instance="sandbox:8000",
  environment="staging",
  exported_job="payments-prod",
  exported_instance="checkout-prod:8000",
  exported_environment="prod"
} 100
~~~

Với `honor_labels: true`, những labels do exporter xuất có thể **thắng** khi trùng với target labels, làm mất bảo vệ mặc định ấy. Tài liệu *Security model* cảnh báo việc bật `honor_labels` hoặc dùng một số relabeling setups có thể cho target mạo danh target khác.

### 5.3. Vì sao federation thường dùng `honor_labels: true` nhưng phải có trust?

Trong federation, upstream Prometheus nhận samples từ **Prometheus nguồn**, nơi `job`/`instance` đã là danh tính của workload được scrape. Ở đây `honor_labels: true` có ích để giữ nguồn gốc dữ liệu; nhưng:

- Chỉ federate từ **nguồn được quản trị và tin cậy**.
- Gắn `cluster`/`source` ổn định trước khi tổng hợp.
- Không cho một Prometheus không được quản trị tự khẳng định nó là production cluster.
- Tránh HA double-count và không coi nhãn `replica` là phép dedup.

**Không có quy tắc** “bật honor_labels trên tất cả scrape jobs vì federation cần nó”. Một exporter ứng dụng không đáng tin và một Prometheus federation source tin cậy là **hai trust levels khác nhau**.

### 5.4. Service discovery là một control input

Trong Kubernetes, cloud service discovery hoặc file SD, người sửa metadata có thể ảnh hưởng targets Prometheus scrape. Nếu scrape config sử dụng relabeling để lấy `__meta_kubernetes_pod_label_team` thành `team` hoặc hash role vào labels, quyền sửa labels của Pod có thể trở thành quyền tác động đến dữ liệu được hiển thị:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_team]
    target_label: team
    action: replace
~~~

Đây là ví dụ đơn giản; **không có xác thực ownership** đối với Pod label `team`. Nếu team có quyền tự thay labels Pods, họ có thể khai `team="security"`, trừ khi có admission policy/namespace labels từ nguồn đáng tin. Với label dùng để phân quyền, phải phân biệt metadata ai có thể sửa và chỉ dựa nguồn **không thể bị người ngoài trust domain tự thay đổi**.

### 5.5. Relabeling không phải firewall tin cậy mặc định

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'private_.*'
    action: drop
~~~

Lọc metric names có thể giảm những samples được ingest, nhưng:

- Regex chỉ match tên, không đánh giá nội dung nhạy cảm trong labels/HELP/text.
- Exporter vẫn truyền metric trong HTTP body trước khi metric relabel lọc.
- Một metric family mới không khớp regex có thể lọt vào.
- Người có quyền sửa scrape config có thể bỏ/đổi rule.
- Những samples đã ingest trước đó còn trong TSDB theo retention/backup/remote write.

Nếu dữ liệu tuyệt đối không được xuất khỏi workload/trust domain, **chặn từ instrumentation, exporter và network boundary** tốt hơn dựa duy nhất vào post-scrape filtering.

### 5.6. Pushgateway là một boundary ghi dữ liệu

Prometheus Pushgateway cho phép clients gửi, sửa hoặc xóa metric groups thông qua HTTP API của Pushgateway. Nếu client không đáng tin truy cập được gateway, họ có thể tạo metrics với tên/labels do họ chọn. Khi Prometheus scrape gateway (thường với `honor_labels: true` để giữ nhãn pushed metrics), các samples đó có thể đi vào TSDB như dữ liệu logic từ các jobs khác.

Do đó:

- Không mở Pushgateway public.
- Có AuthN/network policy/rate limits và quy tắc job grouping.
- Không dùng nó làm “metrics ingestion API cho mọi tenant” không kiểm soát.
- Giám sát stale metrics và cách xóa groups.

Prometheus server thường **pull scrape**; Pushgateway không tự thay thế thiết kế bảo mật của remote-write receiver.

### 5.7. Blackbox/multi-target exporters có nguy cơ phát sinh request

Các exporter nhận `target`/module qua URL parameter (ví dụ Blackbox Exporter) có thể **gửi network requests đến địa chỉ do caller chỉ định**. Nếu endpoint exporter không được bảo vệ, một caller có thể làm exporter dò các dịch vụ nội bộ qua network mà nó được phép truy cập, hoặc gây chi phí/tiết lộ metadata. Tài liệu Security model cảnh báo khả năng lạm dụng exporter có cấu hình xác thực để truy cập đích không mong muốn.

Các biện pháp:

- Chỉ Prometheus scrape client và operators được phép gọi exporter probe.
- Allowlist destination network/ranges và outbound egress controls.
- Không để tài khoản query dashboard có thể tùy ý thay đổi exporter probe targets.
- Tách credentials của exporter theo nhóm mục tiêu; không tái sử dụng token mạnh chung.

Đừng cho rằng `/probe` là read-only vô hại chỉ vì nó trả metrics.

## 6. Phạm vi truy vấn cần đặt ở đâu? Kiến trúc phân vùng dữ liệu

### 6.1. Tách dataset trước khi tách query permissions

Một triển khai đơn giản và an toàn hơn cho hai trust domains:

~~~mermaid
flowchart TB
    PA["Team A exporters"] --> A["Prometheus A / TSDB A"]
    PB["Team B exporters"] --> B["Prometheus B / TSDB B"]
    UA["Team A users"] --> GA["Gateway/Data source A"]
    UB["Team B users"] --> GB["Gateway/Data source B"]
    GA --> A
    GB --> B
    AD["Authorized platform admins"] --> A
    AD --> B
~~~

Người của team A **không được network access/query credentials** tới B, kể cả khi tự nhập URL. Tách TSDB còn giảm nguy cơ nhãn từ tenant A bị đọc cùng dataset B. Chi phí là nhiều process/storage, chia sẻ global dashboard cần thiết kế policy riêng.

### 6.2. Muốn chia sẻ số liệu tổng hợp giữa teams

Ví dụ ban điều hành chỉ được xem:

~~~text
service:error_ratio5m{environment="prod"} 0.012
~~~

không được xem từng request/route/tenant detail. Một phương án:

1. Mỗi Prometheus source giữ raw metrics trong trust domain.
2. Nguồn tạo recording metrics đã **ẩn/tháo các nhãn không được phép**.
3. Một aggregator chuyên dụng chỉ thu nhận **allowlist recorded metrics**.
4. Người dùng business chỉ có access tới aggregator có **dataset tách biệt**.
5. Kiểm chứng aggregation không làm lộ details qua group-by có kích thước quá nhỏ hoặc identity nhạy cảm.

Federation `match[]` có thể chọn recorded metrics; nhưng nếu aggregator cũng federate toàn bộ raw series, isolation không còn. Ngay cả recorded metrics **cũng có thể nhạy cảm** (số lượng user, doanh thu, traffic) nên vẫn cần classification.

### 6.3. Một query gateway có đủ không?

Một gateway có thể:

- Xác thực OIDC/service accounts.
- Quyết định identity nào được gọi route nào.
- Rate-limit, timeout, audit theo principal.
- Áp policy về tenant/cluster/data scope.
- Tách network: chỉ gateway mới gọi được Prometheus.

Nhưng **không đủ** nếu:

- Prometheus backend vẫn có direct Service/NodePort/port-forward không kiểm soát.
- Gateway chỉ chặn `/api/v1/query` nhưng bỏ sót `/api/v1/query_range`, `/series`, `/labels`, `/federate` hoặc đường API khác.
- Gateway “nối thêm chuỗi `{team="a"}`” vào PromQL theo kiểu dễ bypass với `or`, label matching, subquery hoặc modifier.
- Gateway có credential tới backend nhiều tenants và người dùng có thể gửi URL tùy ý sang backend.
- API status/metadata hoặc alerts expose thông tin mà policy không bao phủ.

Muốn enforce label-scoped authorization trên ngôn ngữ truy vấn, phải **parse/đánh giá AST hoặc dựa hệ thống query backend có enforcement được thiết kế/kiểm thử**, không làm string concatenation ngây thơ. Một hướng còn chắc hơn là tách dữ liệu theo trust domains trước khi đến query engine.

### 6.4. Multi-tenant backends cần kiểm chứng tenant identity

Các backend tương thích Prometheus như Mimir, Cortex, Thanos hoặc dịch vụ managed **có mức hỗ trợ multi-tenancy/dedup khác nhau** theo sản phẩm và phiên bản. Nếu dựa multi-tenancy:

- Dùng document chính thức của **backend thực được chọn**.
- Xác thực tenant identity tại gateway/ingest boundary.
- Không để client tự đặt tenant header tùy ý từ Internet.
- Tách quyền **read**, **write**, **delete/admin** theo policy.
- Kiểm tra metadata, labels, exemplars, histograms, rulers/recordings và audit trên đường query.
- Kiểm tra khả năng một tenant gây noisy-neighbor DoS cho tenant khác.

Đừng kết luận “backend hỗ trợ PromQL” tức có per-tenant access control. Tính tương thích API là **chuyện khác** khả năng authorization.

### 6.5. Không áp data isolation chỉ bằng PromQL recording rules

Một recording rule:

~~~promql
sum by (team) (rate(http_requests_total[5m]))
~~~

có thể phù hợp để công khai tổng số theo team **trên một TSDB riêng đã lọc**, nhưng không hạn chế việc một user truy vấn raw metric từ cùng Prometheus nếu API còn cho phép.

**Quy tắc:** tổng hợp dữ liệu có thể **giảm chi tiết phơi bày** nhưng chỉ trở thành boundary khi người dùng **không thể truy cập raw source khác**.

### 6.6. Vùng tin cậy phải xét cả dữ liệu lịch sử

Nếu tháng trước các metrics chứa `customer_email` đã ingest và hôm nay bạn thêm `metric_relabel_configs` để drop, dữ liệu tháng trước có thể còn trong:

- Local Head/chunks/blocks theo retention.
- Snapshots/backups/offline exports.
- Remote storage và replicas.
- Grafana query caches hoặc alert annotations/logs.

Không nói “đã xóa dữ liệu” chỉ vì dashboards không hiển thị hoặc exporter đã ngừng xuất. Khi xử lý sự cố dữ liệu nhạy cảm, thực hiện **retention/deletion/backup purge** theo quy trình đã phê duyệt ở mọi hệ thống liên quan, với nhật ký thay đổi và đánh giá hậu quả.

## 7. Bảo vệ Prometheus HTTP bằng mạng, TLS và authentication

### 7.1. Các lớp phòng vệ theo thứ tự

Một kiến trúc phòng vệ theo chiều sâu:

~~~text
Identity (human/workload)
    ↓
SSO/OIDC hoặc mTLS + reverse proxy/gateway AuthN/AuthZ
    ↓
Network segmentation + allowlist source/destination
    ↓
Prometheus web TLS/Basic Auth hoặc listener chỉ nội bộ
    ↓
Query/runtime resource limits
    ↓
TSDB (chỉ chứa dữ liệu phù hợp trust domain)
~~~

Không phải hệ thống nào cũng cần đồng thời **cả Basic Auth trực tiếp lẫn OIDC proxy**, nhưng không được coi một lớp là đủ cho mọi rủi ro. Nếu có reverse proxy, bảo đảm clients không vòng qua proxy truy cập Prometheus bằng Pod IP, ClusterIP, NodePort, load balancer khác hoặc một port-forward chưa được kiểm soát.

### 7.2. Giới hạn listener/network exposure

Trong lab local, có thể bind chỉ loopback:

~~~bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
~~~

Điều này giới hạn listener của process trong network namespace hiện tại. Trên Kubernetes Pod, `127.0.0.1` là **loopback của Pod**, không tự có nghĩa chỉ người vận hành từ máy laptop mới truy cập được; xem Pod networking, sidecar và network boundaries thực tế.

Production cần xác định rõ đường:

~~~text
Authorized Grafana/query gateway → Prometheus Service
Authorized Prometheus scrape      → exporter endpoint
Authorized Alertmanager          ← alerts from Prometheus
Unauthorized clients             ↛ mọi endpoint phía trên
~~~

### 7.3. Prometheus hỗ trợ web config riêng

Tài liệu [HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) mô tả tùy chọn:

~~~bash
prometheus --web.config.file=web.yml
~~~

File `web.yml` là cấu hình **web listener**: TLS server config, Basic Auth users (bcrypt hashes), một số HTTP server options. Nó khác `prometheus.yml` nơi cấu hình scrape/rules/remote storage.

Một skeleton **chỉ minh họa**, phải cấp tệp cert/key và hash thật từ secret store trước khi dùng:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
  min_version: TLS12

basic_auth_users:
  analyst: "$2b$12$REPLACE_WITH_BCRYPT_HASH_GENERATED_SECURELY"
~~~

Chuỗi hash ở đây **không phải credential hợp lệ**; không paste nguyên manifest mẫu để triển khai. Không commit mật khẩu thuần, private key hay token vào repo/tài liệu. Với production, thường mount Secrets read-only, đặt file permissions và tự động rotate/renew certificate.

### 7.4. Basic Auth của Prometheus không phải role system

Theo web config schema, `basic_auth_users` ánh xạ username sang bcrypt hash và các users được xác thực có **full access tới web server** theo những endpoints được bật. Không có:

~~~yaml
roles:
  payments:
    allowed_matchers:
      - team=payments
~~~

như một phần native Prometheus Basic Auth. Tạo hai usernames `payments-reader` và `platform-reader` trong cùng `web.yml` **không phân tách** series theo team; chỉ phân biệt danh tính đăng nhập.

Nếu cần phân quyền đọc khác nhau:

- Không cấp cùng web access trực tiếp đến TSDB gộp.
- Dùng query gateway/backend thực hiện authorization phù hợp, hoặc tách Prometheus instances.
- Dùng network controls để khóa đường truy cập bỏ qua gateway.

### 7.5. Basic Auth không đi cùng TLS làm lộ credential trên mạng

HTTP Basic Auth mã hóa phần `username:password` bằng Base64 ở HTTP header, **không mã hóa nội dung bí mật**. Nếu kết nối HTTP không được bảo vệ bằng TLS, thông tin có thể bị đọc trên đường truyền. Do đó:

~~~text
http://prometheus:9090 + Basic Auth  → KHÔNG đủ bảo mật đường truyền
https://prometheus:9090 + Basic Auth → Bảo vệ credential khi TLS đúng
~~~

Đối với HTTPS, kiểm tra certificate chain/hostname/SAN, thời hạn, CA trust, không bật `insecure_skip_verify: true` như cách giải quyết lâu dài. mTLS có thể xác thực client khi cấu hình CA và `client_auth_type: RequireAndVerifyClientCert` tại listener/proxy, nhưng vẫn cần **authorization** cho identity client được xác thực.

### 7.6. HTTPS có thể được terminate tại reverse proxy

Một topology thường dùng:

~~~text
User/Grafana ──HTTPS──> Identity-aware reverse proxy
                              │
                              └──HTTPS/mTLS hoặc private transport──> Prometheus
~~~

Proxy có thể làm SSO, endpoint allowlist, rate limiting và audit. Nếu đường proxy → Prometheus là HTTP, phải có **network boundary đáng tin** và chính sách tổ chức cho internal hop; không gọi nó end-to-end encrypted.

**Tránh cấu hình:** proxy bảo vệ domain `metrics.example` nhưng backend Prometheus còn mở NodePort/LoadBalancer khác cho bất kỳ client nào gọi. Một bypass như vậy làm authorization tại proxy mất tác dụng.

### 7.7. Proxy route policy không thể chỉ whitelist `/graph`

Nếu bạn cho phép `/graph` nhưng chặn `/api/v1/query`, UI có thể không hoạt động; ngược lại, chặn UI nhưng mở `/api/v1/query` thì vẫn có thể đọc metric data. Khi xây allowlist:

- Xác định tất cả API endpoints cần cho UI/Grafana/client.
- Phân biệt query/metadata/status/admin/ingest/remote-read/federation.
- Giới hạn cả GET và POST theo route; không suy POST chỉ là write hay GET chỉ là harmless.
- Kiểm tra path normalization/rewrites và prefixes nếu dùng `--web.external-url`/`--web.route-prefix`.
- Thử bypass ở các entrypoints, không chỉ hostname chính.

Không dùng bộ lọc đường dẫn phỏng đoán để đạt một data scope phức tạp khi không hiểu API của Prometheus version đang vận hành.

### 7.8. Bảng chọn lớp kiểm soát

| Rủi ro | Lớp chính | Không giải quyết chỉ bằng |
| --- | --- | --- |
| Người ngoài Internet gọi query API | Private network, ingress policy, auth proxy | Đổi tên dashboard |
| Trộm Basic Auth trên đường truyền | HTTPS/TLS đúng certificate | Base64 |
| Team A đọc metrics team B trong cùng TSDB | Data isolation/per-tenant query authorization | `{team="a"}` trong panel |
| User gọi admin endpoints | Flag OFF, network/endpoint authorization, admin approval | Một password Basic Auth chung |
| Expensive query làm cạn RAM | Query budgets, rate limits, quotas, capacity | SSO login |
| Exporter khai giả nhãn | Trusted target labels, relabel policy, source governance | Dashboard filter |
| Thông tin nhạy cảm bị ingest | Instrumentation/collection policy, label governance | Chặn label trong Grafana |

## 8. Phân biệt query permission với admin/lifecycle/ingestion capabilities

### 8.1. Các flags có thể thay trust boundary

Các flags liên quan trong [Prometheus command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/):

~~~text
--web.enable-admin-api
--web.enable-lifecycle
--web.enable-remote-write-receiver
--web.enable-otlp-receiver
~~~

Tùy phiên bản, các flags này bật **những HTTP endpoints có chức năng quản trị hoặc nhận dữ liệu**. Trên Prometheus 2.x/3.x phổ biến:

- `--web.enable-admin-api`: bật TSDB administrative endpoints; mặc định thường **false**.
- `--web.enable-lifecycle`: cho phép HTTP reload/quit; mặc định thường **false**.
- `--web.enable-remote-write-receiver`: bật remote write receiver; mặc định thường **false**.
- `--web.enable-otlp-receiver`: bật OTLP receiver ở các phiên bản hỗ trợ; mặc định theo tài liệu hiện hành là **false**.

Kiểm tra `prometheus --help` hoặc `/api/v1/status/flags` trên **đúng binary/version**, không copy flags từ một bài học cũ. Chỉ bật endpoint khi có use case, auth/authorization và network policy tương ứng.

### 8.2. Admin API và nguy cơ thay đổi dữ liệu

Khi admin API được bật, có endpoints cho snapshot/TSDB administrative operations, bao gồm khả năng đánh dấu xóa series theo bộ lọc. Đây là quyền **thay đổi dữ liệu**, không thể xem ngang query read-only.

Tuyệt đối không gửi requests admin từ bài lab hoặc từ một tài khoản chỉ có nhu cầu dashboard. Quản lý hành động quản trị qua approval/change ticket, backup/retention policy và audit trail. Nếu mục tiêu là “cho Grafana query metrics”, bạn **không cần bật admin API**.

### 8.3. Lifecycle reload và quit

~~~text
/-/reload
/-/quit
~~~

Khi lifecycle API được bật, đây không phải những URL “chỉ xem trạng thái”. Một HTTP call có thể làm Prometheus reload cấu hình hoặc dừng tiến trình theo semantics/version. Truy cập từ các web browsers/tools thông thường làm tăng nguy cơ thao tác nhầm hoặc lạm dụng.

Tài liệu Security model cũng nêu các mutating endpoints **không có CSRF protection tích hợp** vì cần tương thích công cụ như curl. Vì thế một reverse proxy phải cân nhắc chặn chúng hoặc yêu cầu riêng AuthN/AuthZ và các biện pháp chống CSRF ở chính lớp ngoài.

### 8.4. CORS không phải cơ chế phân quyền dữ liệu

`Access-Control-Allow-Origin` quyết định trình duyệt có cho JavaScript từ origin khác **đọc** responses theo CORS hay không. Nó không thay:

- Authentication.
- Network controls.
- Server-side authorization.
- CSRF protections cho mutating operations.
- Quyền truy cập từ curl/non-browser clients.

Ngay cả khi CORS không cho một website khác đọc, người có direct network access vẫn có thể gọi API bằng curl. Không dùng `--web.cors.origin` như hàng rào multi-tenancy.

### 8.5. Remote write receiver là capability **ghi**

Nếu `--web.enable-remote-write-receiver` bật endpoint như:

~~~text
POST /api/v1/write
~~~

và bất kỳ client nào gọi được mà không bị kiểm soát, client có thể gửi metrics/counterfeit labels/samples vào receiver (trong giới hạn protocol, validation và ingestion rules). Hệ quả:

- Metrics bị pha trộn giữa nguồn thật/giả.
- Cardinality/TSDB churn tăng.
- Alert/recording rule dựa trên input sai.
- Storage/WAL/ingest resources quá tải.

Receiver tích hợp Prometheus không được thiết kế để biến server scrape trở thành một high-throughput push database đa tenant. Với ingress metrics tập trung, cần backend có authentication, per-tenant quotas, policies và durability/HA semantics phù hợp.

### 8.6. OTLP receiver và các ingest endpoints khác

Nếu version triển khai hỗ trợ OTLP receiver, phải bảo vệ bằng những nguyên tắc tương tự remote write: AuthN workload sender, transport encryption, rate/cardinality limits, owner/team identity và kiểm soát data scope. Đừng bật OTLP receiver chỉ vì tổ chức đang dùng OpenTelemetry nếu chưa xác định đường ingest đúng và nguồn tin cậy.

### 8.7. Không nhầm remote read với query-only an toàn

Prometheus có thể được cấu hình remote read/query data từ hệ thống khác. Quyền gửi query đến một Prometheus có tích hợp backend ngoài có thể **gián tiếp gây truy vấn/chi phí trên backend đó**. Security model chính thức cảnh báo hệ quả nếu query path kết thúc ở hệ thống như relational database.

Đừng suy “một Prometheus địa phương chỉ có 15 ngày TSDB nên chắc chắn không thể đọc data từ kho tập trung”. Kiểm tra remote read/query federation/backend integrations thực tế.

### 8.8. Mô hình kiểm soát quyền theo capability

| Capability | Ví dụ principals | Cần bảo vệ |
| --- | --- | --- |
| `metrics.read` | Grafana approved clients, người on-call | Dữ liệu và metadata theo trust domain, query cost |
| `scrape.read` | Prometheus collectors | Exporter endpoints/TLS/client credentials |
| `ingest.write` | Remote write/OTLP trusted senders | Authentication, quotas, data integrity |
| `rules.manage` | Platform GitOps/Operator | Review, RBAC, injection/alert storms |
| `config.manage` | SRE/platform owners | Scrape targets, secrets, SD, relabel, flags |
| `admin.tsdb` | Approved maintenance | Destructive operations/backup/access logging |
| `lifecycle.control` | Approved deployment automation | Reload/shutdown and availability |

Đây là **capability taxonomy để thiết kế**, không phải danh sách RBAC roles có sẵn trong vanilla Prometheus.

## 9. Dữ liệu nhạy cảm: xem metrics và metadata là thứ có thể bị đọc

### 9.1. Những loại thông tin không nên đưa vào labels

| Loại dữ liệu | Ví dụ nhãn xấu | Hệ quả |
| --- | --- | --- |
| Bí mật xác thực | `api_token`, `password`, `session_cookie` | Bị đọc qua query API, logs, backup |
| PII | Email, số điện thoại, địa chỉ cụ thể | Xâm phạm quyền riêng tư và tăng cardinality |
| Request identifier | UUID mỗi request, raw trace ID tùy ý | Series churn/Head/WAL rất lớn |
| URL có tham số | `path="/pay?token=..."` | Có thể lộ PII/token; gần như vô hạn values |
| Internal topology | Tên host, IP, namespace nhạy cảm | Có thể giúp người không được phép lập bản đồ hệ thống |
| Kinh doanh nhạy cảm | Customer revenue/transaction amount theo từng khách | Giá trị metric đủ để tiết lộ thông tin |
| Error details/raw SQL | Thông điệp exception chứa chuỗi dữ liệu | Thông tin nhạy cảm lọt vào metric labels |

**Không phải mọi IP/host là bí mật**, nhưng cần phân loại theo policy tổ chức. Prometheus không tự đánh giá classification. Trong hệ thống có nhiều teams, thậm chí số lượng series theo customer/namespace cũng có thể tiết lộ hoạt động.

### 9.2. Cách thiết kế instrumentation lành mạnh

Thay vì:

~~~text
http_requests_total{
  path="/api/customer/981234/payment?token=abc",
  user_email="person@example.test",
  request_id="a-unique-value-per-request"
} 1
~~~

dùng:

~~~text
http_requests_total{
  route="/api/customer/{id}/payment",
  method="POST",
  status_class="2xx",
  service="payments"
} 12000
~~~

Số lượng route templates, methods, status classes hữu hạn; các ID để ở logs/traces với access control phù hợp. Không đưa một secret dưới dạng **hashed value** vào metric label rồi mặc định an toàn: hash của thông tin có miền giá trị nhỏ có thể bị dò; nó vẫn tạo cardinality theo từng identity.

### 9.3. Labels trong alert annotations cũng có thể lộ

Alertmanager có thể chuyển annotations qua email/chat/pager:

~~~yaml
annotations:
  summary: "Checkout lỗi"
  description: "service={{ $labels.service }}, cluster={{ $labels.cluster }}"
~~~

Nên giới hạn dữ liệu, **không** nhúng user ID/email/token/raw exception. Bản sao notification có thể tồn tại ở hệ thống ngoài Prometheus lâu hơn retention của TSDB.

### 9.4. Exemplar và trace linkage

Prometheus hỗ trợ **exemplars** trong những loại metrics/phiên bản thích hợp, có thể chứa trace IDs hoặc labels dùng để liên kết tới hệ thống tracing. Một trace ID không nhất thiết là bí mật, nhưng có thể trở thành key mở dữ liệu traces nhạy cảm nếu hệ thống tracing có quyền truy cập yếu.

Khi đưa exemplars vào Grafana hoặc query APIs:

- Đảm bảo query/tracing datasource cũng có AuthZ riêng.
- Không xem đường link từ metric đến trace là một quyền truy cập được cấp tự động.
- Không nhét PII vào exemplar labels.
- Kiểm tra retention/tenant identity ở cả metric backend và tracing backend.

### 9.5. Không log cả query và dữ liệu nhạy cảm bừa bãi

Query logs có thể hữu ích để đo query cost và audit, nhưng chính PromQL strings có thể chứa tenant IDs, label values hoặc tokens bị gắn nhầm. Nếu thu query logs, áp retention và access policies cho chính logs, scrub dữ liệu nhạy cảm khi phù hợp.

## 10. Kubernetes: RBAC, NetworkPolicy và Prometheus Operator

### 10.1. Kubernetes RBAC kiểm soát **Kubernetes API**, không tự che Prometheus query API

Một Role/ClusterRole của ServiceAccount cho Prometheus có thể:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-target-discovery
  namespace: app-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
~~~

Đây là **ví dụ RBAC cho discovery trong một namespace**, không phải cấu hình đầy đủ cho mọi Kubernetes SD role. Trong production, quyền discovery có thể cần namespaces/nodes/EndpointSlices tùy `kubernetes_sd_configs`.

RBAC này kiểm soát **Prometheus có thể nhìn Kubernetes objects nào** qua Kubernetes API; nó **không** ngăn một người gọi `http://prometheus:9090/api/v1/query` nếu network/API vẫn mở. Đừng lấy kết quả `kubectl auth can-i get pods` làm phép thử per-series authorization.

### 10.2. Prometheus Operator: người sửa CRD có quyền thay data plane

Trong cluster dùng Prometheus Operator, ai có quyền cập nhật:

~~~text
Prometheus CR
ServiceMonitor / PodMonitor / ScrapeConfig
PrometheusRule
Secrets / ConfigMaps / additionalScrapeConfigs
~~~

có thể ảnh hưởng targets, scrape credentials, query/recorded metrics hoặc alerting rules. Một team có quyền tạo `ServiceMonitor` mà Prometheus CR chọn trên nhiều namespaces có thể tăng target count, CPU/ingest hoặc yêu cầu Prometheus truy cập endpoint không mong muốn nếu selectors/egress không hạn chế.

Thiết kế theo nguyên tắc ít quyền nhất:

- Người tạo ServiceMonitor được giới hạn namespaces/targets phù hợp.
- Operator selectors và namespace selectors được review; không chọn tất cả CRDs một cách mù quáng.
- CRD/Helm values thay đổi qua GitOps, policy/admission và review.
- Những nguồn secret/tls credentials chỉ đọc đối với ServiceAccounts cần thiết.
- Không trao quyền sửa lifecycle/admin flags cho người chỉ được xem dashboard.

### 10.3. NetworkPolicy: chặn đường bypass ở Pod network

Một NetworkPolicy **mang tính mẫu minh họa** cho namespace `monitoring`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prom-query-from-gateway-only
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability-gateway
      ports:
        - protocol: TCP
          port: 9090
~~~

**Điều kiện:** CNI phải hỗ trợ/áp chính xác NetworkPolicy; `podSelector` phải match pods thật; namespace label `kubernetes.io/metadata.name` phải có và đúng; các workflows khác như self-scrape, operator/config reload, health probes, remote read hoặc Alertmanager có thể cần paths riêng. Đây **không phải manifest production có thể copy ngay**.

Nếu policy chặn tất cả callers ngoại trừ gateway, điều đó chỉ bảo vệ network ingress của các pods được chọn. Nó **không phân tách dữ liệu** giữa users đi qua gateway nếu gateway không enforce AuthZ. Đồng thời Kubernetes NetworkPolicy chủ yếu áp traffic Pod, không tự bảo vệ một Prometheus bị expose qua đường ngoài cluster không chịu chính sách ấy.

### 10.4. Kubernetes Service và port-forward

Người dùng có quyền `kubectl port-forward` tới Pod/Service trong namespace được phép có thể tạo tunnel truy cập endpoint Prometheus mà ingress/reverse proxy không thấy. Vì vậy khi muốn enforce proxy-only:

- Rà soát RBAC với quyền `pods/portforward` và `pods/exec`.
- Hạn chế ai có thể truy cập Pod network trực tiếp hoặc đọc ServiceAccount/Secrets.
- Đưa break-glass access vào audit/approval.
- Kiểm chứng các đường Service/Ingress/NodePort/LoadBalancer/port-forward.

NetworkPolicy + proxy không thay thế review Kubernetes API permissions.

### 10.5. Scrape credentials và ServiceAccounts

Khi Prometheus scrape Kubelet, exporters hoặc endpoints yêu cầu Bearer token, đừng dùng token có quyền Kubernetes cluster-admin. Dùng ServiceAccount/workload identity tối thiểu, tách credentials theo trust domain và rotate. Nếu mount `Secret` vào Prometheus Pod, phải xem xét các quyền đọc Secret của Operator, Pod spec, backup/snapshot và người có thể `exec` vào container.

### 10.6. HA replicas phải có cùng security policy

Một Prometheus HA pair A/B có thể cùng scrape targets và gửi alerts/remote write. Nếu chỉ A có CA/token mới, B gặp `up=0`, HA không còn đúng. Nếu A/B dùng cùng credential có quyền quá rộng, lộ một replica cũng có thể mở tất cả targets.

Checklist khi rotate:

1. Tạo/đưa credential mới tới tất cả replicas theo cơ chế hỗ trợ.
2. Kiểm tra trust chain, cert SAN, credential mount permissions.
3. Test scrape/remote write/query của cả A/B sau reload.
4. Thu hồi credential cũ đúng trình tự, không tạo outage.
5. Đảm bảo dashboards/alerts và backend authentication còn hoạt động.

## 11. Tránh DoS từ queries, cardinality và samples

### 11.1. Một truy vấn đọc cũng tiêu tài nguyên đáng kể

Giả sử:

~~~text
Active series: 2.000.000
Query range: 30 ngày
Step: 5 giây
~~~

Số evaluation timestamps:

\[
\frac{30\times24\times3600}{5}+1=518.401.
\]

Nếu mỗi evaluation quét rất nhiều series và samples, query có thể tiêu nhiều CPU/RAM/IO; **không** suy mọi time step đều quét 2 triệu series nguyên vẹn vì query engine có tối ưu/hành vi phụ thuộc biểu thức. Con số trên chỉ mô tả **độ phân giải yêu cầu**, để nhấn mạnh việc cho phép chọn step cực nhỏ trên range dài có thể rất tốn kém.

### 11.2. Những giới hạn của Prometheus

Các flags/cấu hình tùy phiên bản gồm:

~~~text
--query.timeout
--query.max-concurrency
--query.max-samples
~~~

Theo [Prometheus CLI reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/), chúng giới hạn thời gian thực thi, số truy vấn đồng thời và số samples một query có thể tải vào memory. Các phiên bản mới có thể có **query cost** tính năng/flags bổ sung; kiểm tra version vì không phải mọi option hoạt động mặc định.

Nhưng:

- `timeout` không ngăn query gây spike CPU/RAM trước khi timeout.
- `max-samples` không thay rate limiting HTTP hoặc per-user quotas.
- `max-concurrency` là giới hạn server-level, không tự chia fair-share theo team.
- Query limit trả về `limit` chỉ giới hạn số series trong **response**, không nhất thiết giới hạn work của engine trong toàn bộ execution.

### 11.3. Quotas theo user/tenant cần lớp riêng

Ví dụ một tổ chức có một query gateway:

| Tenant | Requests/phút minh họa | Concurrency minh họa | Dataset |
| --- | ---: | ---: | --- |
| SRE on-call | 60 | 3 | Platform metrics được cấp |
| Payments dashboards | 30 | 2 | Payments data only |
| Batch report | 6 | 1 | Aggregates đã được duyệt |

Các số là **ví dụ phân bổ**, không phải benchmark sản phẩm. Một hệ thống có 2 triệu active series có thể cần chính sách khác. Quotas phải dựa trên execution cost và quyền truy cập, được giám sát và thử dưới tải thực.

### 11.4. Labels động gây DoS về storage

Một metric:

~~~text
http_requests_total{request_id="<unique-id-per-request>"} 1
~~~

có thể tạo series mới theo mỗi request. Với 1.000 requests/s và một label mới cho mỗi request, có thể có **60.000 series identities/phút** chỉ từ metric đó, trước khi tính replica/federation. Điều này tăng Head series churn, WAL/compaction và query metadata, dù query access được bảo vệ tốt.

Không coi `sample_limit` là biện pháp chữa triệt để instrumentation sai; nên loại dynamic labels tại source, dùng route templates và giới hạn tenants/scrape targets.

### 11.5. Monitoring của query tier

~~~promql
# Sample những self-metrics cần tham chiếu theo phiên bản.
prometheus_engine_queries
prometheus_engine_queries_concurrent_max
prometheus_tsdb_head_series
rate(process_cpu_seconds_total[5m])
process_resident_memory_bytes
~~~

Tên metric và semantics có thể khác theo phiên bản và exporter process; xác minh `/metrics` thực trước khi đưa vào recording/alerting rules. Quan sát thêm query duration distribution, timeout/error rate, active queries, HTTP 4xx/5xx, CPU throttling, memory OOM, disk IOPS, remote write/federation backlog.

Nếu phát hiện query pressure tăng, đừng chỉ chặn một user thủ công không có bằng chứng. Thu audit theo policy, tìm queries tốn tài nguyên, tối ưu recording rules/metric design, cô lập query workloads và áp quotas.

## 12. Lab Docker Compose: Basic Auth thành công nhưng không có per-metric ACL

### 12.1. Mục đích, an toàn và điều kiện

Lab chứng minh một nhận định **không cần truy cập bất kỳ hệ thống production nào**:

> Một Prometheus server với hai time series synthetic; tài khoản Basic Auth hợp lệ truy vấn được **cả hai**, ngay cả khi dashboard giả định chỉ hiển thị một cái.

Lab dùng local Docker Compose, **không tạo dữ liệu khách hàng** và không bật admin/lifecycle/remote-write receiver. Host port chỉ bind `127.0.0.1`. Basic Auth của lab chạy qua HTTP **chỉ trên loopback host**, hoàn toàn **không phải cấu hình production**; không dùng tài khoản/mật khẩu thật và không chia sẻ mạng. Trong production bắt buộc có TLS hoặc bảo vệ transport tương đương được phê duyệt.

~~~mermaid
flowchart TB
    USER["Local lab tester"] -->|"HTTP localhost + Basic Auth"| P["Local sandbox Prometheus"]
    P --> T[("Local TSDB")]
    R["Recording rule lab_payments_visibility_score"] --> T
    S["Recording rule lab_identity_visibility_score"] --> T
    T --> Q["HTTP API /api/v1/query"]
    Q --> RES["Một reader nhận cả hai series"]
~~~

Không thử lab này với Prometheus đang phục vụ workloads thật. Không chạy truy vấn nặng, không thử admin API, không expose ra Internet.

### 12.2. Thư mục và bốn file lab

~~~text
prometheus-security-lab/
  prometheus.yml
  rules.yml
  generate-web.py
  compose.yaml
  web.yml                # tạo sau bằng script; chứa bcrypt hash
~~~

Ở đây `web.yml` được **generate** để không cần lưu plaintext password trong Git.

### 12.3. File `prometheus.yml`

~~~yaml
global:
  evaluation_interval: 10s

rule_files:
  - /etc/prometheus/rules.yml

# Lab không scrape endpoint bên ngoài, chỉ đánh giá constant recording rules.
scrape_configs: []
~~~

Không cần exporter/ServiceMonitor. `vector(1)` và `vector(2)` là vector literals; recording rule chạy mỗi 10 giây tạo samples synthetic trong TSDB.

### 12.4. File `rules.yml`

~~~yaml
groups:
  - name: security-lab.visibility
    interval: 10s
    rules:
      - record: lab_payments_visibility_score
        expr: vector(1)
        labels:
          team: payments
          classification: internal
      - record: lab_identity_visibility_score
        expr: vector(2)
        labels:
          team: identity
          classification: restricted
~~~

Tên metric `_score` là một Gauge synthetic, **không phải Counter nghiệp vụ hay thông tin nhạy cảm thật**. `classification="restricted"` chỉ là nhãn dữ liệu; nó không tự khiến Prometheus từ chối người đọc.

### 12.5. File `generate-web.py`: tạo bcrypt hash bằng prompt

~~~python
from getpass import getpass
from pathlib import Path

import bcrypt

password = getpass("Create a throwaway lab password: ")
if not password:
    raise ValueError("Password must not be empty")
if len(password.encode("utf-8")) > 72:
    raise ValueError("Use a lab password shorter than 73 UTF-8 bytes")

digest = bcrypt.hashpw(
    password.encode("utf-8"),
    bcrypt.gensalt(rounds=12),
).decode("ascii")

content = "basic_auth_users:\n  sandbox_reader: '" + digest + "'\n"
web_file = Path("web.yml")
web_file.write_text(content, encoding="utf-8")
print("Generated web.yml with bcrypt hash (no plaintext password saved)")
~~~

**Chỉ dùng cho sandbox:** script không ghi plaintext password vào file; `web.yml` chứa hash nhưng vẫn phải coi nó là thông tin xác thực cần được bảo vệ. Với production, đưa hash/secret qua Secret management và quyền đọc tối thiểu. Trong lab, container image Prometheus thường chạy bằng user không phải chủ file, vì vậy trước khi mount bạn cần quyền đọc `web.yml` từ container; **đừng** áp một khuyến nghị `chmod 600` rồi tự nới thành root cho cả container khi gặp Permission denied.

Để tạo tệp:

~~~bash
# Trong thư mục lab, trên máy có Python 3 và quyền cài package.
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install bcrypt
python3 generate-web.py

# Chỉ đọc nội dung schema nếu cần, không đưa hash vào log/chat.
promtool check web-config web.yml
~~~

Đối với Windows PowerShell, lệnh kích hoạt virtualenv khác; có thể chạy thẳng Python interpreter trong `.venv`. `promtool check web-config` đòi promtool đã cài và version phù hợp; nếu chưa có, dùng validator đi kèm container theo phương án môi trường cho phép. **Worker không thực thi các lệnh này**; chúng là hướng dẫn lab dành cho học viên.

### 12.6. File `compose.yaml`

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --web.config.file=/etc/prometheus/web.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - ./web.yml:/etc/prometheus/web.yml:ro
      - prometheus-lab-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"

volumes:
  prometheus-lab-data:
~~~

**Bốn điểm an toàn:**

1. Container chỉ công bố HTTP ở loopback host `127.0.0.1:19090`.
2. Không có `--web.enable-admin-api`, `--web.enable-lifecycle` hay `--web.enable-remote-write-receiver`.
3. Không scrape exporter thật hoặc remote read/write tới backend bên ngoài.
4. Tệp cấu hình/`web.yml` mount read-only và TSDB có named volume riêng.

**Khác production:** dùng image `latest` và Basic Auth trên loopback HTTP cho mục đích giáo dục; cần pin image digest/version, HTTPS/certificate, secret manager, AuthZ gateway và audit nếu triển khai thực.

### 12.7. Khởi chạy sau khi đã tạo `web.yml`

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
~~~

Kỳ vọng Prometheus lắng nghe tại:

~~~text
http://127.0.0.1:19090/
~~~

Nếu container không lên:

- Chưa có `web.yml` hoặc file không đọc được trong container.
- `web.yml` không đúng cấu trúc hoặc bcrypt hash invalid.
- Port 19090 đã bị process khác chiếm.
- Docker Desktop/daemon chưa sẵn sàng.

Không sửa quyền bằng cách chạy container root hoặc xóa toàn bộ storage khi chưa biết nguyên nhân.

### 12.8. Bước A — Không có credentials phải bị từ chối

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out '%{http_code}\n' \
  --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_payments_visibility_score'
~~~

Kỳ vọng:

~~~text
401
~~~

HTTP 401 là **authentication failure**, không phải “không tồn tại metric”. Nếu trả 200, kiểm tra có thực sự bật đúng `--web.config.file`, container nào đang chiếm port, và có proxy khác trả response không.

### 12.9. Bước B — Người đã xác thực truy vấn được “public” metric

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_payments_visibility_score'
~~~

`--user sandbox_reader` khiến curl **prompt password** tương tác nếu chưa có password; không điền mật khẩu ngay sau dấu `:` trên command line vì có thể lưu trong shell history/process listing. Kỳ vọng JSON response có một vector series với `team=payments`, `classification=internal`, value **1** sau lần rule evaluation đầu.

### 12.10. Bước C — Cùng reader xem được “restricted” metric

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_identity_visibility_score'
~~~

Kỳ vọng JSON response có `team=identity`, `classification=restricted`, value **2**.

Đây là **kết quả cần chứng minh**: Basic Auth xác thực được `sandbox_reader`, nhưng server không kiểm tra “reader này chỉ thuộc team payments”. Dù metric thứ hai có `classification=restricted`, nó vẫn nằm trong **cùng queryable TSDB**.

Không phải Prometheus bị tấn công; đây là hành vi đúng với mô hình tin cậy và năng lực của Basic Auth.

### 12.11. Bước D — Label discovery cũng nhìn thấy dataset

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  'http://127.0.0.1:19090/api/v1/labels'

curl --silent --show-error \
  --user sandbox_reader \
  'http://127.0.0.1:19090/api/v1/label/team/values'
~~~

Kỳ vọng có `team` trong label names và `payments`, `identity` trong label values sau khi các rules tạo series. Trong production, label discovery có thể lộ topology hoặc tên tenants ngay cả khi người dùng chưa đọc giá trị metric cụ thể.

### 12.12. Bước E — Xem flags chỉ đọc, không gọi admin endpoints

~~~bash
curl --silent --show-error \
  --user sandbox_reader \
  'http://127.0.0.1:19090/api/v1/status/flags'
~~~

Tìm những flags như:

~~~text
web.enable-admin-api
web.enable-lifecycle
web.enable-remote-write-receiver
~~~

Trong lab, chúng **không được bật**. **Không gọi** `/api/v1/admin/tsdb/delete_series` hoặc `/-/quit` để kiểm tra; không cần thực hiện request nguy hiểm để chứng minh flag hiện false.

### 12.13. Bước F — Tài khoản thứ hai vẫn có cùng query scope

Nếu thêm `sandbox_reader_2` với một bcrypt hash hợp lệ vào `web.yml` theo hướng dẫn, cả hai usernames vẫn có **full web server access** với các enabled routes. Không có label-based permissions giữa hai users trong `basic_auth_users`.

Chỉ thử trên lab, không dùng mật khẩu từ production. Cấu hình web được đọc lại theo mỗi HTTP request ở phiên bản hiện hành theo tài liệu, nhưng hãy xác minh implementation/version và cấu hình đã được container mount đúng nếu thay hash. Đây là mục **tùy chọn**; hai bước B/C đã đủ để chứng minh giới hạn authorization.

### 12.14. Bước G — Dừng và giữ/dọn dữ liệu đúng cách

~~~bash
docker compose down
~~~

Lệnh này thông thường **giữ named volume** chứa TSDB synthetic. Khi bỏ hẳn lab, có thể xóa tài nguyên disposable sau khi xác nhận đúng Compose project và không còn dữ liệu cần giữ. Không áp lệnh xóa volume/block/WAL cho bất kỳ Prometheus production nào.

Lưu ý `web.yml` chứa bcrypt hash tồn tại trong thư mục sau khi dừng; xóa/rotate thông tin xác thực của lab theo chính sách môi trường, tránh commit file ấy.

### 12.15. Kết quả cần ghi vào phiếu đánh giá

| Phép thử | Kỳ vọng | Ý nghĩa |
| --- | --- | --- |
| Query không credentials | 401 | Authentication boundary hoạt động |
| Query payments với valid user | 200, value 1 | Người dùng đã xác thực đọc được series |
| Query identity với **cùng** valid user | 200, value 2 | Basic Auth không có per-metric ACL |
| Label `team` values | Thấy `payments` và `identity` | Metadata cũng cần data boundary |
| Admin/lifecycle flags | Không bật | Lab không cấp mutating capabilities |
| Container port | Chỉ loopback host | Giảm network exposure trong lab |

**Lab này không chứng minh** một query gateway có tenant isolation, cũng không chứng minh HTTPS. Nó chứng minh một phạm vi hẹp nhưng rất quan trọng: **AuthN của vanilla Prometheus không đồng nghĩa AuthZ theo series**.

## 13. Lab thiết kế — lựa chọn kiến trúc cho ba trust domains

### 13.1. Yêu cầu giả định

Một công ty vận hành:

~~~text
Team A: web analytics nội bộ
Team B: payments metrics nhạy cảm
Platform: node/Kubernetes health + service-wide aggregates
~~~

Quyền mong muốn:

- Team A đọc raw series của A; không đọc raw payments của B.
- Team B đọc raw series của B; không đọc raw A nếu không có phép.
- Platform on-call đọc các health metrics được duyệt và các aggregate KPIs.
- Một số business executives đọc aggregate KPIs, **không** có quyền raw per-tenant details.
- Không ai ngoài approved operators được sửa rules/config/admin API.

### 13.2. Phương án A — Một Prometheus chung + Grafana dashboards riêng

~~~text
All exporters → One Prometheus → Grafana dashboards Team A/B
~~~

**Không đáp ứng** yêu cầu nếu người dùng có quyền query datasource chung hoặc truy cập direct Prometheus API mà không có data AuthZ. Dashboard folder permissions chỉ che dashboard, không áp row/series-level access.

### 13.3. Phương án B — Hai Prometheus raw riêng + một shared aggregate Prometheus

~~~mermaid
flowchart LR
    A["A exporters"] --> PA["Prometheus A"]
    B["B exporters"] --> PB["Prometheus B"]
    PA --> RA["Approved recorded aggregate A"]
    PB --> RB["Approved recorded aggregate B"]
    RA --> G["Shared aggregate Prometheus"]
    RB --> G
    UA["Users A"] --> PA
    UB["Users B"] --> PB
    UP["Platform/executive approved users"] --> G
~~~

Đây là **một phương án có thể đáp ứng** nếu đảm bảo:

1. Network/AuthN/AuthZ không cho A gọi B hoặc shared backend raw.
2. Shared aggregator chỉ ingest các **allowlisted aggregates**, không federate raw metrics.
3. Aggregate outputs không còn data nhạy cảm theo classification policy.
4. Admin/GitOps access và Alertmanager routing được tách phù hợp.
5. Remote storage/backups không gộp dữ liệu theo cách làm mất boundaries.

### 13.4. Phương án C — Multi-tenant backend được quản lý

Một backend chuyên dụng có thể cấp isolation theo tenant credentials và policy, nhưng phải kiểm tra:

- Ingest path: sender không thể tự nhận tenant khác.
- Query path: API query/series/labels/metadata đều enforce tenant.
- Rule/alert path: ruler/Alertmanager của tenant không có quyền đọc/route dữ liệu tenant khác.
- Admin path: deletion/retention/snapshot access tách biệt.
- Grafana datasources: không reuse credential có quyền quá rộng.

Không dùng `tenant=...` trong sample label làm ranh giới nếu header/workload identity chưa được xác thực.

### 13.5. Ma trận ra quyết định

| Tiêu chí | One Prometheus + dashboards | Separate TSDBs + shared aggregates | Tenant-aware backend |
| --- | --- | --- | --- |
| Query raw isolation native | **Không** | **Có thể**, qua tách dữ liệu và network | Tùy product/config |
| Chia sẻ global KPI | Dễ nhưng rủi ro đọc raw | Qua allowlisted aggregate dataset | Qua tenant-aware query/public aggregate |
| Vận hành/chi phí | Đơn giản nhất | Nhiều Prometheus/resources | Backend phức tạp hơn |
| Rủi ro bypass | Cao nếu datasource chung | Cần bảo vệ direct backends | Cần bảo vệ identity/headers/gateway |
| Áp dụng production | Chỉ khi mọi người cùng trust domain | Phù hợp trust domains riêng | Cần đánh giá product-specific security |

**Bài tập:** Vẽ trust boundaries và ghi cho từng mũi tên ai xác thực, ai authorize, dữ liệu nào có thể đi qua, cách phát hiện direct API bypass và hậu quả nếu một credential bị lộ.

## 14. Quản lý quyền truy cập, audit và xử lý sự cố

### 14.1. Inventory tối thiểu cho mọi Prometheus endpoint

Một bảng asset inventory phục vụ security review:

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Server name/cluster | `prometheus-payments-prod` | Xác định owner và blast radius |
| URL/listener | `https://metrics-payments.internal` | Biết đường query vào |
| Data classification | Internal/confidential | Chọn policy |
| TSDB scope | Payments production only | Biết bộ dữ liệu tối đa có thể bị đọc |
| HTTP auth mechanism | mTLS + OIDC gateway | Kiểm tra AuthN |
| Authorization source | Policy gateway/tenant backend | Kiểm tra AuthZ |
| API entrypoints | Ingress/Service/port-forward | Tìm bypass |
| Enabled mutating flags | Admin/lifecycle/ingest | Kiểm soát capability |
| Data egress | Remote write, federation, backups | Theo dõi nơi dữ liệu đi |
| Secret owners/rotation | Vault/team platform | Khả năng phục hồi credential |
| Access logs/audit | Gateway/Kubernetes/IDP | Điều tra sự cố |

Mục tiêu: người trực có thể trả lời **ai có thể đọc toàn bộ TSDB này và qua những cửa nào?** Nếu không có inventory đường truy cập, không thể đánh giá đầy đủ trust boundary.

### 14.2. Phân biệt log HTTP gateway với Prometheus query logs

- **Gateway access logs** có thể ghi principal, route, timestamp, status, request cost/latency — phù hợp kiểm soát truy cập nếu triển khai đúng.
- **Prometheus query log** chủ yếu giúp phân tích queries/performance; có thể không tự chứa người dùng cuối, vì request đi qua cùng Grafana credential.
- **Kubernetes audit logs** giúp biết ai sửa Prometheus CR/ServiceMonitor/Secret/Role, không tự ghi mọi truy vấn HTTP tới Prometheus.
- **Identity provider logs** giúp biết login/SSO, không chứng minh người đó đã xem series nào.

Để điều tra một yêu cầu truy vấn trái quyền, cần liên kết các luồng log **bằng request/correlation ID và identity được xác thực**, hạn chế lưu PromQL/label values nhạy cảm và áp retention phù hợp.

### 14.3. Cấp quyền qua break-glass

Khi cần một kỹ sư SRE đọc data nhạy cảm trong sự cố:

1. Xác định scope dữ liệu và lý do.
2. Cấp quyền **thời hạn ngắn** qua identity/gateway tương ứng, không phát tán password shared.
3. Audit principal, thời gian, hành động phù hợp chính sách.
4. Thu hồi quyền và validate các cached sessions/credentials.
5. Đánh giá có cần cải thiện runbook để bớt mở rộng scope lần sau.

Không tạo đường bypass vĩnh viễn `https://prometheus-unauthenticated.internal` chỉ vì một ca incident từng cần truy cập nhanh.

### 14.4. Data retention và việc thu hồi quyền

Thu hồi quyền user trong Grafana **không làm dữ liệu biến mất** khỏi TSDB hoặc những nơi đã sao chép. Khi thu hồi quyền:

- Xác định còn service account/tokens khác của user/team hay không.
- Kiểm tra direct backend URLs hoặc credentials được chia sẻ.
- Kiểm tra truy cập đến backup/snapshots/remote backend.
- Không giả định cached Grafana panels/reports đã biến mất.
- Hạn chế quyền theo cả network và API policy, không chỉ UI roles.

### 14.5. Bảo vệ supply chain và cấu hình runtime

Chỉ trusted operators quản lý binary/images/flags, `prometheus.yml`, rule files và web config. Với GitOps:

- Pin artifact versions/digests khi cần.
- Review PRs thay đổi targets, credentials, query/admin flags, rule selectors và external labels.
- Chạy validation/lint/promtool trong CI.
- Dùng secrets manager, không in token vào logs.
- Áp resource limits, runtime securityContext, read-only mounts và file ownership.
- Kiểm tra container image upgrade và thay đổi capabilities/endpoints mới.

Quyền thay đổi config có thể nguy hiểm hơn quyền query vì nó cho phép thu thập dữ liệu khác, lộ secrets hoặc ảnh hưởng nguồn metrics.

## 15. Troubleshooting: lỗi “được xem dữ liệu không nên thấy”

### 15.1. Ma trận 20 triệu chứng

| Triệu chứng | Khả năng | Kiểm tra không gây hại |
| --- | --- | --- |
| User chỉ có dashboard A nhưng query được metric B | Datasource query permission rộng | Grafana datasource policy + API token scopes |
| 401 khi gọi Prometheus trực tiếp | Thiếu/sai AuthN credential | Proxy auth logs, client config, TLS |
| 403 qua gateway nhưng 200 trực tiếp PodIP | Bypass query gateway | NetworkPolicy/Service exposure/port-forward RBAC |
| HTTPS TLS failed | CA/SAN/cert expired | Certificate chain, SNI, client trust |
| Basic Auth 200 cho mọi metrics | Không có per-series ACL trong vanilla Prometheus | Kiến trúc data isolation, không sửa password vô ích |
| Metadata names của team B bị lộ | `/labels`, `/series` vẫn mở | API route policy và backend isolation |
| PromQL text bị leak ở logs | Query logging hoặc reverse proxy logging không scrub | Log collection/access retention |
| Grafana query trả 403, direct query lại 200 | Proxy/Grafana-only policy, backend mở | Endpoint inventory, network |
| Basic Auth trên HTTP qua mạng | Credential không được bảo vệ transport | TLS endpoints; không sniff credentials thật |
| Query engine thường xuyên OOM | Heavy queries/cardinality/limits thiếu | Query metrics, Head, CPU/RAM/timeout |
| Fake team labels xuất hiện | Exporter/misconfigured relabel/`honor_labels` | Source identity/target labels |
| Prometheus scrape nguồn “lạ” | SD metadata/relabeling được sửa | Config PR, SD owners, target list |
| Pushgateway có metrics không xác định | Untrusted clients được quyền push | Gateway access logs/permissions |
| Blackbox exporter gửi request không mong muốn | Probe target endpoint public/unrestricted | Egress/probe configs |
| Remote-write receiver có data lạ | Ingest write endpoint quá rộng | Receiver policy, sender identity, samples |
| `/api/v1/admin` hoạt động ngoài ý muốn | Admin flag bật | Status flags, deployment config |
| Reload/quit exposed | Lifecycle flag bật | Status flags, gateway paths |
| Alertmanager có silences không rõ nguồn | API access rộng, audit thiếu | Alertmanager state, auth/roles |
| Team access bị thu hồi nhưng vẫn xem được | Cached token, service account, direct URL | End-to-end revoke & bypass tests |
| Secret xuất hiện trong label | Instrumentation hoặc exporter lỗi | Metric schema audit và purge plan |

### 15.2. Runbook khi phát hiện truy vấn vượt quyền

1. **Xác định dữ liệu:** metric names/time ranges, classification, affected tenants, có PII/secrets hay không.
2. **Xác định đường vào:** Grafana datasource, direct Prometheus API, gateway, port-forward, federation hoặc backup.
3. **Khoanh vùng principal:** account/token/service account, AuthN/gateway logs và các clients liên quan.
4. **Ngăn truy cập tiếp:** thu hẹp network hoặc revoke credentials theo quy trình incident; không tự làm gián đoạn monitoring production nếu chưa có kế hoạch.
5. **Bảo toàn bằng chứng:** giữ log, config state, query timestamps, identities theo retention/security policy.
6. **Kiểm tra không bypass:** từ các network/trust domains khác nhau bằng identities test được phép.
7. **Phân tích exposure:** dữ liệu nào thực sự accessible, có download/cache/export hay chưa; không tự khẳng định đã exfiltrate nếu thiếu bằng chứng.
8. **Khắc phục gốc:** per-tenant query boundary hoặc isolate TSDB, không chỉ đổi label matcher của dashboard.
9. **Thực hiện data handling:** đánh giá retention, backups, remote storage, notification copies, obligations theo policy.
10. **Hậu kiểm:** regression tests, owner và chặn đường truy cập không được phép tái xuất hiện.

### 15.3. Runbook khi người xem gây quá tải query API

1. Phát hiện hiện tượng: high CPU/RAM, query timeouts/503, concurrent queries, sample limits.
2. Xác định queries/time windows/datasource/principals bằng logs đã bảo vệ.
3. Xem có dashboard tự chọn quá rộng hoặc query_range step quá nhỏ không.
4. Áp rate limit/timeout/query budget ở đúng gateway/backend, cân nhắc chặn tạm workload gây hại.
5. Tối ưu queries/recordings, cardinality/labels, query isolation nếu cần.
6. Xác minh scrape/recording/alerting vẫn đáp ứng SLO.
7. Ghi threshold và regression test; không mặc định mọi DoS do attacker, có thể do user đáng tin thao tác nhầm.

### 15.4. Runbook khi có nhãn/mẫu giả

Giả sử `service_requests_total{team="payments",cluster="prod"}` xuất hiện từ nguồn bất thường:

1. Tìm TSDB series/labels và scrape target job/instance/source có evidence.
2. Xem config/relabeling/SD metadata và ownership của exporter.
3. Kiểm tra `honor_labels`, external labels, Pushgateway hoặc remote-write receiver.
4. Cô lập nguồn phát metrics sai/đổi policy, giữ bằng chứng trước khi xóa.
5. Đánh giá recording/alerting rules đã dùng samples sai, có cần hiệu chỉnh reports không.
6. Rà lại ingest credentials, monitoring cardinality, alert routing và query results.
7. Nếu cần xóa dữ liệu, đi qua quy trình backup/admin maintenance được duyệt, không gửi admin delete tùy tiện.

### 15.5. Runbook khi một flag admin bị bật nhầm

- Đọc flags/runtime config **không thay đổi** qua allowed API hoặc deployment manifest.
- Xác định vì sao flags bật: Helm values, Operator CR, command line, image upgrade.
- Hạn chế network/route access theo cách không làm mất tất cả Prometheus monitoring.
- Thay flag về default OFF trong GitOps/config đã duyệt, rollout có kế hoạch.
- Kiểm tra sau rollout endpoints không còn khả năng admin/lifecycle/ingest không cần thiết.
- Audit có thao tác destructive nào đã xảy ra hay chưa; không kết luận “không có” chỉ vì TSDB hiện còn dữ liệu.

## 16. Checklist rà soát mô hình tin cậy trước khi go-live

### 16.1. Data classification và scope

- [ ] Có danh sách Prometheus instances, owners, cluster, trust domains và queryable datasets.
- [ ] Mọi metric label/HELP/annotation đều được đánh giá PII/secret/cardinality.
- [ ] Không có customer email, raw URL query, token hoặc request ID động trong labels.
- [ ] Biết downstream copies ở federation/remote storage/backups/alerts/queries.
- [ ] Data retention/deletion/caching chính sách rõ; dữ liệu cũ không được coi đã xóa khi exporter ngừng.
- [ ] Những aggregate KPIs được công khai đã được kiểm tra ngưỡng độ nhạy và re-identification.

### 16.2. AuthN/AuthZ và query scope

- [ ] Chỉ approved users/workloads có đường gọi HTTP API.
- [ ] HTTPS/TLS/mTLS được bật ở phù hợp layers, không bỏ qua certificate verification.
- [ ] Basic Auth (nếu dùng) có bcrypt hashes và không lưu plaintext trong config/Git.
- [ ] Không nhầm Basic Auth của Prometheus với per-series/per-tenant ACL.
- [ ] Grafana dashboard permissions và datasource query permissions được đánh giá riêng.
- [ ] Người không được phép không thể query metadata/labels/series hoặc direct backend.
- [ ] Nếu dùng LBAC/gateway/tenant backend, có test trên **mọi** API query/metadata path.
- [ ] Tenant identity được cấp từ authentication policy đáng tin, không chỉ sample label.
- [ ] Mọi đường bypass qua Service/Ingress/PodIP/port-forward được rà soát.

### 16.3. Configuration và quyền ghi

- [ ] Admin/lifecycle/remote-write/OTLP receiver flags chỉ bật khi thực sự cần.
- [ ] Admin endpoints bị chặn đối với người chỉ cần query metrics.
- [ ] Scrape/SD/relabeling changes có GitOps review/RBAC và source ownership.
- [ ] Không bật `honor_labels: true` cho untrusted exporters nếu không có lý do/biện pháp kiểm soát.
- [ ] Pushgateway/probe exporters có network ACL/egress policies.
- [ ] ServiceMonitor/PodMonitor/ScrapeConfig/PrometheusRule permissions có trust boundaries.
- [ ] Alertmanager API/silences/receiver routing được bảo vệ theo principal.

### 16.4. Availability, audit và vận hành

- [ ] Có query timeout/concurrency/sample budgets, rate limits và peak load benchmark.
- [ ] Query/gateway access logs có identity, bảo vệ PII và retention rõ.
- [ ] Monitoring resource pressure, query errors/timeouts/HTTP 4xx/5xx hoạt động.
- [ ] Secret rotation/revocation diễn tập được, HA replicas luôn có credentials hợp lệ.
- [ ] Có runbook cho unauthorized access, fake metrics, TSDB leak và admin endpoint exposure.
- [ ] Có thử nghiệm negative access control (401/403, cross-team query denied).
- [ ] Có quyền break-glass thời hạn ngắn, được audit và thu hồi.
- [ ] Có review sau upgrade về endpoints/flags/TLS/version compatibility.

### 16.5. “Không go-live” khi nào?

Không go-live nếu một trong các điều sau chưa có phương án kiểm soát:

- Một Grafana user ở trust domain A có thể query raw series domain B qua cùng datasource.
- Prometheus chứa metrics nhạy cảm nhưng direct HTTP API công khai hoặc có credentials shared không kiểm soát.
- Gateway áp matcher trong dashboard nhưng không enforce per-tenant query ở backend hoặc cho phép bypass.
- Không biết những ai có quyền bật admin/lifecycle endpoints.
- Exporter không đáng tin có thể mạo danh metric/cluster/tenant quan trọng.
- Label values chứa secrets/PII chưa được xử lý.
- Query/rule/metadata endpoints làm quá tải server khi truy cập ở workload thực.
- Không có audit/revocation khi một credential cần thu hồi.

## 17. Mở rộng nguyên tắc ít quyền sang đường scrape và remote storage

### 17.1. Scrape bằng token chỉ có quyền đọc `/metrics`

Một Prometheus cần đọc exporter có xác thực:

~~~yaml
scrape_configs:
  - job_name: payments-secure-exporter
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/payments-scrape-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: metrics.payments.svc.cluster.local
    static_configs:
      - targets:
          - metrics.payments.svc.cluster.local:8443
~~~

**Đây là cấu hình minh họa**, yêu cầu exporter/gateway thực sự chấp nhận Bearer token và cert DNS/SAN phù hợp. Token trong `credentials_file` nên **chỉ có quyền đọc endpoint cần scrape**, không phải Kubernetes cluster-admin hay token ứng dụng được dùng cho thao tác giao dịch. Tài liệu [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) định nghĩa `authorization` và `tls_config`, cùng các options HTTP client khác.

### 17.2. Đừng dùng chung credential cho các trust domains

Nếu cùng một secret cho:

~~~text
Scrape exporter A
Scrape exporter B
Remote write to backend C
Query Grafana datasource D
~~~

thì việc lộ token qua một Pod hoặc một tệp config có thể mở quyền không mong muốn ở các hệ khác. Tách credential theo:

- Sender/receiver identity.
- Service/tenant/namespace trust domain.
- Quyền read/write/admin.
- Mục đích và thời hạn.

Không đưa client token vào `external_labels` hoặc `instance`. Các nhãn có thể được trả về qua HTTP API.

### 17.3. Lưu ý redirect khi gọi endpoints có credentials

Đường scrape có thể đi qua reverse proxy và HTTP redirects. Cần xác minh domain/paths cuối cùng, quy tắc chuyển tiếp Authorization headers và `follow_redirects` theo version. Không giả định việc cấu hình `scheme: https` tự đảm bảo không có redirect đến một đích không tin cậy.

Kiểm tra certificate/hostname/egress allowlist, đặc biệt với endpoint exporter multi-target, để credential chỉ tới nguồn đã được xác thực và nằm trong phạm vi được phê duyệt.

### 17.4. Remote write cần một **write identity** riêng

Một skeleton:

~~~yaml
remote_write:
  - url: https://remote-metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-ca.pem
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'public_service_.*'
        action: keep
~~~

Ví dụ chỉ để minh họa **đường TLS, token riêng và allowlist metric family**; chưa chắc policy privacy đúng vì labels của `public_service_*` vẫn có thể chứa dữ liệu nhạy cảm. Nếu áp `write_relabel_configs` quá rộng/khác khung SLO, có thể làm remote backend thiếu numerator/denominator. Với multi-tenant backend, identity tenant phải được xác thực ở receiving side.

### 17.5. Tầng federation cũng cần trust boundary

Nếu upstream Prometheus dùng:

~~~yaml
scrape_configs:
  - job_name: federate-payments
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"approved:.*"}'
    static_configs:
      - targets: ["payments-prometheus.internal.example:9090"]
~~~

thì selector `match[]` là **phương thức chọn series**, không phải access control của nguồn. Một client khác nếu gọi trực tiếp `/federate` với `match[]` rộng mà không bị authorization/route policy ràng buộc thì có thể nhận dữ liệu không nằm trong allowlist của aggregator.

Đừng gọi “federation đã lọc còn `approved:*`” là bằng chứng không ai khác có thể truy cập raw data tại source.

### 17.6. Phạm vi quyền trong data pipeline — bảng cuối

| Bước | Ai khởi tạo kết nối? | Quyền cần | Dữ liệu có thể lộ/sai thế nào? |
| --- | --- | --- | --- |
| Exporter `/metrics` | Prometheus scrape client | Read metric source | Source trả PII/labels giả |
| Prometheus query API | User/Grafana/gateway | Query đúng trust domain | Đọc toàn TSDB nếu backend không AuthZ |
| Federation `/federate` | Aggregator | Read approved source metrics | Caller thay `match[]`, scope rộng |
| Remote write | Sender → receiver | Write allowed metric/tenant | Spoof labels, ingest high cardinality |
| Remote read | Query process → backend | Query backend data allowed | Query scope lan sang backend khác |
| PrometheusRule/config | Trusted GitOps/Operator | Manage rules/config | Expose/transform data, alert storms |
| Alertmanager API | Prometheus + admin/automation | Send alerts, manage routing/silences | Notification/silence changes |
| TSDB admin/lifecycle | Approved platform operators | Restricted admin/control | Data deletion, reload, shutdown |

**Ranh giới quan trọng nhất là người/công cụ có quyền điều khiển một kết nối có thể yêu cầu gì**, không chỉ tên một endpoint hoặc loại HTTP method.

## 18. Case studies — phân tích sự cố theo trust boundary

### 18.1. Case A — Viewer được cấp folder riêng nhưng truy vấn được service khác

**Bối cảnh:** Grafana folder payments chỉ có dashboard chứa `{team="payments"}`. Một nhóm vẫn query `team="identity"` từ cùng Prometheus datasource.

**Phân tích:** folder/dashboard permission và datasource query permission khác nhau; backend TSDB chứa cả hai teams và không có per-series AuthZ.

**Cách xử lý:** xác định data classification; giới hạn datasource access nếu edition/support cho phép, nhưng **vẫn phải khóa direct API**; với isolation mạnh, đưa raw data vào trust-domain TSDB/tenant-aware backend, chỉ expose approved aggregates.

**Không nên:** chỉ ẩn nút Explore, đổi tên panel hoặc thêm matcher trong từng dashboard rồi tuyên bố dữ liệu đã được bảo vệ.

### 18.2. Case B — Một job scrape không đáng tin mạo danh prod

**Bối cảnh:** exporter sandbox trả `job="payments-prod"` và `environment="prod"`; sau khi bật `honor_labels: true`, dashboard prod xuất hiện metrics lạ.

**Phân tích:** target labels không được ưu tiên khi trùng và scrape source đã vượt trust boundary của data integrity.

**Xử lý:** kiểm tra `honor_labels`/target relabeling, giữ target identity từ nguồn đáng tin, tách sandbox scrape jobs và source auth, đánh giá impact tới recording rules/alerts. Không sửa metrics bằng tay để che sự cố.

### 18.3. Case C — Local Grafana hết dữ liệu nhưng exporter vẫn hoạt động

**Bối cảnh:** Sau khi proxy yêu cầu Basic Auth, Grafana nhận 401, dashboard No data.

**Phân tích:** không đủ căn cứ kết luận exporter/Prometheus TSDB mất dữ liệu. Kiểm tra TLS trust, credential trên datasource, phiên bản web config, network/proxy logs; sau đó xác minh raw metric bằng principal có quyền.

**Xử lý:** khôi phục AuthN wiring đúng, không tắt auth trên production để chữa nhanh; nếu cần break-glass, cấp quyền tạm.

### 18.4. Case D — Chặn query API nhưng metadata vẫn lộ

**Bối cảnh:** Proxy chặn `/api/v1/query` đối với user ngoài nhóm quản trị nhưng cho `/api/v1/labels` và `/series`. User liệt kê được service/cluster/tenant IDs.

**Phân tích:** metadata là dữ liệu có thể nhạy cảm, và gateway chỉ chặn một route.

**Xử lý:** kiểm kê toàn bộ HTTP API endpoints/version, áp policy đồng nhất theo read scope, khóa đường direct backend, test bằng synthetic dataset. Không dùng CORS để gọi là authorization.

### 18.5. Case E — SLO thay đổi đột ngột khi một region mất scrape

**Bối cảnh:** Global error ratio nhìn tốt hơn dù region west mất metrics; query chỉ còn region east.

**Phân tích:** mất population của numerator/denominator làm KPI sai/khó diễn giải; không chỉ là vấn đề query AuthZ, mà là **tính toàn vẹn/đầy đủ dữ liệu**.

**Xử lý:** coverage checks theo expected source inventory, alert “observability degraded”, phân biệt missing data với zero traffic; query backend phải có đủ shards và HA dedup trước tổng hợp.

### 18.6. Case F — Remote write receiver mở trên mạng dùng chung

**Bối cảnh:** Receiver bật để nhận số liệu từ một collector nội bộ, nhưng endpoint được route cho toàn bộ cluster không có source identity checks.

**Phân tích:** client khác có thể ghi metric series không nằm trong hợp đồng, gây spoofing, cardinality tăng hoặc corruption logic (không nhất thiết TSDB physical corruption).

**Xử lý:** chặn network, xác thực senders, cấp quyền write đúng tenant, quotas/cardinality policing và báo động ingest anomalies. Nếu cần multi-tenant ingestion lớn, đánh giá backend được thiết kế cho mục tiêu ấy.

### 18.7. Case G — User được phép query nhưng query cost làm chậm alerts

**Bối cảnh:** Một dashboard query_range dài, step rất nhỏ, truy vấn hàng trăm nghìn series trong peak. Rule evaluations chậm, hệ thống monitoring không đáp ứng latency.

**Phân tích:** read access là quyền tiêu tài nguyên; Prometheus không tự cấp per-user CPU fair-share.

**Xử lý:** query cost/timeout/concurrency/response budgets, gateway per-principal rate limits, rule recording/preaggregation, high-cardinality instrumentation fix, query isolation. Không gán nhãn “tấn công” khi có thể do người dùng vô tình cấu hình panel sai.

### 18.8. Case H — Retention đã hết trên Prometheus, nhưng dữ liệu vẫn nằm trong backup

**Bối cảnh:** Đội đã bỏ token khỏi label, đợi TSDB local retention xóa sample; tuyên bố token bị xóa hoàn toàn.

**Phân tích:** Federation, remote storage, snapshot/backup, query logs và alert notifications có thể vẫn chứa giá trị cũ.

**Xử lý:** inventory từng bản sao và chính sách purge phù hợp, đánh giá incident/privacy obligation, rotate compromised secret, không chỉ dựa local retention. Báo cáo chính xác phạm vi đã xác minh.

## 19. Câu hỏi và bài tập tự kiểm tra

1. Theo mô hình tin cậy chính thức, người có HTTP access tới Prometheus có thể đọc phạm vi time series nào?
2. Vì sao Prometheus cơ bản không được coi là một TSDB đa tenant có per-series RBAC?
3. Phân biệt dashboard access, datasource query access và dataset authorization.
4. Nếu Grafana dashboard chỉ chứa `{team="payments"}`, điều gì ngăn người dùng truy vấn `{team="identity"}`?
5. Basic Auth của Prometheus có phân quyền `payments-reader` chỉ đọc metrics có `team=payments` không?
6. Basic Auth bảo vệ username/password bằng cơ chế gì trên đường truyền khi chỉ dùng HTTP?
7. Tại sao cần TLS khi dùng Basic Auth qua network?
8. Flag nào dùng để nạp Prometheus web config cho TLS/Basic Auth?
9. `prometheus.yml` và `web.yml` khác nhau về phạm vi cấu hình gì?
10. Tại sao hai usernames trong cùng `basic_auth_users` không đồng nghĩa hai query scopes?
11. Phân biệt AuthN, AuthZ và transport encryption trong một câu mỗi khái niệm.
12. Một reverse proxy có SSO nhưng không enforce per-series data policy thì có giải quyết multi-tenancy không?
13. Nếu proxy chặn `/api/v1/query` mà mở `/api/v1/query_range`, dữ liệu có còn lộ không?
14. Nếu proxy chặn hai query routes nhưng mở `/api/v1/labels`, những thông tin nào có thể lộ?
15. Vì sao chỉ chặn UI route không ngăn curl gọi HTTP API?
16. Grafana dashboard permission có thay datasource query permission không?
17. Những tính năng kiểm soát datasource/LBAC của Grafana có giống nhau ở mọi edition không?
18. Khi một người được quyền query Grafana datasource chung, credential đến Prometheus thường đại diện cho user hay Grafana service account?
19. Cần kiểm tra những đường bypass nào khi dựa vào gateway query?
20. Vì sao một gateway nối thêm matcher bằng string concatenation có thể không an toàn?
21. Nhãn `tenant=customer-a` trong series có chứng minh identity tenant của người ghi/đọc không?
22. Nếu nhiều tenants cùng một TSDB mà không có server-side query filtering, user hợp lệ có thể đổi PromQL để đọc tenant khác không?
23. Một recording rule đã tổng hợp theo team có tự chặn user query raw series trên cùng TSDB không?
24. Nếu tách Prometheus A/B riêng nhưng cho mọi user network access vào cả hai, data isolation đã hoàn chỉnh chưa?
25. Trong shared aggregate architecture, vì sao phải chỉ ingest allowlisted aggregates?
26. Những lợi ích và chi phí của tách Prometheus theo trust domain là gì?
27. `job` và `instance` do scrape target gắn thường có ý nghĩa gì?
28. Khi `honor_labels: false` và exporter có `job` trùng, label nào được ưu tiên?
29. Khi `honor_labels: true`, nguy cơ nào xuất hiện nếu exporter không đáng tin?
30. Vì sao bật honor=true cho federation source tin cậy có lý do khác bật nó cho mọi application exporter?
31. Người có quyền sửa service discovery metadata có thể tác động đến dữ liệu/labels Prometheus ra sao?
32. `metric_relabel_configs` drop một metric có làm exporter ngừng gửi nó trên HTTP scrape body không?
33. Sau khi thêm metric relabel drop, dữ liệu đã ingest trước đó có tự bị xóa không?
34. Vì sao Pushgateway phải được xem là một write surface dù Prometheus thường pull scrape?
35. Multi-target exporter như Blackbox có thể gây loại request rủi ro nào?
36. Sự khác nhau giữa `/api/v1/query` và `/api/v1/query_range`?
37. Ngoài sample values, những API nào có thể tiết lộ tên metric/labels/topology?
38. `/api/v1/status/config` có phải là nơi an toàn để đưa bất kỳ secret nào vào config field không?
39. Flag nào bật Prometheus TSDB admin API và thường mặc định ở trạng thái gì?
40. Flag nào cho phép HTTP reload/quit và tại sao không cấp cho dashboard viewer?
41. Remote-write receiver dùng endpoint nào và cần quyền đọc hay ghi?
42. OTLP receiver có thể tạo rủi ro giống remote write receiver không?
43. Vì sao CORS không phải cơ chế authorization cho curl/non-browser clients?
44. Khi có mutating endpoints, vấn đề CSRF được giải quyết tự động bởi vanilla Prometheus không?
45. Vì sao một query read-only vẫn có nguy cơ DoS?
46. `--query.max-concurrency` có tự chia công bằng theo mỗi user không?
47. `limit` trong HTTP API response có bảo đảm query engine không tốn nhiều tài nguyên trước đó không?
48. Giả sử query range 30 ngày với step 5s, có bao nhiêu evaluation timestamps (tính cả hai mốc)?
49. Nếu một label sinh ID mới cho mỗi request 1.000 RPS, có thể tạo bao nhiêu new series identities/phút?
50. Vì sao Kubernetes RBAC `get/list/watch pods` không tự phân quyền `/api/v1/query`?
51. Khi dùng NetworkPolicy, cần những điều kiện kỹ thuật nào để policy thực sự áp?
52. Vì sao `kubectl port-forward` phải được xét trong threat model?
53. Khi rotate scrape credentials trong HA pair, phải kiểm tra điều gì trên cả hai replicas?
54. Khi alert FIRING nhưng không có notification, phần nào của pipeline cần kiểm tra?
55. Có thể coi một metric label `user_email` đã được băm là an toàn theo mặc định không?
56. Trong lab, tại sao `sandbox_reader` nhận 200 cho cả payments và identity metric?
57. Trong lab, 401 khi không có credential chứng minh điều gì và không chứng minh điều gì?
58. Nếu người dùng đổi biểu thức thành `vector(1)` và nhận 200, có chứng minh họ có quyền đọc toàn bộ metrics không?
59. Điều gì khác nhau giữa data scope theo TSDB retention và data scope theo AuthZ?
60. Vì sao một snapshot hoặc backup có thể còn chứa dữ liệu dù metric bị drop trên exporter?
61. Khi một Prometheus dùng remote read hoặc federation, quyền đọc của user có thể lan đến đâu?
62. Những nguyên tắc nào cần kiểm tra nếu backend tương thích Prometheus API quảng cáo multi-tenancy?
63. Khi admin API được bật, có nên thử `delete_series` trên production để kiểm tra quyền không?
64. Tại sao service account của exporter không nên được cấp Kubernetes cluster-admin?
65. Nếu Prometheus bị lộ read-only endpoint nhưng không lộ credentials, sự cố bảo mật có thể là gì?
66. Khi một cluster/shard mất telemetry mà error ratio vẫn thấp, nên làm gì trước khi báo SLO tốt?
67. Điều gì phải được log tại gateway nếu cần audit xem ai đã query backend?
68. Làm sao bảo vệ chính query/audit logs khỏi lộ labels/PII?
69. Nêu các điều kiện chứng minh một data isolation boundary **không thể bị bỏ qua**.
70. Thiết kế một runbook xử lý việc một user ở team A truy vấn được raw metrics team B.

### Đáp án và hướng dẫn chấm

- **1–5.** (1) Toàn bộ time series queryable của Prometheus endpoint (và nhiều operational data), theo security model. (2) Không có native per-series RBAC trên TSDB cơ bản. (3) Dashboard resource vs quyền gửi query datasource vs policy data backend. (4) Chỉ cơ chế AuthZ/data isolation thực, không phải matcher trong dashboard. (5) Không.
- **6–10.** (6) Basic Auth chỉ Base64-encode credentials, không mã hóa đường truyền. (7) TLS bảo vệ credential và content. (8) `--web.config.file`. (9) Web listener TLS/auth vs scrape/rules/storage configuration. (10) Basic users có full web-server access theo enabled routes.
- **11–15.** (11) AuthN xác minh identity; AuthZ quyết định hành động/dataset; TLS mã hóa và xác thực kênh. (12) Không nếu mọi users vẫn query toàn TSDB. (13) Có, query_range cũng đọc dữ liệu. (14) Metric names, label keys/values, topology. (15) HTTP API vẫn có route riêng.
- **16–20.** (16) Không. (17) Không, phụ thuộc edition/version/config. (18) Thường một backend datasource credential do Grafana sử dụng, cần kiểm tra cách authenticate cụ thể. (19) Direct PodIP/Service/NodePort/port-forward, metadata/series/federation routes. (20) Bị vượt bằng cú pháp PromQL/vector operators hoặc không bao quát tất cả queries.
- **21–25.** (21) Không; label là dữ liệu. (22) Có nếu query API cho phép mọi series trong TSDB. (23) Không. (24) Chưa, còn thiếu network/auth boundaries. (25) Nếu nhập raw data thì shared aggregator trở thành kho dữ liệu nhạy cảm chung.
- **26–30.** (26) Tách TSDB query scope, đổi lại chi phí process/retention/administration. (27) Target scrape job/instance. (28) Target labels thắng, exporter labels trùng đổi `exported_*`. (29) Source giả mạo target identity. (30) Tin cậy federation source đã quản lý so với exporter không đáng tin.
- **31–35.** (31) Target selection/scrape labels và integrity. (32) Không, payload scrape đã được nhận rồi mới lọc. (33) Không, còn retention/backup. (34) Clients push/sửa/xóa metric groups. (35) Gửi outbound probe request tới đích do caller chọn, gây SSRF-like risk.
- **36–40.** (36) Instant query vs range/time series evaluations. (37) `/labels`, `/label/.../values`, `/series`, `/metadata`, status APIs. (38) Không; secret phải đặt đúng secret fields và bảo vệ file/HTTP access. (39) `--web.enable-admin-api`; mặc định off. (40) `--web.enable-lifecycle`; có reload/quit mutating operations.
- **41–45.** (41) `/api/v1/write` khi bật receiver, write/ingest. (42) Có, cần AuthN/quotas/ownership. (43) CORS là browser origin policy. (44) Không, Prometheus security model nêu không có built-in CSRF trên mutating endpoints. (45) Query có thể tốn CPU/RAM/IO hoặc kéo backend khác quá tải.
- **46–50.** (46) Không, giới hạn server-level. (47) Không, result limit không đồng nghĩa execution cost budget. (48) 518.401. (49) 60.000/phút trong giả định mỗi request tạo series mới. (50) Kubernetes API RBAC độc lập Prometheus HTTP query API.
- **51–55.** (51) CNI enforce, selectors match thực, ingress/egress đúng, không có bypass. (52) Có thể tạo tunnel truy cập backend không qua proxy. (53) Cả A/B đọc credential đúng, TLS verify, scrape/remote write còn khỏe. (54) Alertmanager network/routing/silence/inhibit/delivery. (55) Không; hash có thể bị dò và vẫn tạo series identity.
- **56–60.** (56) Cùng TSDB và Basic Auth không per-series ACL. (57) AuthN hoạt động, không chứng minh AuthZ theo dataset. (58) Không, chỉ chứng minh query engine thực thi biểu thức đơn giản. (59) Một cái giới hạn lịch sử data hiện có; một cái giới hạn identity được đọc. (60) Dữ liệu cũ được sao chép/lưu độc lập.
- **61–65.** (61) Tới các series/remote datasets mà query engine có thể truy cập theo integrations. (62) AuthN tenant identity, read/write/admin scope, metadata paths, bypass, quotas, audit. (63) Không, kiểm tra flags/read-only config và dùng sandbox/approved maintenance. (64) Quyền vượt xa read metrics, tăng blast radius. (65) Rò rỉ metric values/topology/metadata hoặc DoS từ queries.
- **66–70.** (66) Kiểm tra source coverage/expected inventory, đánh dấu observability degraded. (67) Identity, route, timestamp, status, cost/latency và correlation ID theo policy. (68) Scrub/retention/access control và bảo vệ storage/log channels. (69) Khóa mọi direct paths, enforce AuthZ mọi query/metadata endpoints, không chia shared credential quá quyền, negative tests. (70) Xác định scope và đường truy cập, chặn quyền và bảo toàn bằng chứng, sửa data boundary, test bypass, audit/purge theo policy.

### Ba bài tập ứng dụng

**Bài tập 1 — Phân quyền dùng một Prometheus:** Một nhóm đề xuất cấp hai Basic Auth users trên cùng instance và ghi `team` vào mọi time series. Hãy chứng minh bằng kịch bản lab mục 12 vì sao cách này **không** giới hạn quyền đọc của mỗi user, rồi đề xuất tối thiểu hai kiến trúc thay thế.

**Bài tập 2 — Tài nguyên query:** Một nhóm cho phép `query_range` tối đa 90 ngày, step 1 giây và không rate-limit theo user. Hãy lập kế hoạch kiểm soát query workload mà **không chạy query benchmark nguy hiểm trên production**, gồm rule evaluation SLO, memory ceilings, gateway quotas và cách giám sát.

**Bài tập 3 — Đường dữ liệu ngoài TSDB:** Một hệ thống xóa label chứa PII khỏi exporter. Hãy liệt kê mọi nơi phải kiểm tra (TSDB local, remote storage, federation, snapshots, query logs, alerts/notifications, exports) và viết thông báo incident trung thực về phạm vi xử lý đã xác nhận.

## 20. Tài liệu chính thức, nguồn tham khảo và kết luận

Tài liệu Prometheus/Grafana và Kubernetes thay đổi theo phiên bản. Hãy đối chiếu **version cụ thể đã triển khai**, đặc biệt khi sử dụng HTTP web config, tính năng query cost, remote-write/OTLP receiver và Grafana data source permissions/LBAC:

- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — giả định tin cậy, quyền HTTP đọc toàn time series, admin/lifecycle, exporter/Pushgateway, secrets, DoS, API/CSRF và Grafana.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) — `--web.config.file`, TLS server/client, bcrypt Basic Auth users và HTTP response headers.
- [Prometheus — Guide: Securing API and UI using Basic Auth](https://prometheus.io/docs/guides/basic-auth/) — tạo bcrypt hash, `web.yml`, thử 401/200.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `query`, `query_range`, `series`, `labels`, status APIs và admin operations.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — `--web.enable-admin-api`, `--web.enable-lifecycle`, receivers, query timeout/concurrency/sample limits.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `authorization`, `basic_auth`, `tls_config`, `remote_write`, `metric_relabel_configs`, `honor_labels`.
- [Prometheus — promtool commands](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `promtool check web-config` và kiểm chứng cấu hình.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]` và danh tính nguồn.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB local/remote/retention, yêu cầu bảo vệ data copies.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queue, durability và tác động remote write.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — labels hữu hạn, metric naming và tránh high cardinality.
- [Prometheus — Alertmanager security and concepts](https://prometheus.io/docs/alerting/latest/alertmanager/) — routing, silence/inhibition và notification endpoints.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — datasource permissions, edition-specific controls và LBAC.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/) — AuthN/TLS/credential quản lý datasource.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — policy ingress/egress và CNI enforcement.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — permissions Kubernetes API, Role/ClusterRole và ServiceAccounts.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — quản lý thông tin nhạy cảm trong workloads.

**Kết luận:** Mô hình tin cậy của Prometheus đặt trọng tâm vào sự khác nhau giữa **người được phép thay đổi cấu hình/runtime** và **người có khả năng đọc dữ liệu qua HTTP API**. Khi một user hoặc công cụ truy cập được query endpoint mà không có data isolation/authZ phù hợp, hãy coi họ có thể truy vấn **toàn bộ time series có sẵn với query engine**, kể cả series không xuất hiện trong dashboards của họ. **Basic Auth và TLS bảo vệ danh tính/đường truyền; chúng không tạo RBAC theo metric. Grafana dashboard permissions, label `team`/`tenant`, CORS và bộ lọc PromQL ở panel đều không thay thế server-side authorization**. Muốn bảo vệ dữ liệu giữa trust domains, phải **tách TSDB/tenant hoặc triển khai query boundary không thể bị bypass, có AuthN/AuthZ và negative tests**, đồng thời kiểm soát exporter/SD/relabeling, admin/ingest endpoints, secrets, cardinality/DoS, remote copies và audit. Một hệ thống giám sát an toàn không chỉ trả lời “Prometheus còn UP không?” mà phải chứng minh “**ai được xem, xem được cái gì, từ đường nào, và ai có thể làm thay đổi dữ liệu đó?**”
