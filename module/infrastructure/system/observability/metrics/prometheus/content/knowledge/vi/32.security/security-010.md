# Tách môi trường hoặc đối tượng sử dụng theo yêu cầu cách ly dữ liệu

## 1. Bài toán mở đầu: ba môi trường, hai nhóm người dùng và một Prometheus chung

Một nền tảng có ba môi trường phát triển, thử nghiệm và sản xuất:

~~~text
dev       → lập trình viên và công cụ CI thử metrics
staging   → kiểm thử tích hợp, thử recording/alerting rules
prod      → dữ liệu thật, SLI/SLO và cảnh báo vận hành
~~~

Để tiết kiệm chi phí, đội vận hành cho cả ba gửi metrics về một Prometheus. Dashboard Grafana sử dụng selector:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="dev"}[5m])
)
~~~

Một developer chỉ được cấp dashboard dev, nên đội vận hành cho rằng họ không thể đọc metrics production. Nhưng nếu developer có thể gửi truy vấn tùy ý tới **cùng datasource** hoặc truy cập **Prometheus HTTP API**, họ có thể bỏ matcher hoặc sửa thành:

~~~promql
http_requests_total{environment="prod"}
~~~

Không có cơ chế kiểm tra quyền theo từng series, Prometheus sẽ thực thi truy vấn trên **tập dữ liệu engine có quyền đọc**, không dựa vào danh sách dashboard mà người dùng đã được chia sẻ. Nhãn `environment` chỉ mô tả series; **nó không phải biên giới phân quyền**.

Vấn đề thứ hai xuất hiện khi một exporter dev tự xuất:

~~~text
http_requests_total{environment="prod",service="checkout"} 100000
~~~

Nếu quy trình tiếp nhận nhãn thiếu kiểm soát, nguồn dev có thể làm nhiễu chỉ số prod. Đây là sự cố **tính toàn vẹn (integrity)**, ngay cả khi không ai đọc trộm dữ liệu.

Bài học thuộc chương **Bảo mật** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bao quát vận hành Prometheus từ chuỗi thời gian, scrape, discovery/relabeling, PromQL, recording/alerting rules, local TSDB, Grafana đến hiệu năng và cardinality. Chủ đề tập trung vào **quyết định tách môi trường, đội nhóm và đối tượng sử dụng** khi mức tin cậy hoặc dữ liệu cần bảo vệ khác nhau.

### Mục tiêu học tập

Sau bài, học viên có thể:

1. Định nghĩa đúng **isolation domain**, **trust boundary**, **tenant** và **dataset** trong hệ thống metrics.
2. Phân biệt tách theo mục đích quản trị (labels, folders, views) với **cách ly dữ liệu được bảo đảm**.
3. Lập ma trận quyền đọc/ghi/cấu hình theo dev, staging, prod, SRE, product team và đối tượng bên ngoài.
4. Chọn kiến trúc Prometheus riêng theo môi trường/team, một backend đa tenant có enforcement, hoặc lớp tổng hợp cho dữ liệu được duyệt.
5. Thiết kế quyền cho **scrape source, TSDB, HTTP query API, Grafana data sources, recording/alerting rules, federation và remote write**.
6. Giải thích vì sao Kubernetes namespace/labels, Grafana folders và PromQL matchers **không tự thực hiện per-series authorization**.
7. Giữ an toàn khi phối hợp Prometheus Operator, ServiceMonitor/PodMonitor, Secret/RBAC, NetworkPolicy và Ingress.
8. Phân biệt **HA replication**, **target sharding** và **data isolation**; tránh chuyển cấu trúc sai mục đích.
9. Thực hành lab hai Prometheus riêng và một aggregator chỉ lưu **allowlisted aggregate metrics**, đồng thời nhận ra lab chưa phải hệ thống AuthZ hoàn chỉnh.
10. Xây kế hoạch migration, xác minh negative access tests, kiểm tra truy vấn không đủ population và runbook xử lý rò rỉ dữ liệu.

## 2. Các thuật ngữ cần thống nhất trước khi chọn kiến trúc

### 2.1. Environment là nhãn vận hành, không tự là vùng bảo mật

- **Development (dev):** dữ liệu giả lập hoặc có độ nhạy thấp, biến động nhanh, nhiều thử nghiệm.
- **Staging:** dữ liệu và workload gần production; có thể dùng dữ liệu được sao chép/ẩn danh, cần policy riêng.
- **Production (prod):** phục vụ nghiệp vụ thật, có thể chứa thống kê nhạy cảm, thông tin topology, labels tenant/customer.

Một metric `environment="prod"` không chứng minh sample phát sinh từ môi trường prod. Nếu exporter hoặc nhãn Kubernetes do user dev kiểm soát, giá trị này có thể là **thông tin tự khai báo**.

### 2.2. Tenant, team và đối tượng sử dụng

Một **tenant** là thực thể có chính sách dữ liệu và quyền truy cập tương đối độc lập. Tenant có thể là:

- Khách hàng tổ chức trong dịch vụ SaaS.
- Một business unit có yêu cầu pháp lý/kiểm soát riêng.
- Nhóm sản phẩm có dữ liệu telemetry nhạy cảm.
- Môi trường prod và non-prod nếu tài khoản/trust boundary khác nhau.

**Team** là tổ chức sở hữu; team không luôn đồng nghĩa tenant. Ví dụ team platform có thể quản lý hạ tầng nhiều tenants nhưng **không cần** quyền đọc raw metric chứa thông tin khách hàng. **User** là human hoặc service account; quyền user cần đi qua một **authorization policy** có thể kiểm chứng.

### 2.3. Dataset và tính đầy đủ dữ liệu

Dataset là tập time series/queryable historical data có mặt ở một query engine hoặc backend. Cùng metric name `http_requests_total` có thể tồn tại trong nhiều TSDB khác nhau; một truy vấn local chỉ thấy phần của TSDB đó.

**Isolation** giải quyết ai được đọc/ghi/sửa; **completeness** giải quyết truy vấn có đủ nguồn để mô tả SLI toàn hệ thống. Một kiến trúc tách các TSDB rất chặt có thể bảo mật tốt nhưng khiến dashboard toàn công ty tính thiếu dữ liệu nếu không có tầng chia sẻ được duyệt.

### 2.4. Bốn thuộc tính bảo mật cần cân nhắc đồng thời

| Thuộc tính | Câu hỏi | Ví dụ rủi ro |
| --- | --- | --- |
| Confidentiality — bí mật | Ai có thể **đọc** metrics/metadata/alerts? | Dev query được sản lượng kinh doanh prod |
| Integrity — toàn vẹn | Ai có thể **ghi hoặc làm sai** dữ liệu/rules? | Exporter dev giả nhãn prod |
| Availability — sẵn sàng | User/tenant có thể làm **quá tải** tầng chung không? | Query range lớn gây OOM |
| Compliance/governance | Ai chịu trách nhiệm retention, audit, deletion? | Sao chép raw telemetry sang backend ngoài vùng cho phép |

Chỉ dùng TLS không tự giải quyết authorization. Chỉ chia network không kiểm soát ai có credentials. Chỉ ẩn dashboard không ngăn HTTP API query.

### 2.5. “Isolation” có nhiều mức độ

~~~text
Mức 0   Nhãn environment/team trong cùng TSDB
         → Phân nhóm logic, không có AuthZ per-series

Mức 1   Grafana folder/dashboard + datasource permissions
         → Kiểm soát UI và quyền dùng datasource theo edition/cấu hình

Mức 2   Query gateway áp AuthN/AuthZ trên mọi API và chặn bypass
         → Enforcement ở đường truy vấn, cần thiết kế chặt

Mức 3   TSDB/Prometheus riêng cho mỗi trust domain + network/credentials
         → Dữ liệu thô không nằm chung queryable dataset

Mức 4   Backend đa tenant được hỗ trợ + tenant identity/quotas/audit
         → Phân vùng logic trong một hệ thống lưu trữ, phải chứng thực triển khai
~~~

Các mức không nhất thiết là “càng cao càng tốt” trong mọi trường hợp; chúng là **các kiểu ranh giới khác nhau**. Một backend đa tenant cấu hình sai có thể kém an toàn hơn hai TSDB riêng được khóa network đúng. Chọn theo yêu cầu, khả năng vận hành và kiểm chứng.

## 3. Bắt đầu từ yêu cầu dữ liệu, không bắt đầu bằng số lượng Prometheus

### 3.1. Phân loại dữ liệu trước khi đặt rule truy cập

| Mức dữ liệu minh họa | Ví dụ | Người đọc được phép |
| --- | --- | --- |
| Public/approved aggregate | Availability chung đã duyệt, không tiết lộ tenant | Audience được công bố |
| Internal operational | CPU, disk, số pods, 5xx theo service | SRE và owner ứng dụng |
| Confidential business | Doanh số, số giao dịch, queue depth theo khách | Team sở hữu, một số SRE |
| Restricted | Thống kê theo đối tượng cụ thể, identifiers nhạy cảm | Principal tối thiểu theo chính sách |
| Secret — không nên thành metric | Access token, password, API key, email raw | **Không ingest vào metrics** |

Một số doanh nghiệp coi cả số request theo khách hàng là bí mật. Việc một metric được gọi là “observability” không làm mất phân loại dữ liệu.

### 3.2. Ma trận quyền cho ba môi trường và bốn vai trò

| Principal | Dev raw | Staging raw | Prod raw | Shared aggregates | Rules/TSDB admin |
| --- | --- | --- | --- | --- | --- |
| Dev team | Có theo team | Có khi được cấp | **Không mặc định** | Có nếu approved | Không |
| QA tester | Có khi cần | Có theo project | Không mặc định | Theo policy | Không |
| Service on-call | Có theo owner | Có theo owner | Có cho service được giao | Có | Rules giới hạn, không TSDB admin |
| Platform SRE | Theo trách nhiệm | Theo trách nhiệm | Theo incident scope/break-glass | Có | Có theo quy trình kiểm soát |
| Executive/reporting | Không | Không | Không | **Chỉ tập KPI đã duyệt** | Không |
| CI/CD service account | Ghi/tạo config dev theo namespace | Deploy có kiểm soát | Chỉ pipeline prod được duyệt | Không cần query raw | Least privilege |

Ma trận này là **mẫu yêu cầu**, không phải cơ chế có sẵn trong Prometheus. Cần ánh xạ mỗi ô thành network, identity, backend AuthZ và luồng dữ liệu thực.

### 3.3. Câu hỏi phê duyệt isolation boundary

Trước khi chọn kiến trúc, ghi rõ:

1. Ai là **data owner** và data steward?
2. Ai có thể tạo hoặc sửa exporter/ServiceMonitor và labels nguồn?
3. Ai được gửi **PromQL tùy ý**, gọi `/series`/`/labels`, xem alerts và rules?
4. Có yêu cầu ngăn **cross-team/cross-customer** query ngay cả khi user biết metric names không?
5. Có cần **global SLI** hoặc chỉ báo liên môi trường? Kết quả có phải aggregate không thể suy ra dữ liệu nhạy cảm không?
6. RTO/RPO, HA, retention, data residency và audit áp cho mỗi domain thế nào?
7. User có thể dùng `kubectl port-forward`, truy cập Pod IP, Service, Ingress khác để bỏ gateway không?
8. Remote write/federation/backup đưa dữ liệu đi đâu, dưới identity nào?
9. Một tenant thực hiện query nặng hoặc gửi metric cardinality cao có ảnh hưởng tenant khác không?
10. Nếu thu hồi user/tenant credential, làm sao chứng minh đường đọc đã bị khóa?

Không biết câu trả lời thì không thể kiểm chứng isolation, bất kể sơ đồ kiến trúc trông có nhiều màu/namespace.

## 4. Threat model: tách ai khỏi ai, ở đường nào?

### 4.1. Những đường đọc cần xem là một hệ thống

~~~mermaid
flowchart LR
    A["Human / Grafana user"] --> G["Grafana UI / datasource"]
    B["API client / service account"] --> Q["Query gateway"]
    G --> Q
    Q --> P["Prometheus / TSDB"]
    P --> F["Federation / shared aggregator"]
    P --> R["Remote storage"]
    P --> AM["Alertmanager / notifications"]
    K["Kubectl port-forward / direct network"] -. "bypass nếu cấp sai" .-> P
    F --> C["Shared dashboards"]
    R --> C
~~~

Một người không được phép có thể thấy dữ liệu từ:

- Prometheus `/api/v1/query` và `/api/v1/query_range`.
- Metadata: `/api/v1/labels`, `/api/v1/label/.../values`, `/api/v1/series`, `/api/v1/metadata`.
- `/federate`, remote-read-compatible endpoints hoặc Grafana datasource khác.
- Alert annotations chứa label values/URLs, Alertmanager API, notification history.
- Snapshots, remote storage, logs, backups hoặc exported reports.

Thiết kế phải chặn **mọi đường đọc tương ứng** cho người không có quyền. Chặn `/graph` hay ẩn panel không phải đủ.

### 4.2. Những đường ghi cần được kiểm soát

~~~text
Exporters /metrics
    ↓ scrape + service discovery + relabeling
Prometheus TSDB ← recording rules / remote-write receiver (nếu bật)
    ↓ remote write / federation
Long-term backend / aggregates
~~~

Người sở hữu exporter có thể đưa metric family hoặc label value mới; người sửa service discovery/relabeling có thể làm target biến mất hoặc gắn nhãn sai; người sửa recording rule có thể làm sai SLI/alerts. Hãy tách quyền `metrics.read`, `metrics.write`, `rules.manage`, `config.manage` và `tsdb.admin`.

### 4.3. Ba ca điển hình

**Ca A — Developer truy vấn production.** Một Prometheus duy nhất có `environment=dev/prod` và cùng query credentials. Việc sửa matcher đủ lấy prod series. Giải pháp là **server-side AuthZ trên query path** hoặc tách TSDB/auth scope, không phải hardcode matcher trong dashboard.

**Ca B — Exporter staging mạo danh prod.** Người sửa exporter hoặc nhãn Kubernetes đặt `environment=prod`, gây sai dashboards/recordings. Giải pháp là **trusted source identity**, gắn môi trường từ discovery hoặc deployment được quản trị và tách scrape boundaries, không tin mọi label tự khai.

**Ca C — Shared aggregator lộ raw data.** Regional Prometheus đúng ranh giới, nhưng federation `match[]` chọn mọi metric đưa vào central TSDB dùng chung. Giải pháp là allowlist **recorded aggregates đã review**, không cho user gọi `/federate` nguồn trực tiếp và không thu raw series ngoài policy.

## 5. Khi nào chỉ cần nhãn, khi nào phải tách hệ thống?

### 5.1. Nhãn phù hợp khi mọi người cùng trust domain

Nếu toàn bộ users được phép đọc cùng dataset, labels có giá trị vận hành:

~~~promql
# Dev chỉ là phạm vi truy vấn tiện lợi.
sum by (service) (
  rate(http_requests_total{environment="dev"}[5m])
)

# Production.
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Trong trường hợp đó, một TSDB chung có thể đơn giản, giảm overhead. Nhưng cần thừa nhận: **người có quyền query tùy ý có thể đổi matcher**. Chỉ nên dùng khi không có yêu cầu ngăn cross-environment reading hoặc khi một boundary khác thực thi nó.

### 5.2. Bắt buộc cách ly mạnh hơn khi trust domain khác

Các dấu hiệu phải cân nhắc tách:

- Dev/staging users **không được xem** raw production metrics.
- Khách hàng A không được xem metrics khách hàng B, kể cả khi biết tên metric.
- Data residency, retention hoặc regulatory controls khác nhau.
- Teams được tự tạo exporters/metrics và không tin cậy lẫn nhau về nội dung.
- Quyền quản trị rules/config/alerting phải tách biệt.
- Một tenant high cardinality/query cost có thể làm sập monitoring của tenant khác.
- Secret/credential scope và incidents phải được giới hạn blast radius.

Không nên trộn data rồi hy vọng dashboard permissions bù được cho source isolation thiếu từ đầu.

### 5.3. Cách ly nhiều chiều

Một kiến trúc thường phải tách **cùng lúc nhiều chiều**:

| Chiều | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Environment | dev/staging/prod | Dev có thể đọc hoặc ghi sang prod không? |
| Team/domain | payments, identity, platform | Team khác có thể xem raw business metrics không? |
| Tenant/customer | customer-a/customer-b | Backend có tenant AuthZ thật không? |
| Region/residency | eu/asia/us | Dữ liệu được chuyển qua vùng nào? |
| Privilege | reader, on-call, admin | Ai đổi labels, rules, retention, TSDB? |
| Retention | 7/30/365 ngày | Backup và long-term copies có cùng policy không? |
| Operational capacity | small/large workloads | Một nhóm có thể gây noisy neighbor không? |

**Một Prometheus riêng cho mỗi team** chưa đủ nếu team dùng chung query backend mà backend không phân quyền. **Một backend đa tenant** cũng chưa đủ nếu tenant header do client tự ghi và không được identity proxy validate.

## 6. Kiến trúc A: Prometheus và TSDB riêng cho mỗi vùng tin cậy

### 6.1. Đặt một TSDB tại từng environment

~~~mermaid
flowchart TB
    DEV["Dev exporters"] --> PD["Prometheus DEV"]
    STG["Staging exporters"] --> PS["Prometheus STAGING"]
    PROD["Production exporters"] --> PP["Prometheus PROD"]
    PD --> DD[("DEV TSDB")]
    PS --> DS[("STAGING TSDB")]
    PP --> DP[("PROD TSDB")]
    UD["Developers"] --> GD["Dev identity gateway"]
    US["QA testers"] --> GS["Staging identity gateway"]
    UP["Prod on-call"] --> GP["Prod identity gateway"]
    GD --> PD
    GS --> PS
    GP --> PP
~~~

Mỗi Prometheus giữ **storage directory/volume riêng**, scrape targets theo policy tương ứng, dùng ServiceAccount/credentials riêng và được truy cập qua query entrypoint riêng. Quyền đọc dev chỉ truy cập dataset **không chứa series production**; đây là thuộc tính quan trọng hơn tên `dev` trong mọi metric label.

### 6.2. Chia host, cluster hay namespace?

| Hình thức | Lợi ích | Điều chưa đủ để đảm bảo |
| --- | --- | --- |
| Containers cùng host, TSDB riêng | Tiện lab, thao tác dễ | Không tách host/kernel/network; cần giới hạn truy cập |
| Pods khác Kubernetes namespaces | Quản lý RBAC/secrets dễ hơn | Namespace không ngăn HTTP Pod-to-Pod nếu chưa có NetworkPolicy |
| Node pools khác nhau | Giảm noisy-neighbor tài nguyên | Không phải query authorization |
| Kubernetes clusters khác nhau | Cách ly control plane/service discovery/roles tốt hơn | Có thể vẫn nối chung Grafana/remote backend |
| Cloud projects/accounts khác nhau | IAM/network/billing/secrets tách rõ | Federation/cross-account access vẫn phải kiểm soát |

Đừng khẳng định “đã tách namespace” đồng nghĩa “developer không đọc được Prometheus prod”. **Từng entrypoint HTTP** và quyền gọi từ Kubernetes API vẫn phải được kiểm tra.

### 6.3. Cấu hình scrape tối giản minh họa sự tách biệt

Prometheus dev:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    environment: dev
    metrics_domain: team-web-dev

scrape_configs:
  - job_name: web-dev
    static_configs:
      - targets: ["web-dev-exporter.dev.svc.cluster.local:8080"]
~~~

Prometheus prod:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    environment: prod
    metrics_domain: team-web-prod

scrape_configs:
  - job_name: web-prod
    static_configs:
      - targets: ["web-prod-exporter.prod.svc.cluster.local:8080"]
~~~

Đây là cấu hình **mô tả** các nguồn khác nhau, không có network auth/SSL hoàn chỉnh. `external_labels` được áp dụng ở một số đường external communication (federation/remote write/alerts), **không nhất thiết** xuất hiện trên raw series khi query local Prometheus. Đừng lấy `external_labels.environment` làm ACL. Các exporter còn có thể tự xuất nhãn `environment`, vì vậy cần contract xử lý trùng nhãn và thiết kế source authority.

### 6.4. Đặt quyền đọc tại endpoint tương ứng

~~~text
developer token → dev.example.internal:443  → DEV Prometheus
developer token → prod.example.internal:443 → DENY

oncall-prod token → prod.example.internal:443 → PROD Prometheus
oncall-prod token → dev.example.internal:443  → theo policy
~~~

Các đường mở quyền phải là **server-side**: mTLS/OIDC/Basic Auth ở đúng mức, network allowlist, IAM/Kubernetes RBAC và data classification. Một user có token dev nhưng đi vòng bằng `kubectl port-forward` tới prod Prometheus vẫn là lỗi boundary nếu họ đọc được dataset prod.

### 6.5. Một dữ liệu, nhiều workloads không tương đương một user có quyền mọi thứ

Đội SRE có thể cần xem mọi cụm trong incident, nhưng không nên cấp chung một static credential toàn quyền cho tất cả developers. Thiết kế:

- Human access qua identity provider, nhóm/role rõ.
- Service account theo ứng dụng, không dùng shared global admin token.
- Quyền production tạm thời theo incident hoặc break-glass được ghi lại.
- Audit truy vấn tại gateway hoặc backend có identity, với kiểm soát chính query logs.
- Tokens rotate/revoke được mà không phải chỉnh hàng chục dashboards thủ công.

### 6.6. Nhược điểm của cách ly bằng nhiều Prometheus

Tách TSDB là giải pháp đơn giản về mặt security reasoning, nhưng tăng:

- CPU/RAM/Head/WAL/disk/retention/storage management.
- Số cấu hình scrape/rules và cảnh báo sức khỏe cần bảo trì.
- Phức tạp của global SLI, service discovery và cross-environment dashboards.
- Rủi ro drift rules/labels giữa các môi trường.
- Bảo mật nhiều endpoints/Secret rotations.

Đánh giá tổng chi phí so với rủi ro dữ liệu. Không cần **một Prometheus cho mỗi user** nếu các users thuộc cùng trust domain và backend AuthZ đã giải quyết đầy đủ.

## 7. Kiến trúc B: một backend đa tenant có AuthZ ở lớp truy vấn và ghi

### 7.1. Khi nào nên cân nhắc?

Nếu có hàng trăm tenants, nhiều clusters và nhu cầu retention/query tập trung, tách một Prometheus/TSDB cho mỗi tenant có thể quá đắt hoặc khó vận hành. Khi đó cân nhắc hệ thống **multi-tenant metrics backend** có:

1. Identity được xác thực ở đường **ingestion** và đường **query**.
2. Mỗi tenant có dataset logic riêng.
3. Quyền read, write, delete/admin và rule management tách đúng.
4. Quotas và resource limits theo tenant, giảm noisy-neighbor.
5. Logs/audit và retention/data residency policy.
6. Tính nhất quán trên endpoints truy vấn, metadata, histograms/exemplars, rules/alerts và long-term blocks.

Các hệ thống như Grafana Mimir/Cortex hoặc dịch vụ metrics backend được quản lý có các cơ chế đa tenant riêng. **Không mặc định tất cả sản phẩm PromQL-compatible đều có cùng semantics**, hoặc cứ thêm header tenant là an toàn.

### 7.2. Mô hình identity phải đi từ nguồn tin cậy

~~~mermaid
flowchart LR
    U["Human/workload"] --> ID["Identity gateway (OIDC/mTLS)"]
    ID --> AUTH{"Policy: tenant + action + dataset"}
    AUTH -->|"Permit"| BACK["Tenant-aware metrics backend"]
    AUTH -->|"Deny"| DEN["403 / blocked"]
    BACK --> TA[("Tenant A")]
    BACK --> TB[("Tenant B")]
~~~

Điểm quan trọng là **tenant identity được gắn bởi lớp được tin cậy**, dựa trên principal đã xác thực. Nếu client Internet có thể tự đặt `X-Scope-OrgID: tenant-b` (một header được một số backend dùng) mà không qua gateway xác thực/ghi đè header, họ có thể mạo danh tenant khác.

Không để header tên nào đó trở thành “mật khẩu” chỉ vì backend dùng nó để route dữ liệu. Mọi request phải gắn với identity thực và policy, có khả năng kiểm chứng.

### 7.3. Kiểm tra cả ghi và đọc

Một sơ đồ sai:

~~~text
Client A ──(tự đặt tenant=b)──> write receiver → tenant B dataset
                                           ↑
                             Query API tách rất kỹ
~~~

Dù query AuthZ tốt, client ghi sai tenant có thể gây **data poisoning** và tạo alert giả. Cần:

- AuthN sender và allowlist tenant mapping.
- Kiểm tra labels nguồn và metric families có nguy cơ giả mạo.
- Quotas samples/s, active series, bytes và request rate theo khả năng backend.
- Theo dõi reject/429/remote write backlog để tránh mất metrics.
- Source attribution ở audit, không chỉ trên labels tự khai.

### 7.4. Đừng tự khẳng định backend đã an toàn khi chưa thử

| Phép thử | Kỳ vọng |
| --- | --- |
| User A query metric của A | Cho phép |
| User A query metric duy nhất của B | Từ chối hoặc trả dataset A không chứa B |
| User A gọi `/series`/`/labels` chứa B | Không lộ metadata B |
| Sender A ghi sang tenant B | Từ chối ở write/auth boundary |
| User A thay tenant header | Identity gateway ghi đè/từ chối |
| Một admin token bị mất | Có thể thu hồi, audit và giảm blast radius |
| User A mở expensive query | Quota bảo vệ tenant khác |
| User A query via Grafana vs direct backend | Kết quả policy nhất quán |

Phân biệt **HTTP 403** và **query success nhưng vector rỗng**: cả hai có thể phù hợp tùy kiến trúc, nhưng phải chắc vector rỗng do **policy/data partition**, không do sample/retention không tồn tại. Dùng metric synthetic chỉ có ở tenant B để test.

### 7.5. Quyền admin không được gộp với quyền xem

Một người có quyền query metrics không nên mặc nhiên được sửa tenant routing, đọc token receiver, thay rules/silences, xóa dữ liệu tenant khác, sửa retention hoặc audit logs. Backend đa tenant thường có control-plane roles khác data-plane operations. Dùng IAM/RBAC product-specific, không tự suy từ nhãn `tenant` trên samples.

## 8. Kiến trúc C: chỉ chia sẻ dữ liệu tổng hợp đã được duyệt

### 8.1. Bài toán

Team A và B không được xem raw metrics của nhau. Nhưng một nhóm điều phối muốn xem tổng availability và traffic của **dịch vụ chung**. Nếu mở query trên cả hai raw TSDB, họ có thể thấy dữ liệu không cần thiết.

Một phương án:

~~~mermaid
flowchart TB
    PA["Prometheus A: raw A"] --> RA["Recording metrics A được duyệt"]
    PB["Prometheus B: raw B"] --> RB["Recording metrics B được duyệt"]
    RA -->|"federation selector allowlist"| S["Shared aggregate Prometheus"]
    RB -->|"federation selector allowlist"| S
    S --> DS["Shared Grafana datasource"]
    UA["Users team A"] --> PA
    UB["Users team B"] --> PB
    UV["Approved viewers"] --> DS
~~~

Mỗi source vẫn lưu raw data riêng; aggregator chỉ lưu **approved derived series**, và chỉ aggregator được cấp quyền truy vấn cho audience chung.

### 8.2. Recording rule tại nguồn với nhãn hữu hạn

Giả sử metric raw:

~~~text
http_requests_total{
  service="checkout",
  route="/api/orders/{id}",
  status="200",
  pod="checkout-7f9a",
  tenant="customer-a"
}
~~~

Để chia sẻ tổng lưu lượng theo service (không theo tenant/pod/route):

~~~yaml
groups:
  - name: approved-shared-kpis
    rules:
      - record: shared:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
      - record: shared:http_errors:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
~~~

Các metrics này là **Gauge tốc độ/s**, không phải Counters để chạy `rate()` lần nữa; chúng được đánh giá định kỳ và ghi thành series mới.

**Cảnh báo:** chỉ bỏ label `tenant` không đảm bảo đủ quyền riêng tư. Nếu service chỉ phục vụ một khách hàng, hoặc total traffic/transactions là bí mật, số aggregate vẫn có thể nhạy cảm hoặc dễ suy ra tenant. Cần review classification và áp quy tắc công bố aggregates có đủ population theo chính sách.

### 8.3. Chọn allowlist qua federation

Trên aggregator tin cậy:

~~~yaml
scrape_configs:
  - job_name: approved-federation
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="shared:http_requests:rate5m"}'
        - '{__name__="shared:http_errors:rate5m"}'
    static_configs:
      - targets:
          - team-a-prometheus.internal:9090
          - team-b-prometheus.internal:9090
~~~

`match[]` là danh sách **metric selectors**, không phải expression. Hai `match[]` là hợp của tập series. `honor_labels: true` giữ nhãn nguồn khi target scrape labels xung đột, nhưng đòi upstream là Prometheus đáng tin.

Đây là **bộ lọc thu thập ở aggregator**, không phải biện pháp khóa `/federate` ở source. Nếu người ngoài vẫn gọi được source `/federate` với selector rộng, họ có thể cố lấy nhiều series hơn. Bảo vệ source API network/AuthN/AuthZ và chỉ cho aggregator approved scrape client truy cập.

### 8.4. Rủi ro double count khi source có HA replicas

Nếu mỗi domain có hai HA replicas cùng thu thập dataset và cả hai cùng được federate:

~~~text
HA replica a: shared:http_requests:rate5m = 200
HA replica b: shared:http_requests:rate5m = 200
~~~

thì naive `sum(shared:http_requests:rate5m)` có thể thành 400 thay vì 200. `sum without(replica)` **không tự dedup**. Cần HA-aware query/backend, chọn nguồn logical có failover, hoặc một approved aggregate publisher có cơ chế dedup.

**Federation không tự có HA sample dedup**. Không mở rộng toàn bộ raw dataset bằng cách thêm tất cả HA targets mà chưa xem identity/coverage.

### 8.5. Tính SLI từ tổng tử số và mẫu số, không lấy trung bình các tỷ lệ

Giả sử:

| Domain | Requests | 5xx | Error ratio |
| --- | ---: | ---: | ---: |
| A | 100 | 10 | 10% |
| B | 900 | 1 | 0,111% |
| Tổng | 1.000 | 11 | **1,1%** |

Trung bình hai tỷ lệ \((10\%+0{,}111\%)/2\approx5{,}06\%\) **không đúng** vì traffic volumes khác nhau.

Ở shared layer (sau khi đã chọn logical series đúng một lần):

~~~promql
sum(shared:http_errors:rate5m)
/
sum(shared:http_requests:rate5m)
~~~

Tỷ lệ phải có data completeness check theo nguồn. Nếu B biến mất khỏi federation và chỉ A còn metrics, biểu thức vẫn trả **10%**, không phải 1,1% của hệ thống trước outage. Tùy số liệu, mất nguồn có thể làm SLI tốt giả hoặc xấu giả. Gắn tình trạng **observability degraded**, không tự xem missing source là 0.

### 8.6. Bảo vệ đường đi outbound

Khi gắn federation hoặc remote write mới:

1. Đánh giá có được gửi metrics từ prod sang dev/ngoài vùng dữ liệu không.
2. Xác minh TLS/mTLS và credentials cho scrape client/receiver.
3. Kiểm tra endpoint/IP/trust domain người nhận và retention của receiver.
4. Kiểm tra label policy ở cả raw, recorded và alert outputs.
5. Kiểm tra risk aggregate có thể bị tái định danh/vi phạm chính sách.
6. Kiểm tra HA/dedup, time resolution/cadence, completeness, capacity và query cost.
7. Lập rollback/cutoff và data deletion plan cho bản sao tạo ra.

Không coi nhãn `shared` trong metric name là tuyên bố dữ liệu đã được phê duyệt. Approval phải đến từ data owner và policy thực.

## 9. Grafana: người xem dashboard khác người có quyền query dữ liệu

### 9.1. Ba quyền không được nhập làm một

~~~text
Folder/Dashboard permission: ai mở được dashboard này?
Data source permission:      ai query được endpoint/datasource này?
Backend data authorization:  endpoint có giới hạn dataset theo principal/tenant?
~~~

Một team có dashboard riêng là **quy ước trình bày**. Nếu người dùng được quyền gửi PromQL tùy ý qua datasource đang kết nối Prometheus chung, họ có thể sửa hoặc bỏ các label matchers. Trong Grafana, khả năng quản lý datasource permissions và label-based access controls phụ thuộc edition/version/plan và cách cấu hình. Không suy một folder permission là per-series security.

### 9.2. Ma trận datasource được phép

| Người dùng | Datasource dev | Datasource staging | Datasource prod | Datasource aggregate |
| --- | --- | --- | --- | --- |
| Developer | Query team dev | Theo yêu cầu | Deny | Approved |
| Tester | Theo yêu cầu | Query staging | Deny | Approved |
| Product on-call | Theo owner | Theo owner | Query approved prod scope | Approved |
| Executive | Deny | Deny | Deny | Query approved aggregates |
| Platform SRE | Theo nhiệm vụ | Theo nhiệm vụ | Break-glass/audit | Approved |

**Thử nghiệm quan trọng:** đăng nhập bằng tài khoản có quyền ít nhất, thử **chọn datasource khác** và query một metric synthetic duy nhất chỉ ở prod. Không dùng số liệu production nhạy cảm làm test probe nếu không có ủy quyền. Một user có thể không thấy datasource trong UI nhưng vẫn truy cập HTTP API khác; phải test backend.

### 9.3. Credential lưu trong Grafana có thể có quyền rộng hơn user

~~~text
User → Grafana session → Grafana backend
                            ↓ datasource secret
                         Prometheus API
~~~

Nếu Grafana dùng một credential đọc toàn bộ Prometheus, query của user có thể chạy với quyền **của credential datasource**, không phải quyền thấp hơn của user ở Prometheus. Cần phân quyền **ai được query datasource nào** và **backend policy trên dataset**. Không để tất cả teams dùng chung một admin token và hi vọng Grafana dashboard filters tự bảo vệ.

### 9.4. Grafana Organizations và Folders

Tách các Grafana organizations/folders có thể giúp:

- Quản lý users/teams và datasource inventory.
- Tách dashboards, alerts, provisioned objects.
- Hạn chế nhầm dashboard giữa dev/prod.
- Áp quy trình phê duyệt theo owner.

Nhưng nó **không tự tách** TSDB, remote storage hoặc access URL của Prometheus. Nếu hai organizations vẫn dùng cùng backend credentials và users có direct backend access, raw data có thể còn bị đọc chéo.

### 9.5. Direct URL và truy vấn ngoài Grafana

Không coi việc “tắt nút Explore” là một security boundary. Các đường còn phải kiểm tra:

- Prometheus HTTP API trực tiếp từ VPN/cluster/desktop.
- Grafana query API từ tokens/session user được cấp.
- Prometheus datasource URLs trong app configuration.
- Query API ở aggregator hoặc remote backend được tái sử dụng.
- Kubernetes port-forward/exec/Secrets theo RBAC.

Chỉ báo phù hợp là **request trái quyền bị từ chối hoặc backend chỉ chứa dataset đã được phép**, bất kể giao diện người dùng nào gửi request.

### 9.6. Datasource provisioning phải được review như cấu hình bảo mật

Nếu CI/Helm provisioning tạo:

~~~yaml
apiVersion: 1
datasources:
  - name: prod-metrics
    type: prometheus
    access: proxy
    url: https://prod-prometheus.internal.example
    isDefault: false
    editable: false
~~~

thì đây là **skeleton** để minh họa mapping, không có authentication đầy đủ. `editable: false` có thể ngăn users tùy ý sửa config trên UI theo quyền, nhưng không chứng minh họ không thể query datasource. Phải cấp credentials qua secret provisioning (không commit), xem quyền datasource thực tế và kiểm soát network backend.

## 10. Kubernetes và Prometheus Operator: làm rõ ranh giới được chọn

### 10.1. Kubernetes namespace khác Prometheus query authorization

Kubernetes namespace giúp tách objects, RBAC, quotas và policies. Nhưng nếu Prometheus nằm trong namespace `monitoring` mà Service/Ingress mở trên toàn cluster, Pod từ namespace `dev` có thể vẫn gọi được API trừ khi có NetworkPolicy/authorization phù hợp.

~~~text
Kubernetes RBAC → quyền đọc/sửa objects qua Kubernetes API
Prometheus HTTP → quyền query metrics qua một web server
~~~

Hai hệ thống quyền **khác nhau**. Một người không được `kubectl get secret -n prod` vẫn có thể đọc metric `prod_secret_related_metric` nếu nó bị ingest vào Prometheus queryable dataset và HTTP endpoint bị mở.

### 10.2. Ví dụ Prometheus CR cho nguồn production

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: prod-prometheus
  namespace: observability-prod
spec:
  replicas: 2
  serviceAccountName: prometheus-prod
  serviceMonitorSelector:
    matchLabels:
      observability-scope: prod
  serviceMonitorNamespaceSelector:
    matchLabels:
      metrics-boundary: prod
  podMonitorSelector:
    matchLabels:
      observability-scope: prod
  podMonitorNamespaceSelector:
    matchLabels:
      metrics-boundary: prod
  ruleSelector:
    matchLabels:
      observability-scope: prod
  ruleNamespaceSelector:
    matchLabels:
      metrics-boundary: prod
~~~

**Đây là skeleton của selector policy**, không phải manifest deploy đầy đủ; phần cấu hình storage/retention/limits, images, Prometheus Operator version, RBAC/TLS/rules cần được bổ sung theo nền tảng. Ví dụ cho thấy Prometheus prod chỉ **chọn những CRs match labels và namespaces đã định nghĩa**, nếu Operator được cấp watch permissions tương ứng.

**Điểm an ninh:** việc dùng Kubernetes labels làm selectors không làm nhãn bất biến. Người có quyền sửa **namespace labels hoặc metadata.labels của ServiceMonitor/PodMonitor** có thể làm thay đổi tập CR được chọn. Cần RBAC/admission policy/owner kiểm soát nhãn `metrics-boundary` và `observability-scope`.

### 10.3. Ví dụ ServiceMonitor trong namespace prod được duyệt

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-prod
  namespace: checkout-prod
  labels:
    observability-scope: prod
spec:
  namespaceSelector:
    matchNames:
      - checkout-prod
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
~~~

Giả sử Kubernetes Namespace `checkout-prod` có `metrics-boundary=prod`. Prometheus CR chọn ServiceMonitor qua **hai tầng**:

1. `serviceMonitorNamespaceSelector` của Prometheus chọn namespace chứa ServiceMonitor.
2. `serviceMonitorSelector` của Prometheus chọn metadata labels của chính ServiceMonitor.

Sau đó **`ServiceMonitor.spec.namespaceSelector`** và `spec.selector` chọn **Kubernetes Services**, hoàn toàn khác selectors trên Prometheus CR. Nếu người triển khai nhầm hai tầng này, Prometheus prod có thể scrape ít targets hoặc sai target scope; nếu một user có quyền sửa ServiceMonitor/namespaceSelector rộng, blast radius tăng.

### 10.4. PrometheusRule cũng mang rủi ro cross-environment

Ví dụ Prometheus prod dùng:

~~~yaml
ruleSelector:
  matchLabels:
    observability-scope: prod
ruleNamespaceSelector:
  matchLabels:
    metrics-boundary: prod
~~~

Một team dev có quyền tạo PrometheusRule nhưng không có quyền gắn label `observability-scope=prod` **phải được chặn** ở admission/RBAC policy nếu label đó quyết định trust. Kubernetes metadata labels tự nó không biết “người viết có quyền claim prod hay không”. Một CR bị chọn có thể thêm alert giả, recording metric trùng hoặc query đắt.

Không mở `ruleSelector: {}` hoặc `ruleNamespaceSelector: {}` trong production chỉ để chữa một rule không được chọn mà không xem đầy đủ phạm vi; selector rỗng có thể mở quá rộng theo semantics Operator.

### 10.5. NetworkPolicy giới hạn ai truy cập endpoint production

Một policy ingress minh họa, phải điều chỉnh theo labels/CNI thật:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-prod-query-gateway
  namespace: observability-prod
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
              kubernetes.io/metadata.name: prod-query-gateway
      ports:
        - protocol: TCP
          port: 9090
~~~

**Đây không phải policy có thể copy nguyên vào production.** Cần chứng minh CNI enforce NetworkPolicy, `podSelector` match Pods thật, traffic từ operator/config-reloader/probes và federation đúng, cách Ingress/LoadBalancer/port-forward đi qua network, và có các policies egress thích hợp.

NetworkPolicy chặn đường mạng, không tự xác thực user qua gateway hoặc thực hiện per-series AuthZ cho những người đã qua gateway.

### 10.6. RBAC cho Kubernetes API

Xem các quyền như:

~~~text
pods/get,list,watch
pods/portforward
pods/exec
services/get,list
secrets/get,list
servicemonitors/create,patch,update
podmonitors/create,patch,update
prometheusrules/create,patch,update
prometheuses/patch,update
~~~

Người có thể `pods/portforward` hoặc `pods/exec` trong namespace production có thể có cách **tiếp cận HTTP endpoint hoặc Secret** không qua ingress policy. RBAC phải kiểm tra các subresources đó; đừng chỉ xem quyền đọc Pods.

Đối với service discovery, cấp Prometheus ServiceAccount **ít quyền nhất** để discover targets trong namespaces cho phép, thay vì cluster-admin. Quyền của Operator và Prometheus process có thể khác nhau; cả hai cần review.

### 10.7. Secrets và credentials riêng theo môi trường

~~~text
dev scrape token       ≠ prod scrape token
dev Grafana credential ≠ prod Grafana credential
dev remote write key   ≠ prod remote write key
admin token            ≠ read-only query token
~~~

Dùng Kubernetes Secrets hoặc secret manager được phê duyệt, mount read-only với file ownership/quyền phù hợp, rotate/revoke được. Không đưa token vào metric labels, `external_labels`, Git Helm values hoặc alert annotations.

Nếu HA có hai replicas, credential rollout phải đảm bảo **cả hai replicas** nhận/can authenticate sau rotation; có hai Pods Ready không chứng minh cả hai scrape thành công.

### 10.8. ResourceQuota không phải data access control

Namespace ResourceQuota/LimitRange và CPU/memory quotas giúp giảm rủi ro resource contention, nhưng **không ngăn** dev query dữ liệu prod nếu HTTP route vẫn mở. Ngược lại, data AuthZ tốt không ngăn một tenant query hợp lệ nhưng quá đắt; cần query budgets, rate limits và TSDB capacity.

### 10.9. Tách cụm không giúp nếu remote destination bị nhập làm một

Bạn có thể có Kubernetes clusters dev/prod tách hoàn toàn, nhưng cả hai remote write tới cùng backend với một tenant identity/key chung. Khi ấy backend có thể chứa **cả datasets trong cùng query scope**, xóa lợi thế dữ liệu được tách ở nguồn.

Kiểm tra toàn tuyến:

~~~text
Source cluster → ServiceAccount → scrape TSDB
              → remote write sender identity → receiver tenant
              → long-term storage → query/auth scope → Grafana
~~~

Một bước sai có thể mở lại đường dữ liệu bị cấm.

## 11. HA và sharding không tự đồng nghĩa data isolation

### 11.1. HA replicas cùng một dataset

~~~mermaid
flowchart LR
    T["Production targets"] --> A["prod-prometheus-a"]
    T --> B["prod-prometheus-b"]
    A --> TA[("TSDB A")]
    B --> TB[("TSDB B")]
    TA --> Q["HA-aware query"]
    TB --> Q
~~~

Hai bản sao này **đều chứa dữ liệu prod**. Nếu developer có quyền query một trong chúng, việc dùng HA **không làm dữ liệu an toàn hơn theo quyền đọc**. HA bảo vệ availability; nó có thể làm tăng số nơi dữ liệu tồn tại (hai volumes, remote copies).

### 11.2. Sharding chia targets theo công suất

~~~text
shard0 → production targets subset A
shard1 → production targets subset B
~~~

Một user có quyền query cả hai shards có thể đọc **hợp** datasets. Một user chỉ được vào shard0 có thể không đọc shard1 — nhưng đó là hậu quả topology, không phải một **authorization policy bền vững** nếu targets được tự động tái phân hoạch giữa shards. Target sharding thay đổi khi capacity/migration, nên không dùng shard IDs thay tenant permission.

### 11.3. Topology \(S\) shards × \(R\) replicas

Nếu có \(S=3\) shards và \(R=2\) replicas mỗi shard:

\[
N_{\text{Prometheus}}=S\cdot R=6.
\]

Mỗi logical target thuộc một shard nhưng được hai replicas cùng scrape. Tổng số bản metric có thể nhân theo \(R\), phải có HA dedup khi query. **Không tạo một per-tenant boundary chỉ vì có sáu Prometheus processes.**

### 11.4. Kết hợp isolation với HA/sharding đúng mục tiêu

Ví dụ:

~~~text
Trust domain PROD
  ├─ Shard 0: replica a + replica b
  └─ Shard 1: replica a + replica b

Trust domain DEV
  ├─ Shard 0: replica a + replica b
  └─ Shard 1: replica a + replica b
~~~

Giữ **prod và dev tách ở lớp trust domain trước**. Bên trong mỗi domain, chọn số shards/replicas theo capacity/availability. Nếu một global query tier cần xem cả dev/prod, chỉ giao cho principal được phép và đảm bảo policy/HA dedup/data completeness.

### 11.5. Alertmanager và ruler cũng cần ranh giới

Rủi ro khi dùng một Alertmanager chung:

- Alert labels/annotations chứa internal service, tenant hoặc cluster identifiers.
- Người có quyền xem Alertmanager UI/API có thể xem alerts thuộc nhiều teams.
- Một user có quyền tạo silences/modify routes có thể ảnh hưởng incidents của team khác.
- Alert receiver gửi data đến nhóm không được phép do routing labels sai.

Tùy yêu cầu, tách Alertmanager theo trust domains, hoặc dùng platform có role/tenant controls và bảo vệ endpoints. PrometheusRule/ThanosRuler phải chạy trong query scope đúng, không dùng một global rule đánh giá trên partial/unauthorized dataset.

## 12. Capacity, noisy-neighbor và chi phí vận hành isolation

### 12.1. Một backend chung không nhất thiết phù hợp mọi tenant

Ngay khi AuthZ đúng, một tenant có thể:

- Gửi nhiều samples/s hoặc labels có cardinality rất cao.
- Chạy query_range nhiều ngày với step rất nhỏ.
- Tạo recording rules đắt gây missed evaluation.
- Làm remote write receiver queue, compaction hoặc disk I/O quá tải.

Vì vậy isolation còn cần **resource quotas** hoặc capacity tách biệt. Nếu một backend không hỗ trợ quotas theo tenant, có thể cần sharding/instance riêng theo nhóm tải lớn hoặc query gateway rate limits.

### 12.2. Những chỉ số cần theo dõi theo nguồn

~~~promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(prometheus_tsdb_head_series_created_total[5m])

rate(process_cpu_seconds_total[5m])

process_resident_memory_bytes

scrape_duration_seconds

scrape_samples_scraped
~~~

Self-metric names/labels phụ thuộc phiên bản; xác minh `/metrics` thực trước khi xây rule. Với một Prometheus đơn đã gộp nhiều môi trường, self-metrics của process cho biết **tổng tải**, không tự bóc được chi phí theo tenant. Cần dùng metadata/ingest accounting backend nếu muốn chargeback/tenant quotas.

### 12.3. Dự báo số bản dữ liệu

Giả sử 2 environments, mỗi environment 500.000 active series logic, mỗi domain có 2 HA replicas:

~~~text
DEV:   500.000 ×2 = 1.000.000 copies series qua hai TSDB
PROD:  500.000 ×2 = 1.000.000 copies series qua hai TSDB
Tổng:  2.000.000 copies series (chưa tính aggregator/remote backend)
~~~

Đây là **phép đếm copies giữa TSDBs**, không phải số unique logical series sau dedup. RAM/disk/CPU không đơn giản tỷ lệ tuyến tính vì còn Go runtime, WAL, compaction, queries, labels, retention và load distribution.

### 12.4. Tiêu chí capacity admission

Trước khi cho một nhóm mới dùng chung backend:

1. Dự báo active series, samples/s và churn theo metric schemas.
2. Giới hạn cardinality từ nguồn (không dùng raw user/request IDs).
3. Đánh giá query QPS/range/step và alert/rule evaluation budgets.
4. Kiểm tra quotas/limits tương ứng backend/version.
5. Kiểm tra disk retention và chi phí sao chép HA/remote storage.
6. Fault-inject một nguồn quá tải ở staging để xem tenant khác có còn SLO không.

Không tạo nhãn vô hạn hoặc query gây DoS trên production để “test isolation”. Dùng synthetic load bị giới hạn ở sandbox.

## 13. Lab Docker Compose: hai TSDB độc lập, chỉ chia sẻ một metric tổng hợp

### 13.1. Mục tiêu và giới hạn của lab

Lab giúp người học nhìn thấy **ranh giới dữ liệu vật lý** và **ranh giới query access** là hai khái niệm khác nhau:

- `dev-prom` có metric private chỉ xuất hiện trong TSDB dev.
- `prod-prom` có metric private chỉ xuất hiện trong TSDB prod.
- Cả hai ghi một metric `shared:health:score` được duyệt ở ví dụ.
- `shared-prom` chỉ scrape **metric tổng hợp được allowlist** qua `/federate`.
- Query trên `shared-prom` không có hai private metrics.
- Nếu người dùng local vẫn được gọi trực tiếp **dev/prod URLs**, họ có thể xem private metric tương ứng; vì vậy lab **không tự cung cấp** AuthN/AuthZ production.

Tất cả số liệu là **synthetic constants**, không dùng secret/customer data, không scrape ứng dụng thật. Không bật admin/lifecycle/remote-write receiver APIs. Chạy trên máy thử có Docker Compose và CPU/RAM đủ cho ba Prometheus processes.

~~~mermaid
flowchart TB
    DR["rules dev: private-dev + approved KPI"] --> D["dev-prom / TSDB dev"]
    PR["rules prod: private-prod + approved KPI"] --> P["prod-prom / TSDB prod"]
    D -->|"federate allowlist shared metric"| S["shared-prom / TSDB shared"]
    P -->|"federate allowlist shared metric"| S
    S --> U["Shared query: only approved KPI"]
    H["Local host tester"] -->|"Only in sandbox"| D
    H -->|"Only in sandbox"| P
~~~

**Không nhầm:** đường từ host tester đến cả dev/prod trong lab có chủ đích để học viên kiểm tra dữ liệu. Production phải thay bằng AuthN/AuthZ, network/tenant policies hoặc phân chia endpoint theo trust domain thật.

### 13.2. Cấu trúc sáu tệp

~~~text
isolation-lab/
  compose.yaml
  dev.yml
  dev-rules.yml
  prod.yml
  prod-rules.yml
  shared.yml
~~~

Không cần Python exporter, Go binary, OpenTelemetry Collector hay ứng dụng phụ. Mọi recorded metrics được tạo từ `vector()` để tránh network phụ thuộc dữ liệu thật.

### 13.3. File `dev.yml`

~~~yaml
global:
  evaluation_interval: 10s
  scrape_interval: 15s
  external_labels:
    environment: dev
    source: dev-prom

rule_files:
  - /etc/prometheus/dev-rules.yml

scrape_configs: []
~~~

Prometheus dev chỉ đánh giá recording rules và ghi TSDB riêng. `external_labels.environment`/`source` sẽ đi cùng samples trong federation theo semantics truyền thống, giúp aggregator phân biệt nguồn; query local không nhất thiết có những labels đó trên raw recordings.

### 13.4. File `dev-rules.yml`

~~~yaml
groups:
  - name: dev-private-and-approved
    interval: 10s
    rules:
      - record: lab_dev_private_jobs
        expr: vector(7)
        labels:
          classification: internal
          owner: dev-team
      - record: shared:health:score
        expr: vector(1)
        labels:
          service: sample-web
~~~

`lab_dev_private_jobs=7` là một Gauge synthetic, không đại diện business customers hay request counts thực. `shared:health:score=1` chỉ là tín hiệu được **giả định đã phê duyệt** trong bài học, chưa phải metric SLI có ngữ nghĩa production. Metric name `shared:health:score` là recorded metric, giữ các nguồn riêng biệt bằng external labels.

### 13.5. File `prod.yml`

~~~yaml
global:
  evaluation_interval: 10s
  scrape_interval: 15s
  external_labels:
    environment: prod
    source: prod-prom

rule_files:
  - /etc/prometheus/prod-rules.yml

scrape_configs: []
~~~

### 13.6. File `prod-rules.yml`

~~~yaml
groups:
  - name: prod-private-and-approved
    interval: 10s
    rules:
      - record: lab_prod_private_jobs
        expr: vector(99)
        labels:
          classification: restricted
          owner: prod-team
      - record: shared:health:score
        expr: vector(1)
        labels:
          service: sample-web
~~~

Ở nguồn prod, có Gauge `lab_prod_private_jobs=99`, một series private. Hai sources dùng cùng tên approved KPI nhưng external labels `environment` và `source` khác. Trong một hạ tầng thật, yêu cầu privacy phải được xem xét cả trên metric aggregate, không chỉ trên tên `shared`.

### 13.7. File `shared.yml`

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: approved-federation
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="shared:health:score"}'
    static_configs:
      - targets: ["dev-prom:9090", "prod-prom:9090"]
~~~

Shared Prometheus **không** chọn `lab_dev_private_jobs` hay `lab_prod_private_jobs`. Nếu bạn thay `match[]` thành selector rộng, bài lab sẽ mất mục đích isolation của shared dataset; không triển khai thay đổi ấy ở môi trường thật mà chưa được duyệt.

`honor_labels: true` được dùng vì source là Prometheus trusted, để giữ nhãn `environment`, `source` và các labels business không bị thay bởi target `job`/`instance` của federation scrape. Nó **không** làm sample authentication, tenant isolation hay HA dedup.

### 13.8. File `compose.yaml`

~~~yaml
services:
  dev-prom:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/dev.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./dev.yml:/etc/prometheus/dev.yml:ro
      - ./dev-rules.yml:/etc/prometheus/dev-rules.yml:ro
      - tsdb-dev:/prometheus
    networks: [dev-net]
    ports:
      - "127.0.0.1:19090:9090"

  prod-prom:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prod.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prod.yml:/etc/prometheus/prod.yml:ro
      - ./prod-rules.yml:/etc/prometheus/prod-rules.yml:ro
      - tsdb-prod:/prometheus
    networks: [prod-net]
    ports:
      - "127.0.0.1:19091:9090"

  shared-prom:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/shared.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./shared.yml:/etc/prometheus/shared.yml:ro
      - tsdb-shared:/prometheus
    networks:
      - dev-net
      - prod-net
    ports:
      - "127.0.0.1:19092:9090"
    depends_on:
      - dev-prom
      - prod-prom

networks:
  dev-net: {}
  prod-net: {}

volumes:
  tsdb-dev: {}
  tsdb-prod: {}
  tsdb-shared: {}
~~~

**Ba TSDB volumes độc lập**, không dùng shared writable WAL/Head. Hai Docker networks minh họa separation: dev và prod sources không cùng nằm trên một Docker bridge; shared aggregator có hai network interfaces để scrape từng nguồn. Tuy nhiên tất cả containers và ports đều trên **một Docker host**, và host có thể truy cập cả ba endpoints qua loopback — **không coi Docker network topology này là security isolation hoàn chỉnh**.

Trong production cần pin image versions/digests, AuthN/TLS, network egress/ingress policy và secrets. `latest` chỉ làm ví dụ dễ đọc; các behavioral details có thể thay đổi theo image.

### 13.9. Khởi động và kiểm tra config

~~~bash
docker compose up -d
docker compose ps

docker compose exec dev-prom \
  promtool check config /etc/prometheus/dev.yml
docker compose exec prod-prom \
  promtool check config /etc/prometheus/prod.yml
docker compose exec shared-prom \
  promtool check config /etc/prometheus/shared.yml

docker compose logs --tail=60 dev-prom
docker compose logs --tail=60 prod-prom
docker compose logs --tail=60 shared-prom
~~~

Port mapping:

~~~text
DEV:    http://127.0.0.1:19090
PROD:   http://127.0.0.1:19091
SHARED: http://127.0.0.1:19092
~~~

`depends_on` quyết định thứ tự khởi động, không đảm bảo Prometheus sources đã Ready hoặc đã chạy recording rule đủ samples. Nếu federation lúc đầu `up=0`, kiểm tra logs/targets rồi đánh giá sau một số scrape intervals; không ép thay config theo suy đoán.

### 13.10. Bước A — Xác nhận TSDB dev chỉ có dữ liệu dev

Trên http://127.0.0.1:19090, query:

~~~promql
lab_dev_private_jobs

lab_prod_private_jobs

shared:health:score
~~~

Kỳ vọng lần lượt **7**, **vector rỗng**, và **1** sau evaluation. Trên dev server, query `lab_prod_private_jobs` rỗng **vì TSDB dev không có metric ấy**, không phải vì có một ACL theo metric đang chặn quyền.

### 13.11. Bước B — Xác nhận TSDB prod chỉ có dữ liệu prod

Trên http://127.0.0.1:19091:

~~~promql
lab_prod_private_jobs

lab_dev_private_jobs

shared:health:score
~~~

Kỳ vọng **99**, **vector rỗng**, và **1**. Cùng source principle: backend này không có dev metric trong TSDB của nó. Từ host lab, bạn vẫn truy cập được **cả hai URLs**; đây không phải chứng minh dev reader bị chặn query prod.

### 13.12. Bước C — Shared chỉ thấy metrics trong allowlist

Trên http://127.0.0.1:19092:

~~~promql
shared:health:score
~~~

Kỳ vọng có **hai series**, ví dụ:

~~~text
{environment="dev",source="dev-prom",service="sample-web"} 1
{environment="prod",source="prod-prom",service="sample-web"} 1
~~~

Các labels `job`/`instance` có thể vẫn hiện theo semantics federation/target labels; đừng buộc output phải đúng ba labels được in. Kiểm tra danh tính nguồn:

~~~promql
count by (environment, source) (
  shared:health:score
)
~~~

Kỳ vọng **1 series** cho dev và **1 series** cho prod.

Tiếp tục:

~~~promql
lab_dev_private_jobs

lab_prod_private_jobs
~~~

Cả hai **phải rỗng** trên Shared. Vì `match[]` chọn **chỉ** `shared:health:score`, hai metrics private không được ingest vào TSDB aggregator. Cần kiểm tra các rule files/scrape jobs khác nếu lab được điều chỉnh.

### 13.13. Bước D — Sức khỏe federation khác quyền riêng tư

Trên Shared:

~~~promql
up{job="approved-federation"}

sum(up{job="approved-federation"})
~~~

Kỳ vọng **2** federation targets UP khi cả dev/prod source Prometheus đều reachable. Nhưng:

- `up=1` không chứng minh tất cả raw metrics của từng source là đúng.
- `up=1` không chứng minh allowed aggregate đã đạt privacy review.
- `up=1` không chứng minh người dùng trực tiếp không đọc được dev/prod; lab còn host ports.
- `up=1` chỉ nói scrape HTTP endpoint đáp ứng thành công trong lần gần nhất.

Đừng đánh đồng **source health**, **coverage** và **authorization**.

### 13.14. Bước E — Chứng minh data isolation không phải identity authorization

Học viên đang ngồi trên host lab có thể query:

~~~bash
# Cả ba endpoints đều để mở trên loopback cho mục đích kiểm chứng.
curl --get 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=lab_dev_private_jobs'

curl --get 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=lab_prod_private_jobs'

curl --get 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=lab_prod_private_jobs'
~~~

Kỳ vọng:

~~~text
DEV URL:    query dev private → có value 7
PROD URL:   query prod private → có value 99
SHARED URL: query prod private → vector rỗng
~~~

**Diễn giải chính xác:** Shared TSDB đã **giới hạn dữ liệu được nhập**. Tuy nhiên host user chưa được gắn identity/role, có thể truy cập cả hai nguồn. Muốn chứng minh người của dev **bị cấm** query prod, cần cấu hình và thử **AuthN/AuthZ/network boundary** khác. Không viết kết quả lab thành “người dev bị từ chối 403” khi thực tế chưa hề có gateway.

### 13.15. Bước F — Thử mất một nguồn, không gọi đó là privacy violation

Trên lab cô lập:

~~~bash
docker compose stop prod-prom
~~~

Sau vài lượt scrape, Shared:

~~~promql
up{job="approved-federation"}

count by (environment) (
  shared:health:score
)
~~~

`up{instance="prod-prom:9090"}` có thể chuyển 0; số samples của `environment="prod"` dần ngừng cập nhật và sau lookback/staleness không còn xuất hiện trong instant vector. `environment="dev"` có thể vẫn còn.

**Kết luận:** một nguồn biến mất làm Shared mất một phần population; query vẫn có data dev không có nghĩa SLI liên môi trường đủ. Không điền 0 cho prod nếu tình trạng thực là No data. Khởi động lại:

~~~bash
docker compose start prod-prom
~~~

Với named volume giữ lại, Prometheus prod vẫn có local historical samples nhưng có khoảng trống khi process ngừng. Không có cơ chế tự backfill federation mọi samples đã bỏ lỡ.

### 13.16. Bước G — Dọn lab

~~~bash
docker compose down
~~~

Lệnh này thông thường **không xóa named volumes**. Nếu cần xóa dữ liệu synthetic, phải xác nhận Compose project/volumes là disposable và tuân theo quy trình nội bộ; không đưa lệnh xóa TSDB/WAL của production vào runbook lab.

### 13.17. Bảng kết quả cần lưu

| Test | Dev TSDB | Prod TSDB | Shared TSDB |
| --- | --- | --- | --- |
| `lab_dev_private_jobs` | 7 | Rỗng | Rỗng |
| `lab_prod_private_jobs` | Rỗng | 99 | Rỗng |
| `shared:health:score` | 1 | 1 | Hai series có labels khác nhau |
| Prod source stopped | Không ảnh hưởng local dev | Ngừng tạo samples mới | Prod aggregate dần mất |
| Host local user được query? | Có | Có | Có |
| Có AuthZ theo user? | **Không** | **Không** | **Không** |

**Kết luận lab:** ba Prometheus độc lập có thể tách raw datasets và chỉ chia sẻ approved metrics. Nhưng muốn cách ly **đối tượng sử dụng** thật sự, phải bổ sung identity/permission/network policies; lab chỉ xác minh dữ liệu nằm ở đâu, không chứng minh multi-tenant AuthZ đã hoạt động.

## 14. Migration: từ Prometheus chung sang các vùng dữ liệu được bảo vệ

### 14.1. Tình trạng ban đầu và mục tiêu

Giả sử:

~~~text
Hiện tại:
  Single Prometheus TSDB
    ├── env=dev
    ├── env=staging
    └── env=prod

Mục tiêu:
  DEV Prometheus/TSDB      → dev callers, dev data
  STAGING Prometheus/TSDB  → QA callers, staging data
  PROD Prometheus/TSDB     → prod on-call, prod data
  SHARED aggregates        → approved users/data only
~~~

Đổi Grafana datasource URL **không tự chuyển** historical data sang TSDB mới, cũng không tự thu hồi quyền xem dữ liệu cũ trên Prometheus chung. Khi migration, nguy cơ rò rỉ lớn nhất có thể nằm ở **cả nguồn cũ và các bản sao**, chứ không chỉ kiến trúc mới.

### 14.2. Giai đoạn 0 — Inventories và data mapping

Trước thay đổi:

1. Lấy danh sách metric families và labels có thể nhạy cảm; **không export toàn bộ dữ liệu raw** nếu không cần.
2. Xác định mỗi scrape target thuộc trust domain nào theo owner được tin cậy, không chỉ giá trị nhãn tự khai.
3. Liệt kê ServiceMonitor/PodMonitor/SD sources và quyền người có thể sửa chúng.
4. Xác định recording/alerting rules hiện dùng input từ nhiều environments.
5. Lập bảng Grafana datasources, dashboards, Alertmanager routes và query API clients.
6. Liệt kê federation, remote write/read, backups/snapshots, query caches và long-term storage.
7. Chốt classification, residency, retention, access matrix và RTO/RPO.
8. Chụp baseline series/s, scrape sample counts, CPU/RAM/IOPS và query/alert SLO.

Đầu ra giai đoạn này phải là **sơ đồ dữ liệu và quyền truy cập**, không chỉ danh sách pods.

### 14.3. Giai đoạn 1 — Dựng nguồn đích cô lập

- Tạo Prometheus TSDB/retention riêng cho dev, staging, prod.
- Gắn ServiceAccounts, Secrets, query endpoints, network policies tương ứng.
- Chỉ cho mỗi instance scrape targets trong domain được duyệt.
- Tách remote-write receiver tenant/destination và credentials.
- Tạo recording/alerting rules per-domain với owner rõ.
- Giới hạn quyền thay ServiceMonitor/PrometheusRule/Prometheus CR.
- Tạo monitoring độc lập để phát hiện một collector hay gateway bị down.

**Không** dùng một shared writable TSDB volume cho nhiều Prometheus để “giữ lịch sử”; mỗi Prometheus process phải có WAL/Head/blocks riêng.

### 14.4. Giai đoạn 2 — Dual run có kiểm soát

Chạy hệ cũ và hệ mới song song để so:

~~~text
Old: single Prometheus   ← targets dev+staging+prod
New: dev/staging/prod    ← mỗi nơi targets đã phân hoạch
~~~

Rủi ro:

- Exporters có thêm scrape HTTP requests.
- Nếu old và new cùng remote write vào một backend với labels không phân biệt, gây duplicate samples hoặc sai KPI.
- Nếu old/new cùng chạy alert rules, có thể duplicate notifications.
- Khi query gộp cả old/new có thể double-count.
- Old Prometheus vẫn là **kho raw data chung** và cần giữ khóa truy cập ngay cả khi users đã chuyển sang new dashboards.

Phải có source identity, alert routing và query cutover strategy rõ. Không publish global SLI từ cả nguồn cũ và mới cùng lúc nếu chưa dedup.

### 14.5. Giai đoạn 3 — Chuyển quyền query và dashboards

1. Tạo data sources dev/staging/prod riêng, credentials/tenant identities riêng.
2. Map dashboards sang đúng datasource theo owner và môi trường.
3. Đưa shared dashboards sang aggregate-only datasource.
4. Xác minh **negative tests**: developer không query được prod, executive không query được raw metrics.
5. Xác minh tất cả query paths qua UI/API/port-forward/remote/backend.
6. Kiểm tra service account CI/jobs không giữ quyền cũ.
7. Thu hồi quyền query Prometheus chung cho người dùng không còn cần.
8. Không tuyên bố migration thành công chỉ vì dashboards hiển thị đẹp.

### 14.6. Giai đoạn 4 — Giữ lịch sử đúng chính sách

Prometheus mới bắt đầu ghi samples từ thời điểm được bật; nó không tự tải toàn bộ lịch sử của Prometheus cũ. Các chiến lược:

- Giữ legacy Prometheus **quarantine/read-only access** đến khi retention hết, chỉ cấp người có quyền lịch sử.
- Dùng long-term backend cho phép query historical data theo **policy đã định**, không chia sẻ credential gộp.
- Nếu migrate/copy blocks theo công cụ được hỗ trợ, cần duy trì ownership/provenance, tránh đưa dữ liệu prod vào dev store.
- Đối chiếu timestamps, labels, Counter resets và schema changes xuyên cutover.
- Hạn chế snapshots/backups/exports của legacy TSDB, có purge/retention theo data classification.

**Chuyển nhãn** `environment` hoặc `tenant` là thay đổi **time-series identity** khi giá trị đó là một sample label; chart lịch sử có thể bị chia đoạn. Không tự sửa live blocks/WAL để đổi labels.

### 14.7. Giai đoạn 5 — Cắt hệ cũ và rollback

Một rollback được duyệt phải ghi rõ:

- Người nào được phục hồi quyền query legacy?
- Có tạo lại một shared dataset trái policy không?
- Dữ liệu đã đẩy vào backend mới có thể thu hồi/đảo lại không?
- Recording/alerts có bị thiếu hoặc đếm đôi sau rollback không?
- Traffic/sample coverage có đủ nếu tắt một nguồn?

Nếu rollback cần mở lại quyền raw prod cho dev, đó không phải “rollback kỹ thuật vô hại”; cần **phê duyệt bảo mật riêng**.

### 14.8. Một timeline minh họa

| Mốc | Hoạt động | Điều kiện chuyển bước |
| --- | --- | --- |
| T0 | Inventory/data classification | Owner/permissions/retention được phê duyệt |
| T1 | Tạo stores/cấu hình ingress/auth | Test AuthN/network và policy trước ingest |
| T2 | Dual run có cô lập | Raw scrape data đúng, không double-count |
| T3 | Canaries query/alert | Positive + negative tests PASS |
| T4 | Chuyển dashboards/callers | Không bypass qua legacy/direct URL |
| T5 | Khóa quyền legacy | Audit/credential revocation PASS |
| T6 | Kết thúc retention/cleanup | Data-copy inventory và deletion confirmation |

Đây là một **trình tự**, không phải cam kết thời lượng hay lịch có thể áp dụng nguyên xi cho mọi tổ chức.

## 15. Security verification: phải có cả kiểm thử được phép và bị cấm

### 15.1. Thiết kế một bộ synthetic fixtures

Trong môi trường test có AuthZ thực, tạo ba metrics **không chứa dữ liệu thật**:

~~~text
lab_dev_only_marker{scope="dev"}      11
lab_prod_only_marker{scope="prod"}    22
lab_shared_approved_marker            33
~~~

Đặt chúng ở đúng stores/tenants. Việc query metric không tồn tại (rỗng) chỉ chứng minh không có series tại thời điểm đó, **không đủ** chứng minh policy chặn nếu người dùng có đường đọc khác. Cần test kết hợp request tới **đúng endpoint của store còn giữ series**.

### 15.2. Ma trận positive/negative tests

| Identity + entrypoint | Query | Kỳ vọng |
| --- | --- | --- |
| Dev credential → dev query | `lab_dev_only_marker` | Có value 11 |
| Dev credential → prod query | `lab_prod_only_marker` | **Denied** |
| Prod on-call → prod query | `lab_prod_only_marker` | Có value 22 |
| Executive → shared query | `lab_shared_approved_marker` | Có value 33 |
| Executive → prod query | `lab_prod_only_marker` | **Denied** |
| Dev → prod `/series` | `match[]=lab_prod_only_marker` | **Denied**, không lộ series metadata |
| Dev → prod `/labels` | Không có query expression | **Denied** theo policy |
| Sender dev → prod write endpoint | Synthetic dev series | **Denied** |
| Admin → approved maintenance API | Theo change ticket | Cho phép có audit |
| Unauthenticated → bất kỳ protected query | — | 401/403 tùy gateway |

Nếu backend multi-tenant trả **200 và empty vector** đối với series ngoài tenant, đó có thể là behavior đúng **khi tenant A query engine thực sự không thể nhìn tenant B**. Với endpoint prod đang có metric marker, dev credential vẫn phải bị từ chối hoặc bị bó scope tới tenant dev. Không chỉ assert “trả rỗng”.

### 15.3. Những đường bypass cần thử

Trong môi trường sandbox được ủy quyền, kiểm tra:

- Public Ingress/FQDN và private Service URL.
- Pod IP/NodePort/LoadBalancer còn mở ngoài gateway không.
- Prometheus HTTP API trực tiếp; Grafana query API.
- `/api/v1/query`, `/api/v1/query_range`, `/series`, `/labels`, `/metadata`, `/federate`.
- Long-term/remote read APIs và Alertmanager API.
- Kubernetes `pods/portforward`/`pods/exec` RBAC/Secrets.
- Remote-write/OTLP receiver bằng sender identity trái tenant.
- Cấu hình proxy URL rewrites, extra ingress hosts và headers có bị client tự sửa không.

Không cần hoặc không được phép thử hành vi xâm nhập trên production không được ủy quyền. Có thể sử dụng tài khoản test và synthetic marker theo kế hoạch được phê duyệt.

### 15.4. Ghi rõ quan sát thực, không tự gán 403

Một bảng evidence:

~~~text
Test ID: DATA-ISO-07
Principal: dev-test-user
Entrypoint: prod-query.example.internal (approved sandbox)
Method: GET /api/v1/query
Query: lab_prod_only_marker
Expected: 403 (gateway policy for wrong environment)
Observed: 403
Timestamp: 2026-xx-xxT...
Policy version: <commit-id>
Backend: prod-prometheus-test
Reviewer: <approved-owner>
~~~

Đây là **mẫu báo cáo**, không phải kết quả bài lab Docker Compose (lab đó không có gateway). Nếu observed là 200+value 22 thì đánh dấu **FAIL/vi phạm isolation**, không tự “điều chỉnh dashboard” để che vấn đề.

### 15.5. Kiểm chứng trực tiếp từ dữ liệu

Một series có thể có mẫu rất cũ rồi không xuất hiện trong instant vector, nhưng vẫn tồn tại trong local TSDB retention. Vì vậy test:

- Instant query.
- Range query tại khoảng có sample marker.
- `/series` và `/label/.../values`.
- Remote backend/historical query.
- Query caches/exports nếu cần.

Đừng coi một instant query rỗng là bằng chứng không còn data lịch sử.

### 15.6. Kiểm chứng tính toàn vẹn, không chỉ bí mật

Nếu một client dev có thể tạo series ở prod dataset, hệ thống thất bại integrity ngay cả khi dev không đọc được prod. Test:

- Remote write receiver tenant identity.
- Collector/exporter source attribution và allowed labels.
- ServiceMonitor/PodMonitor ownership, namespace selectors.
- PrometheusRule write permissions và alert routing.
- Restrict admin/delete endpoints.
- Cardinality quotas.

Không gửi synthetic write đến production receiver; dùng test backend, hạn mức nhỏ và xóa theo quy trình.

### 15.7. Kiểm chứng availability/noisy neighbor

Một backend multi-tenant có thể cách ly đọc tốt nhưng vẫn dùng chung query scheduler/ingester resources. Hãy benchmark có giới hạn:

~~~text
Tenant A: allowed query QPS peak đã thống nhất
Tenant B: latency SLO không suy giảm vượt mức cho phép
Receiver: rejects/quota counters đo được
Query: timeout/concurrency/samples limits hoạt động
Rules: không missed evaluation đáng kể
~~~

Các con số phải xuất phát benchmark hệ thống thật. Không mở query `{__name__=~".+"}` trên TSDB lớn chỉ để thử khóa.

## 16. Case studies: điều gì xảy ra nếu tách chưa đến nơi?

### 16.1. Case 1 — Dev dashboard đúng nhưng datasource sai

**Quan sát:** dashboard dev toàn filters `environment="dev"`; developer mở Explore và query `environment="prod"` được.

**Nguyên nhân:** Grafana folder permission khác quyền query datasource/backend. Prometheus chung chứa dev+prod, query không có AuthZ theo env.

**Giải pháp:** tách TSDB/proxy identity với policy hoặc backend tenant-aware; khóa direct access, sau đó dùng negative tests. Không giải quyết bằng cách bỏ nút Explore.

### 16.2. Case 2 — Tách clusters nhưng cùng remote tenant

**Quan sát:** dev/prod Kubernetes clusters riêng nhưng remote backend query data source có cả hai environments.

**Nguyên nhân:** remote write credentials hoặc tenant identity dùng chung, làm data sets trộn ở receiver.

**Giải pháp:** tách receiver tenants/identities, ngăn client tự đặt tenant header, đánh giá historical blocks đã chứa dữ liệu trộn và truy vấn có thể bị lộ.

### 16.3. Case 3 — Namespace label bị sửa, Prometheus prod chọn nguồn dev

**Quan sát:** số targets prod tăng bất ngờ sau một rollout dev.

**Nguyên nhân:** người sửa Namespace/ServiceMonitor metadata có thể gắn labels match `serviceMonitorNamespaceSelector` và `serviceMonitorSelector`.

**Giải pháp:** admission/RBAC bảo vệ labels quyết định trust, kiểm tra Operator generated target selection, tách credentials và egress. Việc query `up=1` không chứng minh target đúng trust domain.

### 16.4. Case 4 — Shared aggregator ingest raw metrics trái policy

**Quan sát:** executive datasource query được `http_requests_total{tenant="customer-a"}`.

**Nguyên nhân:** federation `match[]` được nới thành selector rộng hoặc remote write gửi raw data vào shared tenant.

**Giải pháp:** cô lập aggregator, rollback allowlist, review approvals, kiểm tra retention/remote copies và access logs; chỉ mở lại khi synthetic negative tests PASS.

### 16.5. Case 5 — Hai HA replicas làm shared KPI tăng gấp đôi

**Quan sát:** global RPS x2 sau khi bật HA cho source.

**Nguyên nhân:** aggregator/query layer tính cả replicas A/B; việc `sum without(replica)` không dedup values.

**Giải pháp:** thiết kế HA-aware dedup/selection có failover, kiểm tra identity labels, numerator/denominator, global SLI đầy đủ. Đừng sửa bằng phép chia 2 hằng số vì một replica có thể mất bất kỳ lúc nào.

### 16.6. Case 6 — Một shard mất nhưng global SLI vẫn trông tốt

**Quan sát:** production regional outage làm global 5xx ratio giảm bất thường.

**Nguyên nhân:** query còn data của shards khác, thiếu expected population. Missing data không giống traffic=0.

**Giải pháp:** inventory/coverage alerts theo logical region/shard, trạng thái observability degraded, query aggregation từ đủ sources và stop/mark SLI invalid khi thiếu mẫu bắt buộc.

### 16.7. Case 7 — Shared aggregate vẫn suy ra một tenant

**Quan sát:** một service chỉ có một khách hàng, công bố total revenue/requests theo service. Không có nhãn tenant nhưng người ngoài biết metric thuộc khách hàng đó.

**Nguyên nhân:** data minimization bỏ label trực tiếp chưa loại khả năng suy ra dữ liệu nhạy cảm.

**Giải pháp:** data owner duyệt mức phân nhóm, ngưỡng minimum population, độ phân giải thời gian, rounding/suppression theo policy; có thể không cho chia sẻ metric này.

### 16.8. Case 8 — Query path có AuthZ nhưng Kubernetes port-forward bỏ qua

**Quan sát:** dev không query prod qua gateway (403) nhưng có quyền `pods/portforward` trong namespace monitoring-prod, tạo tunnel vào Prometheus.

**Nguyên nhân:** control-plane RBAC chưa tính đường truy cập vượt policy gateway.

**Giải pháp:** review RBAC subresources `pods/portforward`/`pods/exec`, operator-level break-glass, NetworkPolicy/HTTP AuthN của backend và audit Kubernetes. Một 403 qua gateway không chứng minh mọi đường đã khóa.

### 16.9. Case 9 — Dữ liệu cũ còn trong backup sau khi đổi phân quyền

**Quan sát:** Prometheus cũ ngừng scrape prod, nhưng snapshots vẫn chứa raw prod labels.

**Nguyên nhân:** source isolation mới không tự xóa historical copies cũ.

**Giải pháp:** data-copy inventory và retention/purge theo policy, revoke old credentials, kiểm tra remote backend/Grafana exports/logs, ghi rõ phạm vi đã xác nhận; không tự xóa live WAL/blocks bằng lệnh không được duyệt.

### 16.10. Case 10 — Một tenant gây query starvation

**Quan sát:** người dùng A query hợp lệ rất nặng, dashboard B timeout dù data A/B không lộ chéo.

**Nguyên nhân:** isolation confidentiality không đồng nghĩa capacity isolation.

**Giải pháp:** gateway/backend quotas theo principal/tenant, CPU/RAM/IO query isolation và benchmark, tối ưu recording rules/cardinality. Không quy mọi workload nặng là tấn công.

## 17. Runbook: xử lý vi phạm cách ly dữ liệu hoặc lỗi triển khai

### 17.1. Khi user đọc được metrics ngoài quyền

**Mục tiêu:** hạn chế lộ thêm, giữ evidence, khắc phục gốc mà không tự phá hệ thống giám sát.

1. **Ghi nhận dấu hiệu:** principal, endpoint, query, metric sample identity, thời điểm và data classification.
2. **Khoanh vùng đường đọc:** Grafana proxy, direct Prometheus, Service/Ingress, Kubernetes port-forward, federation, remote backend, backups/exports.
3. **Xác minh quyền thực tế:** test credential cùng nhóm đối tượng bằng synthetic marker; không yêu cầu người bị ảnh hưởng gửi dữ liệu nhạy cảm vào chat.
4. **Giảm exposure:** thu hẹp network ACL, revoke token, đóng query path trái quyền theo kế hoạch incident/change, duy trì monitoring thiết yếu.
5. **Bảo toàn logs:** gateway/IAM, Grafana API, Kubernetes audit, Prometheus deployment configs, remote backend logs; bảo vệ bản thân query logs khỏi chứa PII.
6. **Phân tích dữ liệu ảnh hưởng:** series/time ranges/tenants có thể truy cập; không khẳng định dữ liệu đã exfiltrate khi chưa có evidence.
7. **Sửa root cause:** tách dataset hoặc enforce AuthZ, không chỉ thêm matcher trên dashboard.
8. **Kiểm tra mọi bypass:** API query/query_range/series/labels/federate, port-forward, remote storage, credential reuse.
9. **Xử lý historical copies:** snapshots, caches, exports và retention/deletion theo policy; rotate secrets nếu lộ.
10. **Hậu kiểm:** lưu negative tests vào CI/staging, owner và deadline review.

### 17.2. Khi dữ liệu dev bị gắn nhãn prod

1. Xác định target identity thực qua scrape config, SD metadata, IP/namespace/service owner.
2. Kiểm tra `honor_labels` và quy tắc precedence label conflict.
3. Kiểm tra một user dev có quyền sửa metadata Kubernetes labels/charts hoặc `ServiceMonitor` để tự nhận prod không.
4. Cô lập nguồn phát samples sai và bảo toàn evidence.
5. Xác định recording rules, alerts, dashboards và SLO đã tính từ samples này.
6. Siết trusted environment label assignment/admission policy.
7. Theo dõi series churn và raw/derived historical data, không chỉ sửa metric hiện tại.
8. Áp regression tests cho việc một sandbox target không thể được scrape dưới prod ownership.

### 17.3. Khi Shared aggregator chứa raw data ngoài allowlist

1. Tạm khóa quyền audience không phù hợp hoặc ngăn ingest thêm theo incident plan.
2. Kiểm tra `match[]` federation, remote_write `write_relabel_configs` và generated rule outputs.
3. Kiểm tra raw source endpoints có được phép truy cập trực tiếp không.
4. Lập danh sách metric families/labels/time ranges bị đưa vào shared TSDB.
5. Đánh giá nơi downstream đã copy: Grafana/remote store/backup/notifications.
6. Khôi phục allowlist và approved aggregate schema trong GitOps.
7. Test shared query/labels/series không còn expose raw data mới; xử lý historical data theo retention/deletion.
8. Xin xác nhận lại của data owner trước khi mở quyền query.

### 17.4. Khi migration làm dashboard “mất nửa số liệu”

Phân biệt security policy đã chặn data theo chủ ý với **data completeness** sai:

~~~promql
# Query local của một shard hoặc một environment chỉ thấy phần đã thu thập.
sum(rate(http_requests_total[5m]))
~~~

Cần kiểm tra:

- Grafana datasource đang trỏ dev, prod hay shared?
- Có nguồn environment/shard đáng lẽ phải tham gia metric này không?
- Federation/remote write có filter đã loại numerator hoặc denominator?
- Có double-count old/new hoặc HA replicas?
- Query mới chỉ áp `environment="prod"` nên khác old global KPI có chủ đích?
- Data history ở legacy TSDB và new TSDB đang bị tách theo cutover timestamp?

Đừng mở quyền raw prod cho mọi user để “sửa” biểu đồ tổng. Thay bằng approved aggregate query đúng population và quyền người dùng.

### 17.5. Khi query engine quá tải sau gộp nhiều tenants

1. Đo resource pressure: Head series, series churn, samples/s, query duration, CPU/RAM/IOPS, miss evaluations.
2. Phân tích nguồn tăng tải (tenant quotas/cost logs) theo policy privacy.
3. Giảm query range/step hoặc timeout/concurrency theo SLO, không cắt dữ liệu bừa bãi.
4. Cân nhắc riêng query tier hoặc ingestion shards **bên trong** tenant domain.
5. Nếu tenant lớn có profile quá khác, chuyển sang resource pool/instance riêng.
6. Test tenant B vẫn đạt SLO khi tenant A ở allowed peak.
7. Cập nhật capacity forecast và quyền tạo high-cardinality instrumentation.

### 17.6. Khi một bộ phận yêu cầu xem tạm dữ liệu ngoài quyền

Quy trình break-glass:

~~~text
Request (purpose, scope, thời hạn)
   ↓
Approval của data owner/security
   ↓
Identity-bound temporary permission
   ↓
Audit, minimal dataset/query path
   ↓
Automatic expiry/revoke
   ↓
Review & evidence
~~~

Không đưa password chung của prod Prometheus vào tài liệu hoặc chat. Không tạo một shared admin datasource vĩnh viễn để tiện giải quyết một incident. Có thể cho xem **aggregate đã ẩn raw details** thay vì cấp toàn TSDB nếu đáp ứng mục tiêu.

### 17.7. Một bảng troubleshooting nhanh

| Triệu chứng | Giả thuyết | Hành động xác minh |
| --- | --- | --- |
| Dev query được prod qua Grafana | Datasource chung/permission rộng | User role, datasource AuthZ, direct URL |
| Dev qua gateway bị 403, qua Pod IP được 200 | Backend bypass | Network/RBAC/Ingress/port-forward |
| Raw prod xuất hiện Shared | Selector federation/write quá rộng | `match[]`, remote write, source metrics |
| Prometheus prod scrape target dev | SD/labels/ServiceMonitor scope bị lẫn | Operator selector, Namespace metadata |
| Tenant A ghi được metric dưới B | Sender identity spoof/receiver weak | Authenticated tenant mapping, quota logs |
| Query B bị No data sau tách | B chỉ có partial dataset hoặc rule missing | Scrape target, rule evaluation, query scope |
| Global RPS tăng x2 | HA/dual-run double count | Query per `replica/source` |
| Global SLI cải thiện bất thường khi shard chết | Missing population | Expected source coverage, alerts |
| Shared aggregate quá chi tiết | Review privacy chưa đạt | Cardinality/group sizes, suppression |
| Prod credentials từ dev vẫn dùng được | Reuse shared token | Secret inventory, rotation, IAM |
| User đã bị remove khỏi Grafana vẫn đọc được prod | Direct query token/port-forward | All entrypoint negative tests |
| Legacy Prometheus vẫn trả raw prod | Old TSDB/data source chưa quarantine | Migration phase, retention/backup |
| Một tenant làm queries timeout của tất cả | Noisy neighbor | Per-tenant budgets/query isolation |
| Admin API mở vào nhóm read-only | Privilege separation sai | Flags/gateway route policy |
| Alertmanager lộ team annotations | Alert scope/routing không tách | Viewer permissions, notification policies |

### 17.8. Điểm dừng quan trọng

Không go-live nếu:

- Negative test user dev → prod backend không bị từ chối/bó đúng scope.
- Không biết một ServiceMonitor/PodMonitor được chọn bởi Prometheus nào.
- Không biết người sửa Kubernetes namespace labels có thể thay đổi tenant ownership không.
- Shared aggregate dataset chứa raw metrics chưa được phê duyệt.
- Query gateway có đường bypass chưa kiểm soát.
- Không có cách thu hồi quyền legacy Prometheus hoặc token backend cũ.
- Không có policy xử lý historical data/backup đã sao chép chéo.
- Global SLI có thể tính trên partial dataset mà không báo observability degraded.
- Tài nguyên Prometheus chung không được bảo vệ khỏi noisy-neighbor ở mức yêu cầu.

## 18. Checklist triển khai và nghiệm thu

### 18.1. Mục tiêu dữ liệu/ownership

- [ ] Đã mô tả trust domains theo environment/team/tenant/region.
- [ ] Có data owner và classification cho raw/recorded/aggregate metrics.
- [ ] Có ma trận read/write/config/admin theo human/workload identity.
- [ ] Labels `environment`, `tenant` được coi là dữ liệu, không phải credentials.
- [ ] Không đưa secrets/PII/request IDs động vào metric labels/annotations.
- [ ] Xác định retention, residency và backup policy cho mỗi domain.
- [ ] Dữ liệu shared aggregate đã qua privacy/business approval.

### 18.2. Thu thập và quyền ghi

- [ ] Prometheus dev không scrape prod targets ngoài scope.
- [ ] Source labels `job/instance/environment` có nguồn authority đáng tin.
- [ ] ServiceMonitor/PodMonitor selectors/namespace selectors và SD đã được audit.
- [ ] Quyền sửa namespace metadata labels được hạn chế bằng RBAC/admission.
- [ ] Scrape ServiceAccounts/tokens tối thiểu và riêng theo domain.
- [ ] `honor_labels` chỉ bật với nguồn tin cậy khi có lý do.
- [ ] Remote-write/OTLP receiver xác thực sender và enforce tenant mapping.
- [ ] Có quotas/cardinality controls và alerts khi ingest vượt dự kiến.

### 18.3. Query/API/metadata access

- [ ] Dev credential không query prod source theo bất kỳ entrypoint nào.
- [ ] Executive chỉ query được approved aggregates, không raw data.
- [ ] Grafana datasource permissions được kiểm chứng riêng dashboard folders.
- [ ] Query gateway/AuthZ policy bao phủ instant/range/series/labels/metadata.
- [ ] NetworkPolicy/Ingress/Service/port-forward đường bypass đã được kiểm tra.
- [ ] Tenant header không cho client tự mạo danh.
- [ ] HTTP TLS/certificates, identity proxy và secret rotation hoạt động.
- [ ] Admin/lifecycle/write endpoints không nằm chung quyền read-only.
- [ ] Positive/negative synthetic tests chạy và có evidence.

### 18.4. Cách ly vận hành và tính đúng dữ liệu

- [ ] HA replicas không bị double count; alerts được dedup đúng chức năng.
- [ ] Sharding không được dùng làm tenant policy ngầm khi targets có thể reassign.
- [ ] Global SLI numerator/denominator có đủ expected population.
- [ ] Shared aggregator chỉ ingest allowlisted approved recording outputs.
- [ ] Một tenant cao tải không làm phá SLO tenant khác, hoặc có resource isolation.
- [ ] Recording/alerting rules theo đúng query scope, labels/cardinality hữu hạn.
- [ ] Monitoring collector/query/remote-write failures độc lập, không coi No data là 0.
- [ ] Query logs/audit có principal nhưng không lộ secrets/PII ngoài policy.
- [ ] Các hệ thống remote backend/backup/cache tuân cùng ranh giới quyền.

### 18.5. Migration/rollback

- [ ] Đã kiểm kê Prometheus cũ và mọi bản sao dữ liệu.
- [ ] Dual-run được cô lập, không gộp old/new series gây double count.
- [ ] Ngày/giờ cutover và quyền thay đổi được ghi trong GitOps/change ticket.
- [ ] Dashboards/alerts được chuyển đúng datasource/scope.
- [ ] Access tokens trên legacy endpoint đã được thu hồi hoặc quarantine.
- [ ] Historical queries được định tuyến đúng và không lộ prod data sang dev.
- [ ] Có rollback không yêu cầu mở rộng raw prod permissions tùy tiện.
- [ ] Đã test data integrity, coverage và alert routing sau thay đổi.

## 19. Câu hỏi và bài tập tự kiểm tra

### 19.1. Câu hỏi kiến thức và tình huống

1. Vì sao `environment="prod"` là một label chứ không phải ACL?
2. Một developer chỉ thấy dashboard dev có chắc không thể query metrics prod không? Vì sao?
3. Phân biệt dataset isolation và query authorization.
4. Isolation domain có phải luôn là một Kubernetes namespace không?
5. Tenant có nhất thiết đồng nghĩa team không?
6. Khi nào nhãn `team` đủ cho mục đích báo cáo mà không cần tách TSDB?
7. Kể ba trường hợp cần cách ly raw metrics mạnh hơn dashboard filters.
8. Authentication khác authorization và TLS thế nào?
9. Basic Auth trực tiếp của Prometheus có native per-series RBAC không?
10. Các đường nào ngoài `/api/v1/query` có thể tiết lộ metric metadata?
11. `/federate` có là một read access surface cần chặn không?
12. Cấu hình `match[]` của federation ở aggregator có ngăn user khác query source raw metrics không?
13. Vì sao recorded metric bỏ nhãn tenant vẫn có thể nhạy cảm?
14. Nếu hai TSDB khác nhau nhưng chung một token toàn quyền, dữ liệu đã được cách ly người dùng chưa?
15. Nếu dev và prod khác Kubernetes clusters nhưng remote write chung tenant ID, hậu quả là gì?
16. Vì sao client không được tự chọn tenant header mà gateway không xác thực?
17. Một backend PromQL-compatible có mặc nhiên hỗ trợ AuthZ theo tenant không?
18. Kiểm tra quyền ở cả đường write quan trọng thế nào?
19. Vì sao dữ liệu ở backend có thể sai nếu exporter dev tự khai `environment=prod`?
20. `honor_labels: false` giúp xử lý target/sample labels trùng ra sao?
21. Bật `honor_labels: true` trên một exporter không tin cậy gây rủi ro gì?
22. Hai loại selector của Prometheus Operator quyết định ServiceMonitor được chọn ở những tầng nào?
23. `ServiceMonitor.spec.namespaceSelector` chọn namespace chứa ServiceMonitor hay namespace chứa Service targets?
24. Ai có thể thay Kubernetes Namespace label `metrics-boundary=prod` thì có thể ảnh hưởng gì?
25. Vì sao NetworkPolicy không tự phân quyền per-series cho user đã qua gateway?
26. `pods/portforward` cần được xem trong threat model thế nào?
27. Kubernetes RBAC get/list/watch Pods có ngăn Prometheus query API không?
28. Grafana Folder permission có tự thay Data Source permission không?
29. Grafana data source dùng token chung có thể mở rộng query scope của những users nào?
30. Vì sao tắt Explore không chứng minh boundary an toàn?
31. HA replication giải quyết vấn đề nào mà data isolation không giải quyết?
32. Target sharding có thích hợp làm tenant policy khi targets đổi owner không?
33. Với 3 shards ×2 replicas, có bao nhiêu Prometheus processes?
34. Tại sao `sum without(replica)` không làm HA dedup?
35. Một Alertmanager chung có nguy cơ lộ thông tin nào?
36. Nếu prod datasource không có một metric lịch sử vì cutover, có thể nó còn ở đâu?
37. Khi migration dual-run, vì sao metrics có thể bị đếm đôi?
38. Nếu legacy Prometheus vẫn chứa raw data, thu hồi Grafana quyền có đủ không?
39. Khi nào một query trả vector rỗng không chứng minh authorization?
40. Test user dev → prod query nên có kết quả gì khi policy bắt buộc deny?
41. Vì sao phải thử `/series`/`/labels` ngoài instant/range queries?
42. Trong lab, metric private dev có tên và giá trị gì?
43. Trong lab, metric private prod có tên và giá trị gì?
44. Trong lab, metric nào được chia sẻ giữa hai nguồn?
45. Trong lab, Shared query private prod trả kết quả gì và vì sao?
46. Từ host lab, một người có thể query hai nguồn không; điều đó chứng minh gì?
47. `honor_labels` của global federation lab có ý nghĩa gì?
48. Khi dừng `prod-prom` trong lab, `up` nào giảm?
49. Khi một nguồn mất trong federation, vì sao global SLI có thể sai?
50. Vì sao từ hai tỷ lệ lỗi A=10% trên 100 requests và B≈0,111% trên 900 requests không được lấy trung bình đơn giản?
51. Tỷ lệ lỗi đúng trên tổng 1.000 requests với 11 lỗi bằng bao nhiêu?
52. Nếu service có một khách hàng duy nhất, aggregate theo service có ẩn danh khách hàng không?
53. Mỗi source 500.000 active series và có 2 HA replicas, hai environments có tổng bao nhiêu copies across local TSDBs?
54. Quotas query theo tenant giải quyết confidentiality hay availability chủ yếu?
55. Một user query nặng có thể làm tenant khác chậm dù không đọc được data của họ không?
56. Khi nào nên giữ Prometheus cũ trong quarantine thay vì xóa ngay?
57. Vì sao một metric label đổi `environment` có thể làm chart time series bị ngắt?
58. API admin/TSDB có được cấp cho user chỉ xem dashboard không?
59. Một negative access test phải lưu những bằng chứng tối thiểu nào?
60. Nêu năm bước xác minh sau khi chuyển dashboards sang data sources riêng.

### 19.2. Đáp án định hướng

- **1–5.** (1) Label là giá trị của series, user có thể đổi matcher; không có server-side AuthZ. (2) Không, còn datasource/HTTP API direct path. (3) Một cái quyết định dữ liệu nằm ở đâu, một cái quyết định identity được đọc gì. (4) Không, Kubernetes namespace chỉ là cách tổ chức objects. (5) Không, team/tenant/environment có thể ánh xạ nhiều-nhiều.
- **6–10.** (6) Khi mọi users cùng trust domain được đọc toàn dataset hoặc đã có AuthZ ở backend. (7) Dev không đọc prod; khách hàng A không đọc B; dữ liệu có retention/residency hoặc classification khác nhau. (8) AuthN xác minh principal; AuthZ quyết định quyền; TLS bảo vệ kênh. (9) Không. (10) `/api/v1/series`, `/api/v1/labels`, `/api/v1/label/.../values`, metadata/status APIs.
- **11–15.** (11) Có, đây là endpoint có thể xuất series theo selectors. (12) Không, nó chỉ giới hạn aggregator tự yêu cầu gì. (13) Một nhóm nhỏ có thể bị suy ra, số liệu có thể nhạy cảm dù không có nhãn tenant. (14) Chưa, token chung có thể truy cập cả hai endpoints. (15) Dữ liệu có thể bị trộn ở remote backend.
- **16–20.** (16) Client mạo danh tenant khác; identity phải do trusted proxy map. (17) Không, phải xem sản phẩm/version và chứng thực. (18) Ngăn data poisoning/fake metrics, sai ownership/cardinality. (19) Label được source không đáng tin khai sai, làm queries/alerts nhầm prod. (20) Target labels được ưu tiên, sample labels trùng đổi thành `exported_*`.
- **21–25.** (21) Exporter labels có thể thắng target labels, giả mạo identity. (22) `serviceMonitorNamespaceSelector` chọn namespace chứa SM; `serviceMonitorSelector` chọn SM metadata labels. (23) Namespace chứa Kubernetes Services mà SM chọn. (24) Có thể thay vùng SM/rules được Prometheus prod chọn. (25) Nó giới hạn traffic network, không hiểu PromQL per series.
- **26–30.** (26) Nó có thể tạo đường HTTP tunnel bỏ qua gateway nếu RBAC cho phép. (27) Không, Kubernetes API và Prometheus HTTP API khác boundary. (28) Không. (29) User được quyền query datasource có thể dùng quyền của token backend rộng. (30) User vẫn có API/endpoint khác để query.
- **31–35.** (31) Dự phòng scrape/process; không tự hạn chế quyền đọc dữ liệu. (32) Không; rebalance đổi target ownership. (33) \(3\times2=6\). (34) `sum` vẫn cộng hai bản values; bỏ label không dedup. (35) Alert labels/annotations, service/tenant identity, silences/routing.
- **36–40.** (36) Legacy TSDB/remote backend/backup theo retention. (37) Old/new cùng ingest/remote write hoặc cùng được query. (38) Không, direct URL/token/legacy TSDB vẫn có thể đọc. (39) Khi metric không tồn tại, hết retention hoặc query selector sai, chưa có policy deny. (40) 403/deny hoặc bị bó đúng dataset trong kiến trúc tenant-aware đã test; không thấy prod series.
- **41–45.** (41) Metadata endpoints có thể lộ metric names, labels và topology. (42) `lab_dev_private_jobs` = 7. (43) `lab_prod_private_jobs` = 99. (44) `shared:health:score`. (45) Rỗng, vì Shared chỉ ingest metric allowlisted.
- **46–50.** (46) Có, host ports mở loopback; điều này chứng minh lab không triển khai AuthZ theo identity. (47) Giữ nhãn nguồn khi trùng target labels, trên trust boundary Prometheus nguồn được quản trị. (48) Source `up{job="approved-federation",instance="prod-prom:9090"}` có thể về 0. (49) Thiếu một phần numerator/denominator source population. (50) Traffic volumes khác nhau, phải dùng weighted total.
- **51–55.** (51) \(11/1000=1{,}1\%\). (52) Không nhất thiết, vì service identity có thể suy ra tenant. (53) \(500.000\times2\times2=2.000.000\) copies series. (54) Chủ yếu availability/resource fairness; AuthZ vẫn cần. (55) Có, shared CPU/memory/query queues gây noisy neighbor.
- **56–60.** (56) Khi historical retention/rollback/cutover còn cần, nhưng phải khóa data access. (57) Labels là phần của series identity, nên tạo identity mới. (58) Không. (59) Principal, endpoint, query, expected/observed, timestamp, policy version, reviewer (không lộ dữ liệu thật). (60) Xác minh datasource URL/credential; test positive own data; test negative cross-domain; thử API/metadata/direct bypass; kiểm tra alerts/SLI/coverage và revoke legacy token.

### 19.3. Bài tập thiết kế 1 — Phân vùng ba môi trường

**Đầu bài:** Một công ty có 40 services, 300.000 active series ở dev, 500.000 ở staging và 2 triệu ở production. Developer cần xem dev/staging; production on-call chỉ xem các service họ sở hữu; lãnh đạo chỉ xem KPI tổng hợp.

Hãy nộp:

1. Bản vẽ đường scrape, TSDB, query, remote storage và Grafana.
2. Ma trận permissions của developer/on-call/executive/GitOps.
3. Thiết kế tách Prometheus theo environment và bảo vệ per-service trong prod nếu cần.
4. Danh sách synthetic markers và positive/negative access tests.
5. Kế hoạch dual-run/legacy retention/rollback.

**Tiêu chí đạt:** developer không query raw prod qua API nào, executive không xem raw tenant-specific metrics, critical global KPI có đủ numerator/denominator population và credentials không bị dùng chung trái policy.

### 19.4. Bài tập thiết kế 2 — Multi-tenant backend có một receiver tập trung

**Đầu bài:** 50 khách hàng cùng gửi metrics qua remote write vào một backend; backend dùng một tenant header do gateway tạo. Nhóm hạ tầng muốn cho clients tự truyền header để giảm cấu hình.

Hãy phân tích:

- Làm sao client A có thể mạo danh tenant B nếu header không được validate?
- Nên map identity → tenant bằng cơ chế nào (mTLS/OIDC/service account/Gateway)?
- Cần chặn các đường read/write/admin nào?
- Quotas nào cần để chống một tenant gây quá tải?
- Kiểm chứng source attribution, labels và data owner approvals thế nào?

**Tiêu chí đạt:** tenant identity không đến từ sample labels hoặc header client tự khai, mọi read/metadata/write path enforce cùng policy và có regression tests.

### 19.5. Bài tập thiết kế 3 — Sửa một shared aggregation sai

**Đầu bài:** Shared Prometheus đang federate toàn bộ `http_requests_total`, gồm labels `tenant`/`pod`. Người dùng chỉ cần tổng RPS và error ratio toàn cụm; source có hai HA replicas.

Hãy đề xuất:

1. Recording rule đầu vào `shared:http_requests:rate5m` và `shared:http_errors:rate5m` theo scope được duyệt.
2. Cách chọn/federate chỉ recorded outputs.
3. Kiểm chứng không thể query raw metric trên Shared hoặc source trực tiếp.
4. HA dedup để tránh nhân đôi numerator/denominator.
5. Missing shard/source coverage checks.
6. Data classification/privacy review để bảo đảm aggregate không thể suy ra từng tenant khi population nhỏ.

**Tiêu chí đạt:** không dùng `sum without(replica)` như dedup, không lấy trung bình ratios không trọng số, không coi `up=1` của federation source là bằng chứng mọi exporters/tenants có data đầy đủ.

## 20. Tài liệu tham khảo chính thức và kết luận

Các tài liệu dưới đây nên đối chiếu với **đúng phiên bản Prometheus, Prometheus Operator, Grafana và backend đa tenant đang triển khai**. Nhiều khả năng/flags/permission features thay đổi theo version và edition; các cấu hình trong bài chỉ là ví dụ thiết kế, không thay review bảo mật và vận hành:

- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — giả định ai có quyền đọc HTTP endpoints, ai quản lý runtime, exporter/pushgateway, potential DoS và tác động của data access.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) — web config, TLS, Basic Auth và giới hạn của xác thực HTTP.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — instant/range query, series/labels/metadata/status, federation/administrative surfaces.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape jobs, relabeling, external labels, federation matchers, remote write, auth/tls config.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]` và gìn giữ nhãn nguồn với `honor_labels`.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — throughput, queue, samples, storage và cơ sở bảo vệ resource.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB/retention và long-term storage implications.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — labels hữu hạn và tránh cardinality explosion.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — aggregate outputs, dependencies và rule evaluation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert state/labels/annotations và rule accuracy.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — `Prometheus`, `ServiceMonitor`, `PodMonitor`, `PrometheusRule` CRDs, selectors và options.
- [Prometheus Operator — Security / Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — reconcile/selected resources và lý do rules/targets không xuất hiện.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — quản lý datasources, permissions theo edition và cấu hình.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — truy vấn PromQL qua Grafana và datasource setup.
- [Grafana Mimir — Multi-tenancy](https://grafana.com/docs/mimir/latest/manage/secure/multi-tenancy/) — tenant identity và authorization model ở một backend cụ thể; đọc theo version.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền Kubernetes API/Pod subresources/ServiceAccounts.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — isolation theo traffic/Pod selectors và yêu cầu CNI.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — lưu trữ/mount thông tin xác thực, quyền truy cập và các lưu ý bảo mật.

**Kết luận:** Tách môi trường hoặc đối tượng sử dụng trong Prometheus bắt đầu bằng **data ownership và trust boundary**, không bắt đầu bằng việc thêm nhãn `environment`/`team` hoặc ẩn một dashboard. Nếu các principals không được phép xem raw data của nhau, cần **TSDB/query datasets riêng hoặc backend/gateway có server-side authorization không thể bị bypass**, đồng thời bảo vệ đường scrape, ghi remote, Kubernetes selectors, secrets, alerting và historical copies. Khi cần chia sẻ metrics, hãy xuất **những aggregate được data owner phê duyệt** sang nguồn truy vấn chung, tránh raw labels nhạy cảm, HA double count và SLI tính trên nguồn thiếu dữ liệu. **HA replication** giải quyết dự phòng, **sharding** giải quyết phân tải, còn **isolation** giải quyết ai có quyền đọc/ghi và ai có thể ảnh hưởng dữ liệu của ai. Một thiết kế chỉ được coi là đã cách ly khi **positive tests đúng, negative tests chặn truy cập chéo, mọi đường bypass được kiểm soát, và việc thu hồi quyền có thể kiểm chứng**.
