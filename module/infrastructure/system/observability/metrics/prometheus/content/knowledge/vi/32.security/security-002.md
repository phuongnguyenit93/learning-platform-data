# Bảo vệ giao diện và API bằng TLS, xác thực hoặc reverse proxy

## Mục tiêu và phạm vi

Trong chương **Bảo mật** của module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus không chỉ scrape metrics: nó còn phục vụ **giao diện web**, **HTTP API cho PromQL và metadata**, endpoint `/metrics`, các API quản trị/lifecycle tùy cờ, và kết nối với Grafana, Alertmanager cùng nhiều chương trình tự động. Nếu cổng này lộ ra một mạng không đáng tin mà không có biện pháp kiểm soát, người khác có thể đọc tên dịch vụ, nhãn, target addresses, metric values, cấu hình, đồng thời tạo truy vấn nặng hoặc gọi các API thay đổi trạng thái nếu chúng được bật.

Câu hỏi thực tế là: **cần mã hóa đường truyền, xác minh ai được truy cập, giới hạn được hành động nào và ngăn đường vòng qua reverse proxy như thế nào**, trong khi scraper, Grafana, liveness/readiness probes và automation vẫn hoạt động?

Bài học trình bày ba lớp phòng vệ bổ sung cho nhau: **TLS**, **xác thực (authentication)** và **ủy quyền/quản trị biên truy cập (authorization + network isolation)**. Các ví dụ dùng Prometheus Server trên Linux/container và Kubernetes với môi trường minh họa; không tiết lộ bất kỳ chứng chỉ, khóa hay mật khẩu thực nào. Thuật ngữ “Prometheus” chủ yếu chỉ binary server; Agent mode và Alertmanager có web endpoints riêng, cần chính sách nhất quán nhưng không được giả định chung file cấu hình.

Sau bài này người học có thể:

1. Vẽ sơ đồ client–proxy–Prometheus và nhận diện các trust boundaries.
2. Liệt kê những endpoints dễ làm lộ metadata, PromQL results và thao tác quản trị.
3. Chọn **TLS trực tiếp bằng `--web.config.file`** hoặc **TLS termination ở reverse proxy** dựa trên yêu cầu đường truyền.
4. Tạo tài liệu `web.yml` có TLS server certificate, bcrypt-based Basic Auth và tùy chọn xác thực mTLS client.
5. Dùng `promtool check web-config` để validate file đúng loại; phân biệt với `promtool check config`.
6. Hiểu **Basic Auth của Prometheus không hỗ trợ RBAC theo người dùng/nhóm**; mọi người dùng xác thực qua nó có quyền truy cập web/API theo những cờ đã bật.
7. Đặt reverse proxy kết hợp SSO/OIDC/OAuth2 Proxy, group-based authorization và giới hạn phương thức/URL.
8. Ngăn direct bypass bằng bind localhost, firewall, Kubernetes Service/NetworkPolicy và internal-only ingress.
9. Quản trị `--web.enable-admin-api`, `--web.enable-lifecycle` và remote write/OTLP receiver flags theo principle of least privilege.
10. Phân biệt bảo vệ **web/API ingress** với bảo vệ **scrape requests**, **remote_write**, **Alertmanager** và **Grafana datasource**.
11. Chọn mô hình auth cho browser, machine clients, federation và Prometheus self-scrape mà không in secrets trong log.
12. Xử lý TLS certificate rotation, clock skew, SNI/SAN, mTLS client CA và trusted proxy headers.
13. Thực hành kiểm tra chỉ đọc trong staging, lập ma trận 401/403/200 và phát hiện route bypass.
14. Xử lý sự cố như Grafana 401, redirect loop, liveness fail, TLS verify fail, UI login được nhưng API 403.
15. Vận dụng runbook, bài tập có đáp án, checklist trước khi cho phép truy cập production.

**Phạm vi kỹ thuật:** Ví dụ và hướng dẫn phản ánh tài liệu Prometheus và exporter-toolkit có cảnh báo web auth/TLS **experimental**; kiểm tra phiên bản binary, CLI, controller và OpenID Connect provider tại môi trường triển khai thực. Không coi một đoạn YAML minh họa là lệnh đã được thực thi. Chỉ chạy thay đổi thực trên staging/production khi có quyền và quy trình rollout/rollback tương ứng.

## 1. Threat model: vì sao Prometheus web/API cần bảo vệ

### 1.1. Prometheus có những bề mặt nào?

```mermaid
flowchart LR
  U["Operator / browser"] --> I["Reverse proxy / TLS / SSO"]
  G["Grafana datasource"] --> I
  C["Automation / promtool / curl"] --> I
  I --> P["Prometheus web listener :9090"]
  P --> Q["PromQL + metadata APIs"]
  P --> T["Targets / config / service discovery"]
  P --> M["/metrics, /federate"]
  P --> A["Lifecycle/admin APIs nếu được bật"]
  S["Application exporters"] --> P
  P --> W["remote_write / Alertmanager"]
```

Không chỉ các trang UI dạng HTML mới chứa dữ liệu. Người có quyền tới API có thể hỏi:
- `/api/v1/query` và `/api/v1/query_range`: metrics values, biến động hạ tầng, tên hệ thống.
- `/api/v1/series`, `/api/v1/labels`, `/api/v1/label/{name}/values`: metadata, label values, cấu trúc triển khai.
- `/api/v1/targets` và service discovery: internal targets và lỗi kết nối; không coi target URLs là dữ liệu công khai.
- `/api/v1/status/config`: cấu hình đang chạy; secret redaction có thể có nhưng không nên dựa vào đó để miễn kiểm soát.
- `/metrics`: self-metrics về sức khỏe Prometheus, remote_write và đường vận hành.
- `/federate`: xuất metrics cho hệ khác khi được dùng.
- Các endpoint có thể thay đổi hệ thống nếu bật tính năng quản trị.

**Nguyên tắc:** Cần bảo vệ **cùng một listener/API**, không chỉ trang `/graph` hoặc route gốc `/`.

### 1.2. Mục tiêu bảo mật cụ thể

| Thuộc tính | Rủi ro | Kiểm soát chính |
| --- | --- | --- |
| Confidentiality | Lộ tên host, job, nhãn, metrics values | TLS, auth, network isolation, data minimization |
| Integrity | API quản trị thay đổi/xóa series, tắt/reload | Giữ admin/lifecycle disabled, RBAC ở proxy, mTLS |
| Availability | Query tốn CPU/RAM, quá nhiều requests | Query limits, rate limit, proxy timeouts, quotas và SLO |
| Identity | Ai đã truy cập? | SSO/OIDC, machine credential, audit tại proxy |
| Authorization | Quyền xem vs quyền quản trị khác nhau | Proxy/identity-aware gateway, mạng tách biệt; không chỉ Basic Auth |
| Change control | Cert/Secret bị thay sai hoặc hết hạn | Rotation, renew alerts, canary, rollback |
| Data governance | Label chứa token/PII | Loại secrets từ nhãn tại nguồn, retention và access scope |

**TLS không thay thế authentication**, và **authentication không thay thế authorization**. Một người dùng Basic Auth hợp lệ có thể đọc nhiều API có dữ liệu nhạy cảm mà ứng dụng không tự giới hạn theo team.

### 1.3. Ví dụ đường tấn công do triển khai sai

1. Đội thêm OIDC login ở `https://metrics.example.org`.
2. Ingress chuyển tới Service `prometheus:9090`.
3. Service còn `type: LoadBalancer` public hoặc node port/firewall cho phép từ mạng ngoài.
4. Người khác gọi trực tiếp `http://service-ip:9090/api/v1/query`, bỏ qua proxy SSO.

Kết quả: Proxy có thể hoạt động hoàn hảo nhưng **không bảo vệ đường đi còn lại**. Phải kiểm tra mọi đường tới process: Pod IP, Service, NodePort, LB, `hostNetwork`, port-forward permissions và đường VPN/peering.

### 1.4. Giả định không nên áp dụng

- “Prometheus chỉ nội bộ nên không cần auth”: mạng nội bộ vẫn có tài khoản bị chiếm hoặc các Pods trong cùng cluster khác trust domain.
- “UI cần login nhưng API được phép ẩn”: PromQL API có thể lộ nhiều hơn UI.
- “TLS ingress là đủ”: Ingress→Pod có thể vẫn HTTP, network/NodePort khác có thể bypass.
- “Đã có Grafana login thì Prometheus API tự được bảo vệ”: Grafana chỉ kiểm soát truy cập qua chính Grafana, không qua URL Prometheus trực tiếp.
- “Prometheus web Basic Auth là read-only role”: **Không có RBAC per user** trong Basic Auth tích hợp.
- “Ẩn nút Admin trong UI là vô hiệu API”: cần kiểm tra **server flags** và proxy enforcement.

## 2. Ba cách triển khai và ranh giới tin cậy

### 2.1. Mô hình A — TLS/Basic Auth trực tiếp ở Prometheus

```mermaid
flowchart LR
  U["Admin / Grafana / machine client"] -->|HTTPS 9090| P["Prometheus --web.config.file"]
  P --> T["TLS server cert + bcrypt users"]
  P --> Q["API / Web UI"]
```

Ưu điểm:
- Ít thành phần vận hành.
- TLS được xử lý ngay tại process.
- Có thể dùng `basic_auth_users` hoặc mTLS client certificate theo web toolkit.
- Dễ thử trong một máy hoặc cluster nhỏ.

Giới hạn:
- Basic Auth server chỉ có **full web access sau xác thực**, không có phân quyền fine-grained cho từng team.
- Quản lý nhiều người dùng/cấp quyền/SSO/MFA khó.
- Khi password được dùng ở nhiều automation, rotate có thể gián đoạn.
- Khi mở HTTPS listener ra mạng rộng, cần firewall, audit, rate limiting và query protections.

### 2.2. Mô hình B — Reverse proxy HTTPS + SSO/OIDC ở biên

```mermaid
flowchart LR
  B["Browser"] -->|HTTPS 443| R["Nginx / Gateway / Ingress"]
  R -->|auth_request| O["OAuth2 Proxy + OIDC IdP"]
  O -->|202 allow / 401 reject| R
  R -->|restricted internal HTTP/TLS| P["Prometheus :9090"]
  M["Automation"] -->|bearer/mTLS + policy| R
```

Ưu điểm:
- Tập trung SSO/MFA/session, nhóm người dùng và auth logs.
- Có thể tách đường browser và API/machine clients.
- Reverse proxy enforce allowlist routes, methods và per-group policy.
- Chỉ expose ingress, không expose Pod/Service trực tiếp.

Giới hạn:
- Backend HTTP plain là chấp nhận **chỉ khi** trust boundary nội bộ cho phép; nếu không, dùng TLS/mTLS đến upstream.
- Cần bảo vệ `X-Forwarded-*`, `X-Auth-Request-*` và cách truyền identity.
- Proxy/IdP trở thành một failure domain mới; phải có HA và readiness của chúng.
- OAuth2/OIDC không phải là tính năng bật trực tiếp bằng một field đơn giản trong `web.yml` của Prometheus.

### 2.3. Mô hình C — Nội bộ, ít quyền và không public exposure

```text
Prometheus:
  listen 127.0.0.1:9090 (single host)
  or ClusterIP + NetworkPolicy (Kubernetes)

Trusted access:
  VPN / SSH tunnel / access gateway / in-cluster probe
  with separated identity and logging

No public NodePort or public LoadBalancer.
```

Đây vẫn là mô hình có kiểm soát truy cập, không có nghĩa “nội bộ = tuyệt đối an toàn”. Chỉ phù hợp khi network isolation thật sự được chứng minh và mỗi client path được xét.

### 2.4. Quyết định theo nhu cầu

| Yêu cầu | Lựa chọn đầu tiên | Lý do |
| --- | --- | --- |
| Một vài machine clients trong mạng tin cậy | TLS + Basic Auth hoặc mTLS | Ít vận hành, có danh tính |
| Doanh nghiệp nhiều nhân viên/nhóm | Reverse proxy + SSO/OIDC | Tập trung MFA, group-based policy, audit |
| Cần tách read-only query và admin controls | Gateway path/method policy + server flags | Basic Auth tích hợp không có RBAC |
| Compliance mã hóa cả internal hop | TLS/mTLS cả proxy→Prometheus | TLS termination ở ingress thôi là chưa đủ |
| Prometheus không có nhu cầu external access | Private bind/ClusterIP/NetworkPolicy | Giảm attack surface |
| Multi-cluster/tenant isolation | Tách backend hoặc authz gateway có policy/tenancy đúng | Prometheus local API không tự enforce tenant RBAC |

**Không** chọn “TLS trực tiếp” hay “reverse proxy” theo sở thích cá nhân; chọn dựa trên trust boundaries, người dùng, machine integrations và yêu cầu authz.

## 3. Phân biệt cấu hình web server với cấu hình scrape

### 3.1. Hai file YAML có chức năng khác nhau

Prometheus có **hai loại cấu hình** cần phân biệt:

| File/cờ | Quản lý gì? | Ví dụ fields |
| --- | --- | --- |
| `prometheus.yml` qua `--config.file` | Global scrape, SD, rules, Alertmanager, remote_write, client HTTP khi scrape | `scrape_configs`, `rule_files`, `remote_write` |
| `web.yml` qua `--web.config.file` | **HTTP server** đang phục vụ Web UI/API | `tls_server_config`, `basic_auth_users`, `http_server_config` |
| Client HTTP config cho promtool | Credential của **client gửi yêu cầu** tới Prometheus | `basic_auth`, `authorization`, `tls_config` |
| Reverse proxy config | Listener HTTPS, SSO/authz, route/method policy | Nginx `auth_request`, `proxy_pass`, ingress TLS |

Không thêm `tls_server_config` vào `prometheus.yml` rồi kỳ vọng UI chuyển sang HTTPS. Cũng không đặt `scrape_configs` vào `web.yml` để chỉnh auth cho exporter.

### 3.2. Server-side và client-side đều phải cấu hình

Nếu Prometheus bật HTTPS + Basic Auth cho listener:
- Trình duyệt cần kết nối `https://...` và cung cấp credential/SSO tương ứng.
- Grafana datasource phải biết URL HTTPS, CA trust, auth mode/credentials của nó.
- Prometheus self-scrape `/metrics` có thể cần `scheme: https`, `tls_config`, `basic_auth`; nếu không, target tự giám sát có thể `DOWN` do `401`/TLS error.
- Kubernetes probes gọi endpoint có thể cần adjustment để không bị chặn bởi auth/HTTPS.
- Các automation dùng `promtool`/`curl` cần cấu hình client rõ ràng.

Một thay đổi web authentication thành công nhưng làm `prometheus` self-scrape thất bại và mất alerts monitoring **không thể coi là PASS**.

## 4. Bảo vệ dữ liệu trước khi thêm TLS

### 4.1. Metrics có thể chứa dữ liệu nhạy cảm ngay khi API không public

Ví dụ labels không nên có:
- API keys, bearer tokens, session IDs, passwords.
- Email/số điện thoại hoặc user IDs ổn định nếu không thực sự cần và không có chính sách dữ liệu.
- JWT nguyên chuỗi, raw Authorization headers.
- Full URL chứa query parameters chứa secrets.
- Tenant cross-boundary identifier mà người dùng API không được xem.

Vì Prometheus index labels và expose chúng qua `/api/v1/labels`, `series`, Grafana và remote_write, **TLS chỉ bảo vệ đường truyền**; nó không làm dữ liệu nhạy cảm biến mất khỏi TSDB/history/backups.

### 4.2. Data minimization là lớp bảo mật đầu tiên

- Thiết kế labels bounded cardinality, dùng route templates thay raw URL.
- Không instrument raw credentials/PII.
- Kiểm soát `metric_relabel_configs` và `write_relabel_configs` theo đúng mục đích, tránh vô tình gửi dữ liệu cross-tenant.
- Thiết kế retention, backups, RBAC cloud storage và audit theo chính sách.
- Giới hạn ai được gọi query metadata và federation.
- Cẩn trọng với `/api/v1/status/config`, logs và rules annotations có URLs nội bộ.

**Điểm cốt lõi:** Không tạo ra dữ liệu bí mật không cần thiết trong metrics là biện pháp tốt hơn nhiều so với chỉ giấu API bằng mật khẩu.

## 5. TLS trực tiếp cho Web UI/API bằng `--web.config.file`

### 5.1. Đường đi của một kết nối HTTPS

Client kết nối đến `https://metrics.example.internal:9090` và bắt tay TLS:
1. Prometheus gửi chứng chỉ máy chủ với SAN phù hợp tên DNS truy cập.
2. Client xác minh CA chain, hostname, thời hạn chứng chỉ và chính sách TLS.
3. Nếu TLS hợp lệ, dữ liệu request/response được mã hóa khi truyền.
4. Nếu bật thêm Basic Auth hoặc mTLS, phải vượt bước authentication.
5. Prometheus xử lý HTTP request sau khi hợp lệ theo quyền mà web server thực cung cấp.

**TLS chỉ chứng minh danh tính máy chủ và mã hóa kênh**; nếu không bật client authentication hoặc auth proxy, bất cứ ai có network path có thể dùng UI/API sau khi TLS bắt tay thành công.

### 5.2. Ví dụ `web.yml` chỉ bật TLS

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
  min_version: TLS12
```

Đây là **web server config**, được mở bằng `--web.config.file`, không phải `prometheus.yml`. Các đường dẫn giả định tệp đã được cấp vào container bằng mount, đúng quyền đọc, và certificate có SAN phù hợp hostname thực. `TLS12` là minimum của ví dụ; áp chính sách hiện hành của tổ chức và đối chiếu crypto libraries/clients.

Lệnh minh họa:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml \
  --web.listen-address=127.0.0.1:9090
```

`127.0.0.1` phù hợp khi client/proxy chạy cùng host. Nếu dùng Kubernetes Service truy cập trực tiếp Pod, listen address có thể cần `0.0.0.0:9090` nhưng **phải** hạn chế ingress bằng Service, NetworkPolicy và firewall. Không copy việc bind tất cả interfaces mà bỏ policy.
Mặc định theo CLI Prometheus hiện hành, `--web.listen-address` có thể là `0.0.0.0:9090`; **không** mặc định hiểu rằng HTTP API chỉ nghe localhost. Khi dùng FQDN từ máy khác, phải có địa chỉ mạng được định tuyến và firewall/auth tương ứng; ví dụ bind localhost trên đây dành cho client/proxy/tunnel cùng host.

### 5.3. Kiểm tra web config trước khi restart

```bash
promtool check web-config /etc/prometheus/web.yml
```

Tài liệu promtool chính thức có lệnh `check web-config` cho web TLS/auth YAML. Một config pass về syntax **không chứng minh** CA đáng tin, DNS SAN đúng, key file readable trong Pod, security policy đáp ứng hoặc listener không bị bypass.

```bash
curl -vI \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  https://metrics.example.internal:9090/-/ready
```

Đây là phép kiểm tra **khi endpoint được phép truy cập**. `--cacert` trỏ CA test/enterprise hợp lệ; nếu chứng chỉ từ CA công khai đã trusted, không cần truyền CA riêng. Không dùng `curl -k`/`--insecure` để tuyên bố bảo vệ TLS đạt yêu cầu.

### 5.4. Đọc lại file theo request và thay chứng chỉ

Hướng dẫn web config Prometheus/exporter-toolkit nêu file `web.yml` được **đọc khi nhận request**, cho phép thay certificate/key mà không bắt buộc restart trong những cấu hình hỗ trợ. Nhưng thực tế cần:
- Dùng atomic secret rotation/mount update, bảo đảm certificate và key **khớp cặp**.
- Xác minh process có quyền đọc tệp sau rotation.
- Kiểm tra cert chain, SAN, thời gian hết hạn và handshake qua client thật.
- Theo dõi một đợt client failures trong khi cập nhật; tránh giữ file key trống hoặc half-written.
- Thử staging theo Prometheus/exporter-toolkit version, vì behavior caching/secret projection của Kubernetes có giới hạn.

**Không** mặc định việc thay `prometheus.yml` cũng được áp trên từng HTTP request. Web config và scrape config có cơ chế reload khác.

### 5.5. TLS policy: không chỉ bật HTTPS

Kiểm tra:
- `min_version` ít nhất TLS 1.2 theo chính sách; TLS 1.3 nếu cả clients và server hỗ trợ.
- Certificate có SAN DNS/IP phù hợp, chain đúng và chưa hết hạn.
- Private key được giữ trong Secret/secret store, không commit Git hoặc ghi vào logs.
- Không ép cipher suite cũ yếu; dựa trên Go crypto/TLS defaults khi phù hợp.
- Client không bật `insecure_skip_verify`.
- Tránh mixed-content/HTTP redirect không mong muốn, HSTS trên miền đúng sau khi kiểm thử.
- Nếu có proxy, kiểm tra TLS từ **browser→proxy** và **proxy→backend** theo policy.

Đừng đánh đồng “HTTPS hiển thị khóa xanh trên browser” với việc tất cả các đường nội bộ đều được mã hóa.

## 6. Basic Auth tích hợp: băm bcrypt và giới hạn quyền

### 6.1. Cơ chế

Prometheus web auth hỗ trợ:

```yaml
basic_auth_users:
  observer: '<PASTE_BCRYPT_HASH_FROM_APPROVED_GENERATOR>'
```

Giá trị trong dấu góc là **placeholder cố ý chưa hợp lệ**, không phải mật khẩu hay hash dùng được. Prometheus yêu cầu **bcrypt hash** trong `basic_auth_users`, không được viết plaintext password.

Trong web toolkit, danh sách người dùng xác thực qua Basic Auth có **quyền truy cập toàn bộ web server**; Basic Auth tích hợp **không phân read-only và admin per user**. Nếu cần nhiều vai trò/nhóm, triển khai authorization tại reverse proxy/gateway hoặc tách backend/tenant.

### 6.2. Tạo bcrypt hash an toàn

Có thể tạo bcrypt từ công cụ `htpasswd` trong terminal được cấp quyền:

```bash
htpasswd -nBC 12 observer
```

Lệnh yêu cầu nhập mật khẩu tương tác; output sẽ có dạng:

```text
observer:$2y$12$...bcrypt-hash-generated-at-runtime...
```

Lấy **chỉ chuỗi sau dấu hai chấm** cho `basic_auth_users.observer`; không ghi plaintext vào YAML hoặc commit hash/policy của môi trường thật vào một tutorial. Hash bcrypt không giải mã về plaintext trực tiếp, nhưng vẫn có thể bị thử mật khẩu offline khi tệp lộ; cần mật khẩu đủ mạnh, secret storage và rotation.

Trên vài phiên bản/tools, tiền tố bcrypt có thể `$2a$`/`$2b$`/`$2y$`. Kiểm tra Prometheus version/toolkit và chạy `promtool check web-config`. Không dùng `htpasswd -b` với password ở command line, vì history/process list có thể lộ.

### 6.3. File TLS + Basic Auth minh họa

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
  min_version: TLS12

basic_auth_users:
  observer: '<REPLACE_WITH_VALID_BCRYPT_HASH>'
  automation: '<REPLACE_WITH_ANOTHER_VALID_BCRYPT_HASH>'
```

Đây là **template không thể chạy nguyên trạng**; các placeholders phải thay bằng bcrypt thật trong secret-managed file ở staging, không chứa bí mật trong Git. Hai user chỉ là hai identities; **không** tự có quyền khác nhau.

### 6.4. Kiểm tra HTTP 401 và thành công

```bash
# Không cung cấp mật khẩu: kỳ vọng 401 (không phải 200)
curl -i \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  https://metrics.example.internal:9090/api/v1/query?query=up

# Với tài khoản được phép: curl prompt password, không đặt mật khẩu trong URL/CLI
curl -u observer \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  -G 'https://metrics.example.internal:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

Mật khẩu được nhập tương tác; cẩn trọng với shell/session recording và machine clients. Đừng đưa credential vào `https://user:pass@host/` trong Grafana/dashboards/chat hoặc query strings.

### 6.5. Basic Auth qua HTTP plaintext là không đủ

Basic Auth gửi một header `Authorization: Basic <base64>`; Base64 là **mã hóa biểu diễn**, không phải mã hóa bảo mật. Nếu HTTP plaintext giữa client→Prometheus, bất kỳ observer trên đường mạng có thể đọc credential. **Bắt buộc dùng TLS hoặc transport tunnel được bảo vệ**; đặt Basic Auth trực tiếp trên một HTTP endpoint public là sai.

### 6.6. Bcrypt cost và tải CPU

Bcrypt cost càng lớn càng tốn CPU, ảnh hưởng latency xử lý request. Bộ web toolkit khuyến cáo Basic Auth cho **một số ít clients**; với lượng nhiều người/automation, cân nhắc mTLS hoặc reverse proxy có quản lý danh tính chuyên dụng.

Không copy cost cực cao chỉ vì nghĩ “bảo mật hơn mà không có chi phí”. Đặt theo security policy, benchmark authentication throughput và rate limit login attempts/connection rate ở edge.

### 6.7. Chuyển mật khẩu và bảo vệ tệp

Nếu đổi user/password:
1. Chuẩn bị secret mới ở secret manager/Kubernetes Secret.
2. Xác nhận file `web.yml` được cập nhật atomic và có quyền đọc.
3. Kiểm tra `promtool check web-config` với file mới và TLS paths.
4. Kiểm tra user mới đăng nhập, user cũ hết quyền theo policy.
5. Cập nhật Grafana/automation clients theo planned rotation window.
6. Theo dõi `401`/rate of authentication failures và sự sống còn của probes.
7. Không giữ hai mật khẩu trùng/không cần thiết vô thời hạn.

Giới hạn Basic Auth: không có MFA, login session quản lý theo nhóm hoặc quyền read-only native. Dùng SSO/proxy khi nhu cầu vượt vài clients.

## 7. mTLS: khi máy khách cũng cần trình chứng chỉ

### 7.1. Server TLS khác client authentication

- **TLS server authentication**: client xác minh certificate của Prometheus.
- **mTLS**: Prometheus còn yêu cầu client trình X.509 certificate được cấp bởi CA tin cậy.
- mTLS giúp nhận dạng **client máy/dịch vụ**, nhưng **không tự cấp RBAC per-route/per-metric** trừ khi proxy/service có logic authorization dựa trên danh tính cert.

### 7.2. `web.yml` yêu cầu client certificate

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key
  min_version: TLS12
  client_ca_file: /etc/prometheus/tls/approved-client-ca.crt
  client_auth_type: RequireAndVerifyClientCert
```

**`RequireAndVerifyClientCert`** là lựa chọn cần thiết nếu policy thực sự yêu cầu client phải có certificate hợp lệ. Các giá trị như `NoClientCert` hoặc chỉ `RequestClientCert` không có cùng mức bắt buộc xác minh.

CA client dùng để xác minh người gọi **không nhất thiết giống** CA cấp certificate máy chủ. Giới hạn client SAN/issuance theo policy và verify trên staging. Việc client cert được CA cho phép ký không đồng nghĩa chỉ một team được query mọi dữ liệu; cần bảo vệ quyền phát hành/chuyển nhượng certificates.

### 7.3. Client curl mTLS

```bash
curl --cacert /etc/trust/prometheus-root-ca.crt \
  --cert /etc/client/certs/reader.crt \
  --key /etc/client/certs/reader.key \
  -G 'https://metrics.example.internal:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

Đường dẫn chỉ minh họa. Nếu bật thêm Basic Auth trong `web.yml`, client phải đáp ứng **cả hai** lớp theo cách web handler áp dụng. Trường hợp người dùng browser không dễ có client cert, có thể tách browser path qua SSO proxy và machine path qua mTLS gateway, tránh buộc mọi người dùng cài cert không cần thiết.

### 7.4. Hạn chế của mTLS trực tiếp tại Prometheus

- Revocation/certificate lifecycle phải có cơ chế ở CA/PKI/gateway.
- Nếu nhiều client certificates cùng hợp lệ, Prometheus không tự phân quyền query read-only theo nhóm chứng chỉ.
- Một cert bị mất có thể cấp quyền như client hợp lệ cho tới khi policy từ chối hoặc cert hết hạn.
- Client cert private key cần permission/rotation riêng, không nhúng vào file public.
- Self-scrape và probes có thể cần client cert hoặc một đường kiểm tra được kiểm soát.

**mTLS rất hữu ích cho workload identity**, nhưng không phải phần mềm phân quyền hoàn chỉnh.

## 8. Cấu hình client: Prometheus scrape chính mình, Grafana và promtool

### 8.1. Self-scrape sau khi web HTTPS/Basic Auth

Một job trong `prometheus.yml` có thể dùng:

```yaml
scrape_configs:
  - job_name: prometheus-self
    scheme: https
    static_configs:
      - targets:
          - metrics.example.internal:9090
    tls_config:
      ca_file: /etc/prometheus/trust/approved-ca.crt
      server_name: metrics.example.internal
    basic_auth:
      username: observer
      password_file: /etc/prometheus/secrets/self-scrape-password
```

Cấu hình này thuộc **client HTTP** vì Prometheus tự gọi chính endpoint `/metrics` của nó. Khi dùng Basic Auth, `password_file` chứa **plaintext password** phục vụ client login; phải mount dưới secret với quyền file tối thiểu, không dán vào Git hoặc logs. Nó **khác** `web.yml` vốn chứa bcrypt hash.

Điều kiện:
- `metrics.example.internal` phải resolve từ Pod/host và certificate SAN khớp.
- Không trỏ `127.0.0.1` nếu certificate chỉ có SAN DNS `metrics.example.internal`, trừ khi cấu hình `server_name` hợp lệ và client TLS thực hỗ trợ đúng.
- Password_file phải readable và được rotate đồng bộ với web server user.
- Nếu mTLS được bật, thêm `tls_config.cert_file` và `key_file` thích hợp.

### 8.2. Không bật `insecure_skip_verify` để “chữa” TLS

```yaml
# Không dùng làm cấu hình production:
tls_config:
  insecure_skip_verify: true
```

Tùy schema, việc này tắt bước xác minh server cert, có thể khiến client nối tới endpoint mạo danh và gửi password/bearer token. Lỗi handshake nên sửa SAN, CA chain, trust bundle, thời gian, `server_name` hoặc reverse proxy config.

### 8.3. Promtool có client config riêng

```yaml
# /etc/promtool/http-client.yml (template)
basic_auth:
  username: observer
  password_file: /etc/promtool/secrets/password
tls_config:
  ca_file: /etc/promtool/trust/prometheus-ca.crt
```

Ví dụ đọc:

```bash
promtool check healthy \
  --url=https://metrics.example.internal:9090 \
  --http.config.file=/etc/promtool/http-client.yml

promtool check ready \
  --url=https://metrics.example.internal:9090 \
  --http.config.file=/etc/promtool/http-client.yml
```

`--http.config.file` là cấu hình **client gửi HTTP requests**, không phải `--web.config.file` của Prometheus server. Kiểm tra CLI options theo binary version, không gán nhầm hai flag.

### 8.4. Grafana datasource cũng cần credential độc lập

Với Grafana dùng Prometheus làm datasource:
- Đặt URL `https://metrics.example.internal:9090` hoặc private reverse-proxy endpoint.
- Cấu hình certificate trust (CA) và Basic Auth/SSO/service credential theo hướng dẫn Grafana datasource và tổ chức.
- Không embed credential trong dashboard JSON/URL query.
- Không bật “Skip TLS verification” để qua lỗi CA một cách lâu dài.
- Dùng Grafana service identity riêng, không tái sử dụng tài khoản admin của con người.
- Test cả Explore/Panel queries và service-account permissions/SSO flows.

Một Grafana login hợp lệ **không tự bảo đảm** backend Prometheus đã có TLS/auth hoặc không còn đường API bypass.

### 8.5. Phân biệt các endpoint health với truy vấn dữ liệu

`/-/healthy` và `/-/ready` chỉ kiểm tra lifecycle. Kể cả chúng trả `200`, client đã auth và query `/api/v1/query` vẫn có thể lỗi do TSDB/query load. Ngược lại, khi Basic Auth được bật, một probe không đưa credential có thể nhận `401`; đừng vội kết luận Prometheus chết.

Nếu ở Kubernetes, probe strategy phải kiểm tra đúng transport/auth **trên đường Pod cần được giám sát**, không mở một unauthenticated Internet route chung chỉ để probe hoạt động.

## 9. Reverse proxy: bảo vệ cả UI và API bằng cùng một chính sách

### 9.1. Proxy không chỉ là TLS terminator

Một reverse proxy trước Prometheus có thể:
- Chấm dứt HTTPS ở biên và cung cấp certificates từ PKI/cert-manager.
- Gọi OIDC/OAuth2 authorization service để xác thực browser.
- Thực thi allow/deny theo nhóm, đường dẫn và HTTP method.
- Ghi audit logs (có redaction), rate limit, max request/body size, timeouts.
- Giới hạn nguồn kết nối bằng VPN/private network/IP allowlist khi cần.
- Chuyển lưu lượng tới Prometheus trên upstream private hoặc TLS/mTLS.

**Mặc định nên là deny** nếu không xác thực được; không cấu hình “auth error thì bỏ qua” để tránh mất dashboard.

### 9.2. SSO/OIDC hoạt động ở tầng nào?

Prometheus server bản thân **không có bộ OIDC login/consent/session/RBAC doanh nghiệp trong `web.yml`**. Mô hình hay dùng:

```mermaid
sequenceDiagram
  participant Browser
  participant Proxy as Nginx/Gateway
  participant Auth as OAuth2 Proxy
  participant IdP as OIDC Provider
  participant P as Prometheus
  Browser->>Proxy: GET /graph (HTTPS)
  Proxy->>Auth: auth_request /oauth2/auth
  alt Session chưa được xác thực
    Auth-->>Proxy: 401
    Proxy-->>Browser: 302 /oauth2/start
    Browser->>Auth: OIDC login flow
    Auth->>IdP: Authorization Code / PKCE theo config
    IdP-->>Auth: Identity claims
    Auth-->>Browser: Session cookie + redirect
  else Session hợp lệ
    Auth-->>Proxy: 202 allowed
    Proxy->>P: GET /graph (private upstream)
    P-->>Proxy: UI content
    Proxy-->>Browser: 200
  end
```

Sơ đồ là khái niệm. Cấu hình thực phụ thuộc OAuth2 Proxy/IdP release, cookie domain/SameSite/CSRF, callback URL, user/group claim và proxy security policy. Không viết IdP client secret vào Nginx/Ingress YAML công khai.

### 9.3. Nginx fragment với `auth_request`

Ví dụ một Nginx và OAuth2 Proxy chạy trên **cùng host** với Prometheus, Nginx nghe HTTPS `443`; Prometheus chỉ nghe `127.0.0.1:9090`. Đây là **mẫu minh họa**, chưa có đầy đủ OIDC provider setup và policy quản trị production:

```nginx
server {
    listen 443 ssl;
    server_name metrics.example.internal;

    ssl_certificate     /etc/nginx/tls/metrics.crt;
    ssl_certificate_key /etc/nginx/tls/metrics.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # OAuth2 Proxy handles login/callback at /oauth2/.
    location /oauth2/ {
        proxy_pass http://127.0.0.1:4180;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
    }

    # Internal auth subrequest. Do not make this route public.
    location = /oauth2/auth {
        internal;
        proxy_pass http://127.0.0.1:4180/oauth2/auth;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Uri $request_uri;
    }

    # Defense-in-depth: block mutating paths at the edge.
    location ^~ /api/v1/admin/ {
        return 403;
    }
    location = /-/reload { return 403; }
    location = /-/quit   { return 403; }

    # API: fail with HTTP 401/403, not an HTML login redirect.
    location /api/ {
        auth_request /oauth2/auth;
        proxy_pass http://127.0.0.1:9090;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Authorization "";
    }

    # Browser UI and other endpoints still require auth.
    location / {
        auth_request /oauth2/auth;
        error_page 401 = @oauth2_signin;
        proxy_pass http://127.0.0.1:9090;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Authorization "";
    }

    location @oauth2_signin {
        return 302 /oauth2/start?rd=$scheme://$host$request_uri;
    }
}
```

**Bắt buộc review trước production:**
- `127.0.0.1` chỉ đúng khi các processes cùng network namespace/host; trong Kubernetes sidecars có thể dùng `localhost`, còn Nginx và Prometheus ở Pods khác phải dùng Service DNS nội bộ và NetworkPolicy/TLS upstream.
- Cấu hình OAuth2 Proxy đầy đủ `--reverse-proxy`, `--trusted-proxy-ip`, `--oidc-issuer-url`, `--client-id`, callback/session/claims ở bên ngoài đoạn Nginx này; không tự suy “auth_request=202” là mọi nhóm có quyền xem.
- Khi có `location /oauth2/`, đường này chỉ phục vụ chính OAuth2 Proxy đã được khóa ingress/session; không để nó proxy tự do tới URL arbitrary.
- Nginx location precedence, URL normalization, path encodings và Ingress rewrites phải kiểm thử để tránh bypass path policies.
- `Host` và `X-Forwarded-*` cần được xác định bởi **trusted ingress**; giới hạn virtual host/catch-all server và không tin headers client cung cấp.
- `proxy_set_header Authorization ""` ngăn vô tình truyền token browser tới upstream HTTP. Nếu upstream cũng cần Basic Auth/mTLS, cấu hình credential kỹ thuật có kiểm soát ở tầng đúng, không vô tình loại credential bắt buộc.
- Phần `/api/` chỉ kiểm tra auth; **muốn RBAC read-only**, cần đặt thêm **authorization policy thực** (OIDC group claim/token scope, gateway ACL) thay vì coi ví dụ là đã tách quyền.
- Rate limiting/request limits và upstream TLS/HA cần được bổ sung theo deployment profile.

### 9.4. Vì sao API nên trả 401 thay vì redirect trang login?

Browser gọi `/graph` khi chưa có session có thể cần `302` tới `/oauth2/start`. Nhưng Grafana/promtool/curl gọi `/api/v1/query` thường mong:
- `401 Unauthorized` khi thiếu/không hợp lệ credential.
- `403 Forbidden` khi đã được nhận dạng nhưng **không đủ quyền**.
- `200` khi request hợp lệ và query thành công.

Nếu proxy trả `302` HTML login cho một JSON API client, Grafana có thể báo lỗi parse JSON/HTML, hoặc automation lặp redirect mà không hiểu nguyên nhân. Tách logic **browser** và **API machine clients**; test từng path.

### 9.5. HTTP API và Web UI có thể đi qua hai vhosts

Một kiến trúc mạnh hơn:
- `metrics-ui.example.internal`: browser SSO, nhóm người dùng được phép, UI.
- `metrics-api.example.internal`: mTLS hoặc bearer machine identity, chỉ allow GET/POST query routes cần thiết, không login redirect.
- Cả hai upstream tới cùng một private Prometheus, nhưng **không có direct path** khác.
- Quyền nhóm/route và audit khác nhau theo use case.

Đây là **mẫu kiến trúc**, không buộc hai hostname trong mọi cluster. Nếu hai vhosts share một upstream, không để vhost API vô tình mở quyền mà UI vhost đã khóa.

### 9.6. RBAC: hỏi một user hợp lệ *được làm gì*

Bảng ví dụ:

| Nhóm/quyền | UI/query | Targets/status/config | Federation | Admin/lifecycle |
| --- | --- | --- | --- | --- |
| Viewer | Có nếu được cho phép | Có thể giới hạn theo chính sách | Mặc định không | Không |
| Operator | Query + quan sát targets | Có theo need-to-know | Có thể cho phép service identity | Không qua public ingress |
| Automation | API cụ thể theo action/scope | Theo allowlist | Khi nhu cầu xác minh | Không |
| Break-glass admin | Tùy chính sách và audit | Có | Theo mục đích | Chỉ qua path quản trị cách ly; ưu tiên CLI/ops control |

Prometheus local Basic Auth **không tự áp bảng này**. Phải dùng gateway/SSO group authorization, network-level separation hoặc kiến trúc data isolation phù hợp. Nếu proxy chỉ xác minh “đã đăng nhập”, mọi nhóm đã login vẫn truy cập tất cả API được proxy forward.

## 10. Đường dẫn và URL sau reverse proxy: `external-url` và `route-prefix`

### 10.1. Vấn đề subpath

Nếu người dùng truy cập Prometheus tại:

```text
https://monitor.example.internal/prometheus/
```

trong khi process lắng nghe `http://127.0.0.1:9090`, các links/callbacks/redirects cần biết base URL. Prometheus có flags:
- `--web.external-url`: URL công khai của Prometheus, dùng tạo liên kết và có thể chứa path prefix.
- `--web.route-prefix`: tiền tố các internal HTTP routes, default là path của `--web.external-url`.

### 10.2. Mẫu giữ nguyên prefix

Ví dụ:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.external-url=https://monitor.example.internal/prometheus/ \
  --web.route-prefix=/prometheus
```

Proxy forward path giữ nguyên `/prometheus/...` tới Prometheus (không strip). Phải kiểm tra vì proxy rewrite semantics có thể đổi tùy `proxy_pass` trailing slash/Nginx location.

### 10.3. Mẫu proxy strip prefix

Nếu proxy nhận `/prometheus/...` rồi strip prefix trước khi gửi upstream `/...`:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.external-url=https://monitor.example.internal/prometheus/ \
  --web.route-prefix=/
```

Tương ứng proxy phải rewrite URL đúng và **áp auth/routing policy cả trước/sau rewrite**. Không nên áp nguyên cờ rồi coi API tự khớp nếu proxy path mapping khác.

### 10.4. Lỗi thường gặp

- Trang web tải được nhưng JS/CSS 404: route prefix/rewrite sai.
- Query API trả 404 dưới subpath: client gọi `/api/v1/query` thay `/prometheus/api/v1/query` hoặc proxy strip sai.
- Redirect vòng lặp `http↔https`: `external-url`/`X-Forwarded-Proto`/TLS termination không đồng bộ.
- Grafana datasource URL có subpath sai hoặc auth cookie `Path` sai.
- Rule `location /api/` không bảo vệ `/prometheus/api/` được rewrite theo cách khác.

**Bảo mật quan trọng:** Không kết luận “route `/api/v1/admin/` đã bị deny” trước khi test với prefix/encodings/URL normalization và các alternate ingress routes.

## 11. Bảo vệ API quản trị và lifecycle: tắt ở nguồn trước khi lọc proxy

### 11.1. Flag mặc định

Trong Prometheus Server:
- `--web.enable-admin-api`: bật các HTTP API có hành động quản trị, **disabled mặc định**.
- `--web.enable-lifecycle`: bật `/-/reload` và `/-/quit` qua HTTP, **disabled mặc định**.
- `--web.enable-remote-write-receiver` và `--web.enable-otlp-receiver`: các endpoints nhận dữ liệu đầu vào, **không nên bật nếu không thực sự cần**.

Chỉ cho phép hoạt động khi kiến trúc yêu cầu và có network/auth/authorization controls tương ứng. Tắt flag **ở process** mạnh hơn chỉ ẩn nút trong UI hoặc deny một số routes tại proxy.

### 11.2. Admin API có thể tác động dữ liệu

Ví dụ các API quản trị (chỉ mô tả, **không** chạy) có thể gồm:
- Xóa time series theo selectors.
- Clean tombstones.
- Snapshot TSDB theo API.

Không mở `/api/v1/admin/tsdb/...` ra Internet hay cho viewer gọi. Những hành động này có tác động dữ liệu/IO và có thể không dễ khôi phục. Ở bài học này **không cung cấp lệnh ghi** để thử trên server thật.

### 11.3. Reload và quit khác readiness

`/-/reload`/`/-/quit` chỉ được bật với `--web.enable-lifecycle`. Nếu ai có quyền gọi:
- `/-/reload` có thể áp config/rules mới.
- `/-/quit` có thể yêu cầu process shutdown.
- Một API client không kiểm soát hoặc CSRF-like misuse có thể làm mất availability nếu route được expose.

Prometheus có thể reload config bằng signal hoặc Operator config-reloader theo quy trình nội bộ, không nhất thiết cần public lifecycle HTTP. Trong mô hình Operator, để operator/reloader thực hiện reload qua kênh private nhưng ingress deny lifecycle; cần test reloader vẫn hoạt động.

### 11.4. Chặn ở nhiều tầng

Phòng thủ theo tầng:
1. Giữ các flags nhạy cảm **disabled** nếu không cần.
2. Ingress/proxy allowlist machine identities và routes cụ thể.
3. NetworkPolicy/firewall chỉ cho clients cần thiết tiếp cận backend.
4. Service không public `NodePort`/`LoadBalancer` khi không yêu cầu.
5. Audit logs, change approvals, egress/ingress metrics.
6. Test 403/404 cho paths denied từ phía external client.
7. Test direct backend address không thể truy cập từ mạng ngoài.

**Không chỉ dựa vào regex deny `/admin/` ở Nginx** khi còn đường khác tới cùng process.

### 11.5. Các route GET cũng có tác động availability

Ngay cả nếu tất cả mutating APIs đều disabled, một user được quyền query vẫn có thể gây tải cao:
- Range query quá rộng, rất nhiều points.
- Regex label matcher quét cardinality lớn.
- Query đồng thời nhiều từ automation.
- Metadata API liệt kê rất nhiều series.

Cần kết hợp query limits/timeout/concurrency của Prometheus, rate limiting tại gateway và policy cho per-user/per-client quotas khi khả dụng. Basic Auth không tự tạo resource quota riêng cho mỗi username.

## 12. Trusted headers và các lối bypass ở reverse proxy

### 12.1. Header nguồn nào có thể tin?

Các headers `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto`, `X-Forwarded-User` hoặc `X-Auth-Request-Email` có thể do **client cố ý giả mạo** nếu proxy forward nguyên trạng mà không overwrite/validate.

Nguyên tắc:
- Chỉ tin headers từ một **trusted proxy hop** qua network path đã hạn chế.
- Nginx/Ingress phải overwrite headers liên quan đến identity/client address khi có nguồn bên ngoài.
- OAuth2 Proxy `--reverse-proxy` cần `--trusted-proxy-ip` phù hợp; không để trust all sources.
- Không dùng `X-Forwarded-User` làm quyết định admin nếu chưa xác minh nó do auth gateway **ký/đảm bảo**.
- Ngăn clients gọi trực tiếp OAuth2 Proxy `/auth` như một open authentication oracle và ngăn gọi Prometheus trực tiếp.

### 12.2. Hai trường hợp không nên trộn

**Case A:** Proxy xác thực browser OIDC, gửi plain HTTP vào Prometheus private. Hợp lệ khi trust boundary chấp nhận plain internal hop, NetworkPolicy/localhost bảo vệ đường đi. Nhưng một client truy cập trực tiếp Prometheus sẽ bypass SSO.

**Case B:** Prometheus cũng bật mTLS/Basic Auth upstream. Khi đó reverse proxy phải đóng vai **client đã được cấp quyền**, cung cấp cert/credential kỹ thuật cho upstream và bảo vệ được Secret đó. Nếu Nginx đã strip `Authorization` như ví dụ ở phần 9, đừng kỳ vọng Basic Auth phía Prometheus tự thành công. Chọn mô hình trách nhiệm rõ ràng và validate end-to-end.

### 12.3. Path normalization và method policy

Một proxy rule `location /api/v1/admin/` chưa chắc bao trùm mọi URL sau:
- Encoded slash/dot segments và URL normalization.
- URL có path prefix do `external-url`/`route-prefix`.
- HTTP method khác GET/POST hoặc forwarded headers thay đổi.
- Một Ingress thứ hai trỏ cùng Service.
- `kubectl port-forward` được RBAC cho phép hoặc NodePort public.

Một chính sách tốt dùng **allowlist** những endpoints cần thiết cho viewer/automation, kiểm soát method, và disable admin/lifecycle flags tại nguồn. Đừng dạy người học tự thử bypass trên mạng không có quyền; bài lab chỉ kiểm tra các paths trong staging được cấp phép.

### 12.4. Browser sessions, cookies và CSRF

SSO proxy thường thiết lập session cookie:
- Cần `Secure` khi HTTPS, `HttpOnly` và `SameSite` phù hợp.
- Callback/redirect URL phải được allowlist để tránh open redirect.
- OAuth2 Proxy session secret không chứa trong ConfigMap công khai.
- Session revoke/logout, IdP group membership, MFA, token expiry và rotation theo chính sách.
- CSRF protections phải được cấu hình tại OAuth2 Proxy/IdP; đừng mặc định reverse proxy bất kỳ đã có chúng.

**AuthN đúng mà redirect/session sai có thể gây login loop hoặc đánh cắp session**; đây là một phần bảo vệ giao diện chứ không chỉ cấu hình Prometheus.

### 12.5. Độ sẵn sàng của IdP và proxy

Khi IdP/OAuth2 Proxy down:
- Browser có thể mất khả năng đăng nhập mới.
- Các phiên đã tồn tại có thể tiếp tục hoặc hết hạn theo cấu hình session cache.
- API clients phụ thuộc bearer token issuance có thể fail.
- Prometheus scraping/alerting bên trong không nên tự dừng chỉ vì proxy UI down nếu chúng không đi qua cùng critical auth path.

Thiết kế HA/redundancy của proxy và auth service theo RTO, đồng thời giám sát 401/403/5xx/redirect loops. Không bật fail-open khi IdP down trừ khi chính sách explicit, có kiểm soát và ghi nhận rủi ro.

## 13. Kubernetes: Ingress TLS, private Service và NetworkPolicy

### 13.1. Ba đường truy cập có thể tồn tại cùng lúc

Trong Kubernetes, một Prometheus instance thường được truy cập qua:
- **Ingress/Gateway**: URL cho browser/Grafana bên ngoài cluster.
- **ClusterIP Service → Pod**: các clients trong cluster như Grafana, Alertmanager, sidecar, self-scrape hoặc automation.
- **Kubernetes API port-forward/exec**: con đường quản trị được cho phép qua RBAC, không nhất thiết đi qua Ingress.

```mermaid
flowchart TD
  INTERNET["User/VPN / outside cluster"] --> IN["Ingress TLS + SSO"]
  IN --> SVC["Private ClusterIP Service"]
  GRAF["Grafana / internal service"] --> SVC
  SVC --> POD["Prometheus Pod :9090"]
  K8S["Kubernetes API + RBAC"] --> PF["kubectl port-forward permissions"]
  PF --> POD
  NPC["NetworkPolicy/CNI enforcement"] -.-> POD
```

Khi bảo mật, phải định nghĩa **ai có quyền vào mỗi đường**. NetworkPolicy có hiệu lực khi CNI hỗ trợ; nó không thay thế Kubernetes RBAC của `pods/portforward` hoặc việc cấu hình public cloud load balancer.

### 13.2. Ingress TLS có thể chỉ mã hóa browser → ingress

Ví dụ `Ingress` nguyên lý:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: prometheus-ui
  namespace: monitoring
spec:
  ingressClassName: internal-nginx
  tls:
    - hosts:
        - metrics.example.internal
      secretName: prometheus-ingress-tls
  rules:
    - host: metrics.example.internal
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: prometheus-web
                port:
                  number: 9090
```

**Lưu ý:** Đây là skeleton, **chưa có SSO/auth**; `internal-nginx`, `prometheus-web` và `prometheus-ingress-tls` là tên cần được xác minh, không chắc có sẵn trong cluster. Không áp riêng manifest này rồi tuyên bố UI đã an toàn.

Với Ingress TLS termination phổ biến:
- Client → Ingress: **HTTPS**.
- Ingress → backend Service/Pod: **có thể là HTTP plain** trừ khi controller/backend protocol/mTLS được cấu hình riêng.
- Ingress class, load balancer network exposure và auth annotations tùy controller.

Nếu chính sách yêu cầu mã hóa east-west traffic, phải bật TLS/mTLS cho upstream hoặc service mesh/gateway phù hợp, và xác minh cả hai chặng.

### 13.3. SSO ở Ingress là controller-specific

Với **ingress-nginx** và một OAuth2 Proxy đã triển khai, có cơ chế external auth qua các annotations dạng:

```yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/auth-url: "https://auth.example.internal/oauth2/auth"
    nginx.ingress.kubernetes.io/auth-signin: "https://auth.example.internal/oauth2/start?rd=$escaped_request_uri"
```

Đây là **fragment minh họa dành cho ingress-nginx**, không phải thuộc tính chung của mọi Gateway API/Ingress controller. Không áp dụng URL placeholder; cần xác nhận OAuth2 Proxy session policy, auth service reachability, group-level authorization, ingress trusted headers và fail-closed behavior.

**Cảnh báo:** Annotation `auth-signin` có thể redirect cả `/api/` request đến HTML login. Với machine API, dùng route/Ingress riêng hoặc controller policy để trả 401/403 thay vì 302; không mặc định annotation tự xử lý.

### 13.4. NetworkPolicy chỉ cho ingress controller chạm Prometheus web port

Ví dụ policy giới hạn **ingress** đến Pods Prometheus, với labels giả định:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-web-ingress
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      operator.prometheus.io/name: platform
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-internal
          podSelector:
            matchLabels:
              app.kubernetes.io/name: ingress-nginx
      ports:
        - protocol: TCP
          port: 9090
```

**Đây là policy mẫu chưa đủ cho mọi deployment**. Nếu áp dụng nguyên vẹn:
- Chỉ Pods/Namespaces match labels được phép ingress tới port 9090 theo policy này; self-scrape trực tiếp, Grafana in-cluster, Prometheus replicas khác, Kubelet probes hoặc Operator config-reloader có thể bị tác động tùy đường đi/CNI.
- Nếu `podSelector` không match Prometheus Pod thực, policy có thể **không bảo vệ Pod nào**.
- Nếu CNI không enforce NetworkPolicy, khai báo tồn tại nhưng không chặn traffic.
- Nguồn từ node/kubelet, `hostNetwork`, external LoadBalancer và port-forward có các ngoại lệ/semantics tùy CNI/Kubernetes; không được tự suy chúng đã bị khóa.
- Policies có tính **additive**: một NetworkPolicy khác có thể cho phép thêm nguồn; phải xem tổng policies đang chọn Pod.
- Rule chỉ định `Ingress` không hạn chế egress từ Prometheus tới exporters/Alertmanager/remote_write. Nếu có default-deny egress, cần mở các destinations được phép riêng.

**Quy trình đúng:** Kiểm tra labels thật, đặt deny-default/allowlist được review và thử các đường **allowed/denied** ở staging bằng Pods đại diện cho từng trust domain.

### 13.5. Không để API mở qua Service khác

Trong một cluster có thể tồn tại:
- Service `prometheus-operated` do Operator tạo.
- Một Service `prometheus-web` cho Ingress.
- Một Service `prometheus-public` do chart cũ.
- `NodePort` hoặc public `LoadBalancer` không còn được dùng.
- Direct Pod IP trong overlay network.
- `kubectl port-forward` từ người có RBAC.

**Không chỉ kiểm tra Ingress**. Kiểm kê Services/types/external IPs, network rules, routes và RBAC `pods/portforward`. Những ai có `port-forward` tới Prometheus không tự tuân thủ SSO Ingress; xem quyền này là privileged path, cần audit.

### 13.6. Probes khi chuyển từ HTTP sang HTTPS+auth

Kubelet thường dùng `httpGet` theo `scheme: HTTP/HTTPS`, nhưng Basic Auth/mTLS tạo thêm yêu cầu:
- HTTPS probe phải dùng `scheme: HTTPS` và endpoint phù hợp; **theo tài liệu Kubernetes, kubelet HTTPS HTTP probe bỏ qua xác minh chứng chỉ máy chủ**. Vì vậy probe thành công không chứng minh CA/SAN đúng; cần một client kiểm tra TLS độc lập có xác minh.
- Basic Auth cần credentials; không đặt plaintext Basic header thủ công trong manifest commit.
- Một số images không có shell/curl cho `exec` probe.
- Operator có thể tự quản lý probes; chỉnh thẳng StatefulSet do Operator tạo có thể bị reconcile.
- Nếu proxy TLS nằm ở Ingress nhưng Pod vẫn HTTP private, liveness/readiness nội bộ có thể giữ HTTP; **chỉ hợp lệ khi direct Pod access được khóa theo trust boundary**, không lộ path ra Internet.

**Không chữa readiness `401` bằng cách public toàn bộ `/-/ready`/`/metrics` không cần xác thực.** Chọn một đường probe riêng biệt đáng tin hoặc cơ chế client credential được quản lý theo product/Operator release; kiểm tra probes sau rollout.

## 14. Secrets, TLS lifecycle và phân vùng quyền

### 14.1. Kubernetes Secret không tự là encryption-at-rest hoàn chỉnh

Secret objects trong Kubernetes chứa base64-encoded data; **base64 không phải encryption**. Cần:
- RBAC `get/list/watch secrets` tối thiểu.
- Encryption at rest cho etcd theo cluster policy.
- Secret manager/ExternalSecrets/CSI integration nếu được dùng.
- ServiceAccount tokens có scope, audience, expiry thích hợp.
- Hạn chế CI/GitOps logs không in payload, không commit TLS private key hoặc mật khẩu.
- Pod volume mount permissions và protection khi backup/snapshot.

Đừng đưa bcrypt hash, plaintext client password hoặc bearer tokens vào wiki/changelog/public Git chỉ vì “đã mã hóa”.

### 14.2. Bảo vệ máy chủ cần ít nhất ba nhóm bí mật

| Bí mật | Ai dùng | Cách xử lý |
| --- | --- | --- |
| TLS server cert/private key | Prometheus hoặc Ingress/Gateway | PKI/cert-manager/Secret; rotate, không log private key |
| Bcrypt hash trong `web.yml` | Prometheus web authentication | Secret-managed file; mật khẩu gốc không commit |
| Plaintext client password/mTLS client key | Grafana, promtool, Prometheus self-scrape | Secret file/credential store, rotate và scope riêng |
| OAuth2/OIDC client secret/session secret | OAuth2 Proxy | IdP secret manager, never inline public |
| Remote-write/scrape bearer token | Prometheus outbound HTTP clients | Khác trust boundary; không tái dùng auth vào Web UI |

Có thể cần thêm CA bundles, JWT signing keys, proxy service certificates và Alertmanager cluster keys; chúng có vòng đời khác nhau, không đồng nhất thành “một secret cho monitoring”.

### 14.3. Certificate renewal checklist

1. Xác nhận issuer/CA và SAN của hostname mà clients thật gọi.
2. Xem thời điểm hết hạn, alert trước hạn theo policy.
3. Phát hành cặp cert/key mới và kiểm tra key match.
4. Publish qua file/Secret update atomic, tránh trạng thái cert mới/key cũ.
5. Đảm bảo Pod/container UID/GID vẫn đọc được file sau mount update.
6. Với cert-manager/Kubernetes projected Secrets, xem rollout/reload semantics của app/proxy.
7. Kiểm tra một client với CA đúng, một client với CA sai và mTLS client cert case.
8. So response codes, handshake latency, self-scrape, Grafana datasource và liveness.
9. Sau rotation, thu hồi cert/key cũ nếu policy/PKI hỗ trợ; giữ audit và rollback plan.
10. Không thay token/cert của tất cả components cùng lúc khi chưa biết dependencies.

### 14.4. HSTS và response headers

Exporter-toolkit web configuration có `http_server_config.headers` hỗ trợ một số security headers. Ví dụ:

```yaml
http_server_config:
  headers:
    X-Frame-Options: deny
    X-Content-Type-Options: nosniff
    Strict-Transport-Security: max-age=31536000
```

**Chỉ bật HSTS sau khi xác minh toàn bộ hostname/subdomains cần hỗ trợ HTTPS** và yêu cầu preload/includeSubDomains nếu có. Một header HSTS sai có thể khiến browser cưỡng chế HTTPS trên domain/subdomain chưa sẵn sàng. Headers có thể đặt ở reverse proxy thay vì Prometheus, nhưng cần tránh conflicting/duplicate headers. `Content-Security-Policy` cần thiết kế theo tài nguyên UI/scripts của phiên bản Prometheus; không áp một CSP cực chặt làm vỡ UI.

### 14.5. Audit và hạn chế lưu dữ liệu nhạy cảm

Proxy có thể log:
- Timestamp, user/service identity đã xác minh.
- Request path/method, response status, latency, source network context.
- Request ID/correlation ID, route/policy decision.
- Rate-limit/auth failures theo aggregate.

**Không log**:
- `Authorization` header, cookies, bearer tokens, OAuth codes.
- TLS client private keys, basic password.
- Full query strings nếu PromQL chứa nhãn/values nhạy cảm; tốt hơn redact/truncate theo policy.
- Nội dung `/api/v1/query` response hay raw labels trên log không cần thiết.

Lưu log theo retention/access controls, không tạo thêm một nơi rò rỉ metrics trong chính hệ thống audit.

## 15. Availability và DoS khi API đã được xác thực

### 15.1. Auth không chặn truy vấn tốn tài nguyên

Ngay cả một người dùng đã SSO login hợp lệ có thể tạo:
- Một query_range rất dài với step quá nhỏ.
- Regex matchers rộng, join nhiều series.
- Hàng trăm requests đồng thời từ dashboard refresh.
- Một automation gọi `/api/v1/series` với selector quá rộng.

Đặt:
- Prometheus `--query.timeout`, `--query.max-samples` và `--query.max-concurrency` theo workload/version.
- Web server `--web.max-connections` và request timeout khi phù hợp.
- Rate limit/token bucket ở reverse proxy/gateway theo authenticated identity/IP.
- Query caching/ruler/recording rules cho dashboards hot paths nếu phù hợp.
- Resource limits (CPU/memory) và alerts về query/TSDB health, cardinality, error rate.

Giới hạn phải **có nguyên tắc**: chặn abuse mà không cắt các dashboard/alerting rules quan trọng do traffic burst hợp lệ.

### 15.2. Một chính sách timeout cần ba phía

1. Client/Grafana timeout.
2. Reverse proxy request/read timeout.
3. Prometheus `--query.timeout` và server timeouts.

Nếu proxy timeout 10s, Prometheus query timeout 2m, một query hợp lệ cần 30s có thể tạo 504 dù Prometheus vẫn đang chạy. Không “chữa” bằng cách tăng mọi timeout vô hạn. Đo p95/p99 và thiết kế recording rules/caching/limits.

### 15.3. Basic Auth với bcrypt có thể làm nghẽn CPU nếu quá nhiều clients

Bcrypt verification tốn CPU; exporter-toolkit có cache behavior nhưng vẫn cần rate limit và brute-force protection ở proxy khi nhiều users. Với hàng nghìn user/requests, OIDC proxy/mTLS gateway thường phù hợp hơn Basic Auth server đơn giản.

### 15.4. Kết nối dashboard không được ảnh hưởng alert rules

Một instance Prometheus có query burst có thể ảnh hưởng rule evaluation và scrapes do cùng CPU/memory/TSDB. Thiết kế:
- Tách query-serving replicas/Thanos/Mimir query frontend nếu workload lớn.
- Giới hạn Grafana query concurrency/refresh, tránh panels regex đắt.
- Đặt ưu tiên cho alerting critical path với HA và resource headroom.
- Theo dõi `prometheus_rule_group_iterations_missed_total`, query duration, CPU throttling.

**Một cấu hình HTTPS/SSO an toàn nhưng làm Prometheus chậm hoặc alert mất là một triển khai chưa đạt yêu cầu vận hành**.

## 16. Rollout an toàn: từ truy cập HTTP tự do sang HTTPS + auth

### 16.1. Kiểm kê consumers trước khi bật auth

Liệt kê tất cả:
- Browser UI users và Grafana datasources.
- Prometheus self-scrape, Federation `/federate` và monitoring độc lập.
- `promtool`/curl/automation/API jobs.
- Alertmanager, exporter targets, remote_write clients và các webhook nhận dữ liệu (phân biệt outbound).
- Kubernetes probes, reverse proxy readiness/metrics.
- Operator config-reloader và lifecycle HTTP nếu bật.
- Internal services/query frontends đang gọi trực tiếp cổng 9090.
- Network exposures: Ingress, Services, NodePorts, LBs, Pod access, port-forward RBAC.

Nếu chưa biết một client quan trọng có đang gọi HTTP API ẩn danh hay không, chuyển đổi abrupt có thể làm mất dashboards/alerts. Dùng metrics/logs tại proxy và service inventory để xác định.

### 16.2. Lộ trình canary 12 bước

1. **Design review:** Chốt trust boundaries, authn/authz/RBAC, data sensitivity và threat model.
2. **Chọn mô hình:** Direct TLS + Basic Auth/mTLS hoặc reverse proxy OIDC; xác nhận upstream encryption policy.
3. **Tạo secrets:** CA, server cert/key, bcrypt hash, machine credentials với scope/rotation.
4. **Validate configs:** `promtool check web-config`, proxy config lint/test, Kubernetes manifests/CRD schema.
5. **Bật trên staging:** Separate listener/host hoặc test environment; không public 9090.
6. **Test anonymous denied:** UI, PromQL API, metadata, federation, `/metrics` theo policy.
7. **Test valid viewer:** Query allowed, những route forbidden bị chặn, browser login/redirect hoạt động.
8. **Test machine integrations:** Grafana, promtool, self-scrape, monitoring probes và federation nếu có.
9. **Test certificate cases:** CA trusted/untrusted, hostname mismatch, expired cert (test fixture), client mTLS valid/invalid.
10. **Test bypass:** External Service IP/NodePort/Pod direct routes/port-forward permissions theo phạm vi cấp phép, proxy alternate vhosts và headers.
11. **Đo ảnh hưởng:** 401/403/5xx, login p95, Grafana query errors, scrape `up`, Prometheus rule health, remote write.
12. **Deploy theo đợt:** Canary, observation window, rollback có chủ đích, secret rotation runbook, owner/on-call và audit evidence.

### 16.3. Rollback không được mở public API

Nếu sau bật SSO Grafana 401 hàng loạt, rollback an toàn là:
- Khôi phục route/credential **đã được kiểm soát** hoặc switch sang previous known-good proxy config.
- Tạm dùng access gateway/VPN được phê duyệt cho operator cần điều tra.
- Khôi phục Grafana datasource service identity.
- Giữ các admin/lifecycle flags disabled.
- Không đổi Service từ ClusterIP sang LoadBalancer public và không tắt toàn bộ auth để “hết 401”.

### 16.4. Nhận diện người phụ trách

Bảng owner mẫu:

| Hạng mục | Owner chịu trách nhiệm |
| --- | --- |
| PKI/cert rotation | Security/Platform |
| OAuth2 Proxy/IdP/roles | Identity/SSO team |
| Ingress/Gateway/NetworkPolicy | Platform/Kubernetes |
| Prometheus web config/flags | Observability |
| Grafana datasource machine identity | Grafana/Observability |
| Secrets at rest/backup | Security/Cloud |
| Alerts về auth/TLS/availability | On-call Observability |
| Audit review | Security/Compliance |

Một triển khai thường thất bại không phải do YAML sai mà vì **không ai sở hữu vòng đời credential** hoặc người dùng mới không có quy trình cấp quyền.

## 17. Lab chỉ đọc: kiểm tra TLS, authentication, API và đường bypass

### 17.1. Chuẩn bị môi trường

Các bước sau là **bài thực hành để người học tự chạy trên staging được cấp quyền**, không phải ghi nhận đã chạy trong quá trình tạo tài liệu. Cần có:
- Prometheus test và một URL HTTPS được phép truy cập.
- TLS CA/trust bundle do tổ chức phê duyệt.
- Một user test hoặc machine identity với secret riêng.
- Reverse proxy/OAuth2 Proxy (nếu có), quyền xem cấu hình ở mức read-only.
- Grafana datasource test, quyền xem metrics/alerts của staging.
- Một client **không có quyền** và một client **được cấp quyền** để so policy.
- Kubernetes cluster chỉ nếu đang chạy kiểu Kubernetes; không cần tự tạo cluster mới.

**Không** thử quét mạng, đoán mật khẩu, bypass authentication hoặc kích hoạt API quản trị trên một hệ không được phép. Không dán credentials, cookies, TLS private keys hay raw sensitive query results vào bài nộp.

### 17.2. Bước 1 — Xác định đúng listener và mode

```bash
prometheus --version

prometheus --help | grep -E \
  -- '--web.config.file|--web.listen-address|--web.external-url|--web.route-prefix|--web.enable-admin-api|--web.enable-lifecycle'
```

Các flags có thể khác theo release. Ghi:
- Prometheus binary version.
- UI/API public hostname, scheme, port, path prefix.
- Đường Prometheus listener private (nếu có) và reverse proxy.
- Auth pattern đang áp: direct TLS+Basic Auth, mTLS hoặc proxy SSO.
- Admin/lifecycle enabled hay disabled.
- Người và machine clients được phép.

### 17.3. Bước 2 — Validate `web.yml` có sẵn

```bash
promtool check web-config /etc/prometheus/web.yml
```

Dùng path thực đã được tổ chức cấp; **không ghi đè** file trong lab. Lệnh này kiểm tra schema web server config, không xác minh đầy đủ certificate chain/hostname hoặc network exposure. Với Nginx/Ingress, dùng config validation của proxy/controller theo hướng dẫn riêng và xem generated configuration.

### 17.4. Bước 3 — Kiểm tra TLS chain/hostname/hạn

```bash
openssl s_client \
  -connect metrics.example.internal:9090 \
  -servername metrics.example.internal \
  -verify_return_error </dev/null
```

Nếu endpoint dùng CA enterprise riêng, phải thêm trust store/CA file theo phiên bản OpenSSL được phép; không diễn giải `verify error` từ máy chưa cài CA là do cert server chắc chắn sai. Kiểm tra:
- Subject Alternative Names (SAN) có hostname truy cập.
- Certificate validity period.
- Chain tới CA đã trusted.
- TLS version được thương lượng và policy.
- Có yêu cầu client cert hay không.

Không in private key; chỉ kiểm tra public certificate hoặc handshake metadata.

### 17.5. Bước 4 — Kiểm tra anonymous UI/API bị chặn

```bash
curl -sS -o /dev/null -w '%{http_code}\n' \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  'https://metrics.example.internal:9090/'

curl -sS -o /dev/null -w '%{http_code}\n' \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  'https://metrics.example.internal:9090/api/v1/query?query=up'

curl -sS -o /dev/null -w '%{http_code}\n' \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  'https://metrics.example.internal:9090/metrics'
```

Kỳ vọng tùy mode:
- Direct Basic Auth: anonymous thường `401`.
- SSO browser route: có thể `302` sang đăng nhập.
- API route: thường `401`/`403`, **không trả JSON query thành công cho anonymous**.
- Nếu `/metrics` được cho phép một cách có chủ đích chỉ trong private network, phải giải thích trust boundary, không coi endpoint public là “bình thường”.

Nếu URL thực có path prefix, thay đường dẫn tương ứng. Nếu SSL cert chưa trusted, công cụ fail TLS **trước khi có HTTP status**; không giả định mọi failure là 401.

### 17.6. Bước 5 — Kiểm tra client được cấp quyền

```bash
curl --cacert /etc/monitoring/trust/prometheus-ca.crt \
  --user observer \
  --get 'https://metrics.example.internal:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

`curl --user observer` yêu cầu nhập password tương tác; không đưa password vào shell history. Với SSO API/OAuth2 Proxy, phải dùng machine token hoặc client cert do đội identity cấp và policy cho phép; mẫu Basic Auth này không áp thẳng cho mọi OIDC proxy.

Đọc JSON để xác nhận:
- `status: success` theo Prometheus query API khi hợp lệ.
- Kết quả metrics không vượt phạm vi dữ liệu client được phép xem.
- Không có redirect vòng lặp/HTML login trong response API.
- Latency đủ yêu cầu dashboard/SLO.

### 17.7. Bước 6 — Kiểm tra client thiếu quyền trả 403

Với một identity đã được xác thực nhưng **không được phép** gọi đường quản trị hoặc dữ liệu ngoài scope:
- Gọi **một endpoint test read-only** mà policy quy định không có quyền (ví dụ `/api/v1/status/config` nếu policy chặn).
- Kỳ vọng `403` hoặc mã từ chối theo gateway contract.
- **Không gọi** mutating admin APIs, `/-/quit` hay `/-/reload` chỉ để “thử role”.

Nếu gateway hiện chỉ có authentication mà **chưa có authorization policy**, nó có thể vẫn trả 200 cho user hợp lệ; điều đó phải được ghi là **NEEDS_FIX** khi yêu cầu phân quyền tách nhóm.

### 17.8. Bước 7 — Kiểm tra UI và API đi qua cùng protected boundary

Dùng hai đường riêng nếu có:
- Browser `https://metrics-ui.example.internal`, login OIDC với user được phép.
- Automation `https://metrics-api.example.internal/api/v1/query` với machine identity được cấp.

Xác minh:
- Cookie `Secure/HttpOnly/SameSite` theo chính sách.
- API không redirect HTML login khi authentication fail.
- Không có alternate host/path hoặc URL prefix cho API bypass.
- `X-Forwarded-*`/identity headers được overwrite tại trusted proxy.
- Group-based policy được enforce đúng, không chỉ OIDC login.

### 17.9. Bước 8 — Kiểm tra Kubernetes resources nếu triển khai qua Operator

```bash
kubectl -n monitoring get ingress
kubectl -n monitoring get services -o wide
kubectl -n monitoring get networkpolicy
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get prometheus
kubectl -n monitoring get secrets
```

Đây là các lệnh `get`, **không tự đọc nội dung secrets**. Không dùng `kubectl get secrets -o yaml` để lấy credentials vào log/lab report. Xem:
- Ingress có TLS và đúng auth middleware/controller?
- Có Service `NodePort`/`LoadBalancer` public nào trỏ Prometheus?
- NetworkPolicy podSelector/source selectors khớp labels thật?
- Prometheus Pod đang có web config mount và flags đúng?
- Một Service nội bộ có bypass SSO route không?
- Có quyền `pods/portforward` quá rộng không?

Nếu không dùng Operator, `kubectl get prometheus` có thể không tồn tại; không coi đó là lỗi security khi triển khai kiểu StatefulSet tự quản lý.

### 17.10. Bước 9 — Kiểm tra RBAC port-forward trong phạm vi được phép

```bash
kubectl auth can-i create pods/portforward \
  -n monitoring
```

Đây là cách kiểm tra **quyền của identity hiện tại**, không thực hiện port-forward. Với kiểm toán RBAC users/groups khác, chỉ dùng `--as`/`--as-group` nếu đã được cấp quyền impersonation và phù hợp policy.

**Quan trọng:** Một người có quyền port-forward tới Prometheus có thể tạo đường tới Pod qua Kubernetes API mà không đi qua Ingress SSO. Xem đây là privileged operational permission và giám sát/audit riêng.

### 17.11. Bước 10 — Kiểm tra self-scrape, Grafana và readiness

Sau bật TLS/auth:
- `up{job="prometheus-self"}` phải còn thành công tại query engine hoặc monitoring độc lập.
- Grafana datasource `Save & test` và một query đơn giản chạy được.
- `/-/ready`/`/-/healthy` vẫn phục vụ probe qua transport/auth đã thiết kế.
- Alertmanager/notification path không bị ảnh hưởng do credential thiếu.
- Prometheus config reload flow của Operator vẫn hoạt động dù public lifecycle endpoint bị deny.
- Không có 401/403 tăng đột ngột từ các machine clients hợp lệ.

Mục tiêu là tránh bảo vệ API bằng cách làm hỏng chính hệ thống observability.

### 17.12. Bước 11 — Đối chứng certificate rotation trên staging

Nếu có môi trường thay cert test được cấp phép:
1. Kiểm tra current certificate fingerprint/expiry **công khai**.
2. Thay test Secret qua pipeline được duyệt (không phải lệnh thủ công trong bài).
3. Xem Prometheus/proxy nhận certificate mới.
4. Kiểm tra CA trust, SAN, Grafana và self-scrape.
5. Chặn chứng chỉ cũ theo revoke policy.
6. Ghi rollback đã thử.

Nếu không có môi trường, ghi `NOT_RUN`, không mô phỏng thành PASS.

### 17.13. Bước 12 — Ma trận kết quả

| Kiểm tra | Kỳ vọng | Kết quả cần ghi |
| --- | --- | --- |
| Anonymous browser UI | 401 hoặc 302 đăng nhập, theo policy | Mã HTTP, URL |
| Anonymous query API | 401/403, không trả data | Mã HTTP |
| Valid viewer query | 200 + JSON success | Query result không nhạy cảm |
| Viewer bị cấm route khác | 403 theo gateway policy | Identity/route |
| Admin/lifecycle API | Disabled ở Prometheus + deny ở proxy | Cờ cấu hình, policy |
| Direct backend ngoài trust boundary | Không kết nối/không authorized | Network test trong phạm vi |
| Grafana datasource | Có access với service identity riêng | Test query |
| Prometheus self-scrape | `up=1` khi target có data | Target health |
| TLS wrong CA/hostname | Handshake fail | Error code, không bỏ verify |
| mTLS thiếu client certificate | Handshake/auth fail | Chỉ khi mTLS được bật |
| Cert rotation | Không mất API availability lâu | Timestamps, rollback |
| Kubelet probes | Pod không bị 401/restart loop do migration | Pod events |
| SSO IdP down | Fail closed như policy | NOT_RUN nếu không có staging |
| Query/rate abuse | Giới hạn có SLO phù hợp | Test policy, không flood production |

### 17.14. Mẫu phiếu lab

```text
TEST_DATE_UTC:
PROMETHEUS_VERSION:
AUTH_MODEL: DIRECT_TLS_BASIC | DIRECT_MTLS | PROXY_SSO | INTERNAL_ONLY
PROMETHEUS_WEB_FLAGS:
PUBLIC_URL_AND_PATH_PREFIX:
REVERSE_PROXY_VERSION/INGRESS_CLASS:
OIDC_PROXY/IDP (names only, no credentials):
TRUST_BOUNDARIES:
SERVER_CERT_ISSUER/SAN/EXPIRY (public metadata):
VALID_USER_BROWSER_RESULT:
VALID_MACHINE_CLIENT_RESULT:
ANONYMOUS_UI_RESULT:
ANONYMOUS_API_RESULT:
FORBIDDEN_API_RESULT:
DIRECT_BACKEND_ACCESS_RESULT:
GRAFANA_DATASOURCE_RESULT:
PROMETHEUS_SELF_SCRAPE_RESULT:
K8S_PROBE_RESULT:
ADMIN/LIFECYCLE_FLAGS:
MISSING_OR_UNRUN_TESTS:
SECURITY_ISSUES:
MITIGATION/ROLLBACK_OWNER:
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

**PASS phải dựa trên kết quả quan sát**, không phải chỉ đọc thấy `https` trong URL hoặc một Ingress annotation. Không dùng credentials thật, user names hoặc dữ liệu metrics nhạy cảm trong báo cáo công khai.

## 18. Runbook xử lý lỗi TLS/auth/proxy mà không mở lộ API

### 18.1. Khung 12 bước

1. **Khoanh vùng:** Lỗi chỉ browser hay cả API/Grafana? Chỉ một user/team hay mọi clients?
2. **Ghi status:** TLS handshake error, 401, 403, 302 loop, 404, 429, 502/503/504?
3. **Xác định tầng lỗi:** Client → ingress/LB → auth proxy/IdP → Prometheus listener → query engine.
4. **Kiểm tra cert:** SAN/CA/expiry/client cert, clock skew, secret mount.
5. **Kiểm tra identity:** User/group claims, session cookie, service account/machine token.
6. **Kiểm tra authz:** Proxy policy allowlist, group mapping, route/method restrictions.
7. **Kiểm tra URL:** `external-url`, `route-prefix`, ingress rewrite và browser redirects.
8. **Kiểm tra network:** Direct Service/NodePort/LB paths, NetworkPolicy, proxy→backend connectivity.
9. **Kiểm tra web config:** `--web.config.file`, file-readable, `promtool check web-config`, startup logs.
10. **Kiểm tra consumers:** Grafana, Prometheus self-scrape, Kubelet probes, automation, reload mechanisms.
11. **Khôi phục nhỏ nhất:** Rotate credential/cert, sửa policy hoặc upstream route có canary/rollback.
12. **Xác minh:** Anonymous vẫn denied; client đúng vẫn access; admin/lifecycle disabled; dashboards/alerts hoạt động.

### 18.2. HTTP 401 Unauthorized

**Triệu chứng:** Grafana hoặc `curl` nhận 401; browser quay lại màn hình login.

**Chẩn đoán:** Thiếu/sai Basic credential, expired OIDC session/token, proxy auth_request trả reject, client gửi token không đúng issuer/audience, hoặc web.yml đã rotate user mà client chưa cập nhật.

**Xử lý:** Xác định caller identity, kiểm tra secret **tham chiếu** (không in nội dung), auth proxy logs đã redact, clock và token expiry. Test với một service credential test hợp lệ. Không tắt Basic Auth trên production để khôi phục Grafana.

### 18.3. HTTP 403 Forbidden

**Triệu chứng:** Người dùng login SSO thành công nhưng query/route bị từ chối.

**Chẩn đoán:** Group/role không đủ, gateway policy deny route, namespace/tenant scope sai, method policy không cho phép.

**Xử lý:** Đối chiếu IdP group claim, gateway matched rule, service account/client identity, yêu cầu truy cập được cấp quyền. Nếu chính sách đúng, 403 là **expected**, không phải sự cố Prometheus.

### 18.4. HTTP 302 login loop/CSRF cookie issue

**Triệu chứng:** Browser đăng nhập xong quay lại login; Grafana API client nhận HTML/302.

**Chẩn đoán:** Sai redirect URI/Host/`X-Forwarded-Proto`, cookie domain/path/SameSite/Secure, clock skew, OAuth2 Proxy session secret rotation, `external-url` hoặc route prefix.

**Xử lý:** Kiểm tra browser redirect chain/headers đã redact và IdP callback allowlist; API route phải trả 401/403 không redirect browser. Không tắt cookie security flags để “cho login được” khi chưa rõ nguyên nhân.

### 18.5. TLS verify/hostname mismatch

**Triệu chứng:** `x509: certificate signed by unknown authority`, hostname SAN mismatch hoặc cert expired.

**Chẩn đoán:** CA trust bundle thiếu, server gửi chain sai, client gọi host/IP không nằm trong SAN, cert-manager rotation lệch, `server_name` sai.

**Xử lý:** Kiểm tra public cert/CA/SAN, DNS và mount Secret; sửa trust/certificate, không bật `insecure_skip_verify` hoặc `curl -k` làm workaround cố định.

### 18.6. mTLS client certificate rejected

**Triệu chứng:** TLS handshake alert `bad certificate`/`certificate required` hoặc connection reset khi client không có cert.

**Chẩn đoán:** `client_auth_type=RequireAndVerifyClientCert`, CA client sai, client cert hết hạn, SAN/client identity policy không khớp.

**Xử lý:** Rotate/cấp đúng client cert, kiểm tra client CA/permissions/PKI policy. Không tạm bỏ `RequireAndVerifyClientCert` khỏi server production chỉ để một client bất hợp lệ truy cập.

### 18.7. HTTP 404 hoặc static asset lỗi sau reverse proxy

**Triệu chứng:** UI base page hiển thị nhưng JS/CSS/`/api/v1/query` 404.

**Chẩn đoán:** `--web.external-url`, `--web.route-prefix` và proxy strip/keep prefix khác nhau; Ingress rewrite rule không đúng.

**Xử lý:** Trace request path và upstream URI qua staging; đồng bộ base URL và route-prefix; kiểm tra auth policy vẫn bao phủ tất cả variants/prefixes. Tránh tạo unprotected alternate location để xử lý 404.

### 18.8. HTTP 502/503/504

**Triệu chứng:** Proxy báo 502/504, OAuth2 Proxy 503, Prometheus API timeout.

**Chẩn đoán:** IdP/auth service down, proxy-to-backend network unreachable, Prometheus NotReady/WAL replay, upstream TLS lỗi, query quá chậm.

**Xử lý:** Phân loại error logs của proxy/auth/backend, kiểm tra readiness/CPU/TSDB/WAL, query timeout và network. Không bật **fail-open authentication** khi IdP down chỉ để giảm 503; nếu có break-glass phải có access gateway/quy trình phê duyệt.

### 18.9. Pod CrashLoop sau bật Basic Auth/TLS

**Triệu chứng:** Prometheus process không startup, Kubelet liveness/reload thất bại.

**Chẩn đoán:** `web.yml` syntax/paths sai, certificate/key mismatch, không có quyền đọc Secret, probe HTTP vào HTTPS hoặc 401 do thiếu client credential.

**Xử lý:** `promtool check web-config`, Pod/Operator logs, kiểm tra Secret projection/permissions, rendered Pod probes; sửa transport/auth hoặc roll back web config có bảo mật, không xóa WAL hay TSDB.

### 18.10. Prometheus self-scrape `up=0` sau HTTPS

**Triệu chứng:** Mọi targets khác khỏe, `job="prometheus-self"` down, logs `401`/`x509`.

**Chẩn đoán:** `scrape_configs` chưa đổi `scheme: https`, thiếu `basic_auth` client password_file/CA, SAN khác hostname.

**Xử lý:** Sửa client scrape config và secrets, giữ web server bảo vệ; không mở `/metrics` public như giải pháp dễ dàng.

### 18.11. SSO bảo vệ UI nhưng API vẫn public

**Triệu chứng:** Anonymous UI redirect login, nhưng một URL Pod/NodePort/LoadBalancer trực tiếp trả JSON query.

**Chẩn đoán:** **Bypass quan trọng**, proxy không phải đường duy nhất.

**Xử lý:** Ưu tiên cô lập network/Service/Ingress/NodePort, kiểm tra Kubernetes RBAC port-forward và routes; audit truy cập, xoay credential nếu có nguy cơ lộ. Không chờ tới khi có sự cố dữ liệu mới xử lý.

### 18.12. Query hợp lệ gây quá tải

**Triệu chứng:** Valid authenticated user query_range lớn, HTTP 504, CPU cao, rule evaluation missed.

**Chẩn đoán:** Auth đã hoạt động nhưng thiếu quota/timeout/query limits hoặc recording rules tối ưu.

**Xử lý:** Áp per-client rate limit và Prometheus query/max-samples/concurrency, review dashboard selectors, tăng capacity theo benchmark. Không chặn toàn bộ API vì một biểu thức tốn tài nguyên.

### 18.13. Mẫu ticket sự cố

```text
INCIDENT_UTC:
ENVIRONMENT:
PROMETHEUS_VERSION:
PUBLIC_URL / REQUEST_PATH (redacted):
CLIENT_TYPE: browser | Grafana | automation | probe
TLS_HANDSHAKE_RESULT / SERVER_SAN / CA:
HTTP_STATUS_AND_REDIRECT_CHAIN:
AUTH_MODEL / IDP / GATEWAY_VERSION:
IDENTITY_TYPE (no token):
MATCHED_AUTHZ_POLICY:
DIRECT_BACKEND_BYPASS_CHECK:
PROMETHEUS_WEB_FLAGS:
PROMETHEUS_SELF_SCRAPE / HEALTH:
GRAFANA_QUERY_RESULT:
K8S_INGRESS / SERVICE / NETWORKPOLICY:
CLIENT_OR_PROXY_LOG_EXCERPT (redacted):
SUSPECTED_ROOT_CAUSE:
RISK_LEVEL:
AUTHORIZED_FIX_AND_ROLLBACK:
POST_FIX_ANONYMOUS_DENY:
POST_FIX_VALID_CLIENT_ACCESS:
OWNER_AND_FOLLOW_UP:
```

## 19. Bài tập tình huống có đáp án

Các tình huống dưới đây đều là **giả định** để học lựa chọn kiến trúc, không phải dữ liệu production hoặc kết quả kiểm thử đã chạy.

### Bài 1 — HTTPS không có login

Prometheus mở `https://metrics.example.internal` với chứng chỉ hợp lệ. Bất kỳ nhân viên nào kết nối VPN cũng gọi được `/api/v1/query`. TLS đã đáp ứng authentication chưa?

**Đáp án:** Chưa. TLS server authentication và encryption không chứng minh client được phép truy cập. Cần Basic Auth, mTLS hoặc SSO/gateway, cộng network isolation và authz theo chính sách.

### Bài 2 — Basic Auth nhưng HTTP plaintext

Một hệ chỉ bật `basic_auth_users` ở `http://prometheus:9090` qua mạng shared.

**Đáp án:** Không đạt. Basic credentials được truyền theo Base64 và có thể bị đọc trên kênh plaintext. Bật TLS/mTLS hoặc private encrypted tunnel đáng tin, không chỉ tăng mật khẩu.

### Bài 3 — Mật khẩu ghi trực tiếp trong `web.yml`

`basic_auth_users: {operator: "SuperSecret123"}`. Có đúng không?

**Đáp án:** Không. Prometheus web config yêu cầu bcrypt hash, không phải plaintext. Tạo hash tương thích qua `htpasswd` và quản lý web.yml trong Secret với quyền tối thiểu; không commit plaintext.

### Bài 4 — Hash bcrypt có phải là RBAC?

Có hai tài khoản `viewer` và `operator` trong `basic_auth_users`. Viewer có tự chỉ đọc được API không?

**Đáp án:** Không. Xác thực Basic tích hợp cấp quyền truy cập web/API như nhau cho người dùng hợp lệ. RBAC phải enforce ở proxy/gateway hoặc data isolation architecture, không dựa vào tên username.

### Bài 5 — Chỉ khóa `/graph`

Nginx yêu cầu SSO cho `/graph` nhưng `/api/v1/labels` và `/api/v1/query` được forward ẩn danh.

**Đáp án:** Lỗ hổng. API đọc có thể lộ metadata/samples dù UI đã khóa. Áp auth/authorization cho mọi đường phù hợp, ưu tiên allowlist và thử direct bypass.

### Bài 6 — Grafana login được nhưng Prometheus API public

Người dùng truy cập Grafana qua SSO nhưng endpoint `http://prometheus-public:9090/api/v1/query` không yêu cầu auth.

**Đáp án:** Grafana SSO không bảo vệ Prometheus trực tiếp. Giới hạn network/Service/NodePort và bảo vệ listener qua TLS/auth hoặc proxy private; test không còn đường bypass.

### Bài 7 — TLS ở Ingress

Ingress có `tls.secretName`, client→Ingress HTTPS. Pod backend vẫn HTTP. Có được nói “end-to-end mTLS” không?

**Đáp án:** Không. Đây thường là TLS termination ở Ingress. Muốn mã hóa/xác thực đoạn Ingress→Pod cần backend TLS/mTLS hoặc service mesh policy phù hợp.

### Bài 8 — Cert DNS SAN khác IP

Client gọi `https://10.1.2.3:9090`, certificate chỉ có SAN `metrics.example.internal` nên TLS fail. Nên dùng `insecure_skip_verify:true`?

**Đáp án:** Không. Dùng đúng hostname trong cert hoặc cấp cert với SAN phù hợp, cấu hình CA/`server_name` an toàn. Không bỏ xác minh để chữa DNS/cert mismatch.

### Bài 9 — mTLS thiếu client cert

Server đặt `client_auth_type: RequireAndVerifyClientCert` nhưng Grafana không có `cert_file/key_file`. Connection fail ngay TLS handshake.

**Đáp án:** Dự kiến theo policy mTLS. Cấp machine certificate cho Grafana hoặc qua gateway đã xác thực, không tắt client cert verification trên production.

### Bài 10 — `web.yml` không phải `prometheus.yml`

Đội đặt `tls_server_config` trong `prometheus.yml` rồi thắc mắc Web UI vẫn HTTP.

**Đáp án:** Sai file. HTTPS web listener dùng `--web.config.file` trỏ `web.yml`. `prometheus.yml` dùng cho scrape/rules/remote_write. Validate `promtool check web-config`.

### Bài 11 — Self-scrape hỏng sau bật TLS

Trước đây `scrape_configs` gọi `http://localhost:9090/metrics`; sau khi bật TLS/Basic Auth, `up{job="prometheus-self"}=0`.

**Đáp án:** Cập nhật client job với `scheme:https`, CA/SAN, `basic_auth.username` và `password_file` hoặc mTLS tương ứng. Không public `/metrics` để chữa self-scrape.

### Bài 12 — Liveness 401

Prometheus Pod bị CrashLoop vì kubelet HTTP probe `/-/ready` trả 401 sau khi bật web Basic Auth.

**Đáp án:** Probe transport/auth không khớp thiết kế. Xem probes do Operator/Pod render, định nghĩa kênh probe tin cậy hoặc credentials phù hợp; không vô hiệu toàn bộ auth hay xóa TSDB/WAL.

### Bài 13 — OIDC login nhưng không phân nhóm

OAuth2 Proxy cho mọi user trong IdP vào `/api/v1/status/config`. Có phải đã áp RBAC doanh nghiệp không?

**Đáp án:** Chưa. Authentication chỉ kiểm tra user hợp lệ; authorization phải kiểm tra group/scope và route permissions ở gateway. Cần policy read-only/machine/admin rõ ràng.

### Bài 14 — API trả HTML login

`promtool` gọi `/api/v1/query` và nhận 302 đến trang OIDC. Vì sao không phù hợp?

**Đáp án:** Machine clients mong 401/403 hoặc JSON API response, không phải HTML login redirect. Tách API routes và browser routes, xác thực automation bằng machine credential.

### Bài 15 — User giả mạo identity header

Client gửi `X-Forwarded-User: admin` qua proxy, proxy forward nguyên header và backend tin nó.

**Đáp án:** Nguy cơ spoofing. Gateway phải strip/overwrite identity headers, chỉ chấp nhận từ trusted proxies và enforce authz phía policy engine, không dựa vào header tự khai từ client.

### Bài 16 — Auth ở Ingress, Service còn public

Một `LoadBalancer` cũ trỏ thẳng Prometheus Pod `9090`, bypass Ingress SSO.

**Đáp án:** Phải loại hoặc giới hạn đường trực tiếp qua cloud firewall/Service/NetworkPolicy và bảo vệ listener. Có SSO ở một path chưa đủ; kiểm kê toàn bộ exposures.

### Bài 17 — Người dùng có `pods/portforward`

Có quyền Kubernetes `create pods/portforward`, người dùng kết nối đến Prometheus dù chưa login SSO.

**Đáp án:** Port-forward là privileged access qua Kubernetes API, không đi qua Ingress SSO. Rà soát RBAC/quyền impersonation/audit; không giả định NetworkPolicy/Ingress bảo vệ toàn bộ đường này.

### Bài 18 — Proxy đọc được nhưng HTTP admin API bật

`--web.enable-admin-api` và `--web.enable-lifecycle` được bật vì tiện debug; viewer authenticated có thể tiếp cận một số mutating routes.

**Đáp án:** Mặc định nên giữ các cờ này disabled nếu không thực sự cần. Nếu cần, cách ly quyền admin, deny routes public tại gateway và test method-specific controls, không chỉ ẩn UI buttons.

### Bài 19 — Reverse proxy có SSO và `rate_limit` nhưng query vẫn quá tải

Một người được cấp quyền chạy query_range rất rộng, làm Prometheus chậm.

**Đáp án:** Auth không thay resource governance. Cần query timeout/max-samples/max-concurrency, rate quotas, tối ưu PromQL/recording rules và monitoring. Không tăng mọi timeouts vô hạn.

### Bài 20 — 404 dưới `/prometheus/`

Trang `/prometheus/` mở được nhưng `/prometheus/api/v1/query` báo 404.

**Đáp án:** Kiểm tra `--web.external-url`/`--web.route-prefix` và proxy strip/keep path, cùng Nginx location auth. Không mở unprotected `/api/` thay thế như workaround.

### Bài 21 — Certificate rotation

Sau cert-manager rotate, Prometheus trả TLS handshake error; file `tls.crt` mới nhưng `tls.key` cũ.

**Đáp án:** Cặp cert/key không khớp hoặc Secret projection chưa cập nhật atomic. Kiểm tra cert/key metadata, projected mount/permissions và rollout theo version; không disable TLS để chữa.

### Bài 22 — Secret dạng Base64 có đủ bảo mật không?

Một team commit Kubernetes Secret YAML chứa password base64 vào public Git vì nghĩ nó đã được mã hóa.

**Đáp án:** Không. Base64 có thể decode dễ dàng; cần secret manager/encryption at rest/RBAC, tránh commit plaintext hoặc encoded secrets, rotate khi lộ.

### Bài 23 — Quản trị qua đường chỉ có SSO

Một user SSO viewer hợp lệ cố gọi API xóa series khi server đã bật admin API. Có nên trông chờ Prometheus kiểm tra role viewer?

**Đáp án:** Không. Basic/OIDC proxy nhận dạng không tự chuyển thành native RBAC của Prometheus. Tắt admin API nếu không cần, enforce authorization ở gateway và bảo vệ các đường bypass.

### Bài 24 — Một nguồn metrics biến mất sau bảo mật

`/metrics` yêu cầu Basic Auth, exporter/Prometheus federation client vẫn dùng HTTP ẩn danh nên data bị gián đoạn.

**Đáp án:** Inventory clients trước cutover. Cập nhật đúng TLS trust, Basic Auth/mTLS machine credentials trên client; giữ upstream access hạn chế và test alerting/scrape health trong canary.

### Bài 25 — Lỗi 401 hay 403?

Người dùng chưa gửi credential và người dùng đã authenticated nhưng bị cấm xem route. Kỳ vọng?

**Đáp án:** Thường 401 cho unauthenticated, 403 cho authenticated nhưng unauthorized. Proxy SSO browser có thể trả 302 login; xác minh contract từng route/IdP, không ép mọi loại client vào một response.

### Bài 26 — “PASS” khi chưa kiểm tra bypass

Staging xác nhận anonymous UI 302 login, viewer query 200, nhưng chưa thử NodePort/LB/Pod direct access và chưa biết `--web.enable-admin-api`.

**Đáp án:** Chưa PASS. Ghi `INSUFFICIENT_DATA`, kiểm kê exposures và flags, thực hiện negative tests được cấp quyền. Bảo vệ một URL không chứng minh toàn bộ API an toàn.

## 20. Checklist nghiệm thu TLS, authentication và reverse proxy

### 20.1. Authentication và identity

- [ ] Đã xác định UI, API, federation, metrics, lifecycle và admin endpoints trong phạm vi bảo vệ.
- [ ] Anonymous không đọc được dữ liệu PromQL/metadata ngoài policy đã duyệt.
- [ ] TLS certificate SAN/CA/expiry hợp lệ, client không cần `insecure_skip_verify`.
- [ ] `--web.config.file` trỏ đúng file server TLS/Basic Auth; `promtool check web-config` đạt.
- [ ] `basic_auth_users` lưu **bcrypt hashes**, không có plaintext passwords.
- [ ] Basic Auth **không được xem là RBAC**; mọi user đã xác thực có thể cùng quyền web/API.
- [ ] Nếu dùng mTLS, `RequireAndVerifyClientCert` và client CA/identity policy thực sự hoạt động.
- [ ] Với SSO, xác thực OIDC kèm **group/scope authorization** ở gateway, không chỉ login thành công.
- [ ] Browser login redirect đúng, machine API nhận mã 401/403 thay vì HTML login.
- [ ] `X-Forwarded-*`/identity headers được overwrite/validate tại trusted proxy.
- [ ] Cookies/redirect/CSRF/MFA/session secrets tuân thủ chính sách bảo mật.

### 20.2. Network, API và consumer paths

- [ ] HTTPS termination được kiểm chứng cả client→proxy và proxy→backend theo chính sách.
- [ ] Không có Service/NodePort/LoadBalancer/PodIP alternate path bypass SSO.
- [ ] Kubernetes NetworkPolicy selectors/CNI enforcement được thử bằng allow/deny tests.
- [ ] Quyền `pods/portforward` được audit; Kubernetes RBAC không bị nhầm với Ingress auth.
- [ ] `--web.external-url` và `--web.route-prefix` khớp reverse proxy rewrite, không có unprotected subpath.
- [ ] `--web.enable-admin-api`, `--web.enable-lifecycle` **disabled** nếu không cần.
- [ ] Remote write/OTLP receivers không được bật hoặc public vô cớ.
- [ ] Grafana datasource, self-scrape, federation, promtool, automation có machine credentials riêng.
- [ ] Readiness/liveness/startup probes không bị lỗi do HTTP↔HTTPS/401 sau migration.
- [ ] TLS/SSO không làm suy giảm rule evaluation, scrape health hay Alertmanager delivery.
- [ ] Query limits/rate limits/timeout được benchmark để tránh authenticated DoS.

### 20.3. Vận hành an toàn

- [ ] Private keys, bcrypt hashes, client plaintext passwords và OIDC secrets có owner/rotation policy.
- [ ] Kubernetes Secret không bị hiểu là encryption chỉ vì chứa Base64.
- [ ] Có alert về certificate expiry, 401/403/5xx spike, Grafana errors và proxy/IdP health.
- [ ] Audit logs redact Authorization, Cookie, token, raw sensitive query strings và PII.
- [ ] Có staging canary, negative tests, network-bypass tests, rollback và owner.
- [ ] Không mở public API để chữa 401 hoặc tắt TLS verification để chữa SAN mismatch.
- [ ] Không công bố secrets/keys hoặc kết quả API nhạy cảm trong ticket/lab report.
- [ ] Test chưa có quyền hoặc chưa chạy được ghi **NOT_RUN / INSUFFICIENT_DATA**, không tự công bố PASS.
- [ ] Kết luận cuối **PASS / NEEDS_FIX / INSUFFICIENT_DATA** có version, route matrix, identity và bằng chứng phù hợp.

## 21. Tài liệu tham khảo chính thức

Các nguồn sau mô tả schema, flags và ranh giới bảo mật theo **phiên bản đang triển khai**. Tài liệu Prometheus/exporter-toolkit vẫn cảnh báo web TLS/Basic Auth có thể thay đổi giữa các releases; kiểm tra `prometheus --version` và tài liệu tương ứng.

- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): `--web.config.file`, `tls_server_config`, `basic_auth_users`, mTLS và web headers.
- [Prometheus — Securing API and UI using Basic Auth](https://prometheus.io/docs/guides/basic-auth/): tạo bcrypt hash bằng htpasswd, yêu cầu HTTP 401 khi chưa xác thực.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): các trust boundaries, TLS, Basic Auth, admin/lifecycle APIs và rủi ro read access.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--web.listen-address`, `external-url`, `route-prefix`, admin/lifecycle, query và web limits.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `/-/reload` và `/-/quit`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range query, targets, labels, series và status endpoints.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check web-config`, `check healthy` và `check ready`.
- [Prometheus — promtool HTTP client configuration](https://prometheus.io/docs/prometheus/latest/configuration/promtool/): `--http.config.file`, Basic Auth, OAuth2 và TLS client settings.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs` outbound Basic Auth/TLS, `remote_write` và outbound HTTP client semantics.
- [Exporter Toolkit — Web configuration](https://github.com/prometheus/exporter-toolkit/blob/master/docs/web-configuration.md): web YAML schema, bcrypt, certificate reload behavior và Basic Auth cost caveats.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): TLS termination, Secret và backend routing.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI enforcement, selectors, ingress/egress allowlists.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): base64 encoding, RBAC và bảo vệ secrets.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): transport, readiness/liveness/startup implications.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusWebSpec`, TLS web configuration và CRD capabilities theo version.
- [OAuth2 Proxy — Nginx integration](https://oauth2-proxy.github.io/oauth2-proxy/configuration/integrations/nginx/): `auth_request`, login redirects, API 401/403 patterns và cookies; đối chiếu version docs.
- [OAuth2 Proxy — Configuration](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/): `--reverse-proxy`, `--trusted-proxy-ip`, session cookies, OIDC settings và auth headers.
