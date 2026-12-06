# Tách giá trị môi trường và thông tin bí mật khỏi nội dung dùng chung

## Mục tiêu và phạm vi bài học

Khi sử dụng **cùng một bộ cấu hình Prometheus** cho development, staging và production, logic thu thập metrics, recording/alerting rules, relabeling và naming contract nên được tái sử dụng. Nhưng mỗi môi trường có giá trị khác nhau: targets, cluster/region, Alertmanager/remote-write endpoints, resource limits, credentials và chứng thư TLS. Sao chép nguyên `prometheus.yml` rồi sửa thủ công gây **configuration drift**; commit token/password vào Git chung làm rộng nguy cơ lộ quyền production.

Bài thuộc chương **Quản lý thay đổi** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ time-series, scrape, discovery/relabeling và PromQL tới recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Chủ đề tập trung **tách giá trị môi trường và thông tin bí mật khỏi nội dung dùng chung**, với các ví dụ thực dụng và kiểm chứng runtime.

Sau khi học, bạn có thể:

1. Phân loại **shared configuration**, **environment-specific values**, **secret values** và thông tin metadata nhạy cảm.
2. Thiết kế luồng `source template → environment overlay → secret references → rendered config → runtime`, biết ai sở hữu từng giá trị.
3. Giải thích vì sao **Prometheus không tự động thay mọi `${ENV_VAR}` trong YAML**; cần render bằng Helm/Kustomize/config management trước khi Prometheus nạp.
4. Dùng `authorization.credentials_file`, `basic_auth.password_file`, `oauth2.client_secret_file`, `tls_config.key_file` thay vì hardcode credentials.
5. Phân biệt `ConfigMap`/`Secret`/external secret store và biết base64 **không phải encryption**.
6. Sắp xếp target discovery, `external_labels`, remote write và rules theo môi trường nhưng vẫn giữ metric contracts thống nhất.
7. Cấu hình Prometheus Operator `ServiceMonitor`/`PodMonitor` bằng Secret references, không cho Monitor tùy ý đọc file bí mật.
8. Hiểu cập nhật ConfigMap/Secret qua mounted volume, env vars, `subPath` và cơ chế reload/restart.
9. Giữ bí mật khỏi rendered manifest, CI logs/artifacts, Helm values/history, Git history và dashboards.
10. Tổ chức CI validation, canary, secret rotation, audit và rollback giữa nhiều cluster/HA replicas.
11. Chẩn đoán scrape 401/403, TLS errors, remote write wrong tenant, missing targets, label drift sau deployment.
12. Thực hành lab và áp dụng checklist production.

**Nguyên tắc:** Bí mật không rời vùng tin cậy chỉ vì không xuất hiện trong file source. Kiểm chứng cả **Git → rendered artifact → runtime file/Secret → HTTP request/remote storage**.

## 1. Ba lớp dữ liệu: shared, môi trường, bí mật

### 1.1. Shared — logic dùng chung

- Định nghĩa scrape jobs và mục đích đo.
- PromQL, recording/alerting rules, rule unit tests.
- Metric names, types, labels và unit contracts.
- Relabeling giữ series/target identity; conventions và policy cardinality.
- Cấu trúc config, các **tham chiếu** secret file ổn định.
- Quy trình validate/deploy, alert ownership và runbooks.

Một biểu thức `sum by(service)(rate(http_requests_total[5m]))` có thể dùng chung nếu mọi môi trường xuất cùng metric contract. Nó không nên chứa hostname prod hoặc bearer token.

### 1.2. Environment — giá trị khác theo môi trường

- `environment`, `cluster`, `region`, `replica`, `external_labels`.
- Exporter Service DNS, ports, namespace selectors, scrape intervals.
- `remote_write.url`, tenant ID/header routing theo backend.
- Alertmanager addresses, routing labels, `external_url`.
- Retention/resource requests/PVC class/replicas.
- Feature flags, trusted CA path, endpoint location.

**Không phải password** không đồng nghĩa công khai được: network topology, cluster identifier, tenant ID hoặc backend URL có thể nhạy cảm về vận hành.

### 1.3. Secret — dữ liệu phải có access control riêng

- Bearer tokens, API keys, HTTP Basic Auth passwords.
- OAuth client secrets, cloud discovery credentials, kubeconfig/ServiceAccount tokens.
- TLS private keys, webhook signing secrets, remote write credentials.
- URL có embedded credentials, mọi authentication header chứa secret.
- Secret được mã hóa (ciphertext vẫn cần quản lý người giải mã và metadata).

Không đưa secret values vào `prometheus.yml` dùng chung, Helm `values.yaml` public, ConfigMap, metric labels, Grafana dashboard, alert annotations hoặc GitOps logs.

### 1.4. Ma trận phân loại và rủi ro

| Trường | Lớp nên ở | Nếu đặt sai |
|---|---|---|
| Rule HTTP error ratio | Shared | Các môi trường drift và alert khác nghĩa |
| `external_labels.cluster` | Environment | Trộn time series giữa clusters |
| `remote_write.url` | Environment (giới hạn quyền đọc khi cần) | Gửi dữ liệu tới sai tenant/region |
| `authorization.credentials_file` | Shared reference / runtime path | Nếu thay bằng token inline sẽ lộ secret |
| Token file content | Secret manager/mount | Rò rỉ qua Git/rendered manifest |
| `retention.time`/PVC size | Environment capacity policy | Prod mất dữ liệu hoặc dev đầy disk |
| `job`/metric names | Shared contract | Dashboard/rules không thống nhất |
| Public CA cert | Trust material, do policy quản lý | Sai trust chain gây lỗi TLS |
| Client TLS private key | Secret | Có thể giả mạo workload |
| `replica` label | Per-replica environment identity | HA dedup nhầm series |
| `sample_limit` | Shared policy + environment capacity | OOM hoặc target `up=0` |

### 1.5. Kiến trúc đề xuất

~~~mermaid
flowchart LR
  G["Git: config/rules dùng chung"] --> R["Render + validate"]
  E["Environment values<br/>không chứa secret"] --> R
  R --> A["Rendered config<br/>chỉ chứa references"]
  A --> D["CD/GitOps approval"]
  S["Secret manager + RBAC"] --> M["Runtime secret projection"]
  D --> P["Prometheus loaded config"]
  M --> P
  P --> Q["Scrape/TSDB/remote write"]
  Q --> V["Canary + runtime audit"]
~~~

Nếu generated artifact **chứa plaintext secret**, CI cache, container image, Helm release history, backup và logs đều phải được xem là nơi giữ bí mật. Thiết kế tốt render **references**, chỉ đưa actual secret value vào runtime cần thiết.

### 1.6. Shared không có nghĩa mọi môi trường giống hệt

Staging có thể ít replicas, sample limits thấp và không gửi pager prod; production có nhiều targets, longer retention và phân vùng credentials riêng. Điều cần giống nhau là schema/contract và quy trình kiểm soát thay đổi. Override là bình thường nếu có owner, approval, test và provenance.

## 2. Prometheus đọc YAML tĩnh, không phải template engine

### 2.1. Không có tổng quát interpolation `${ENV_VAR}`

Prometheus đọc YAML qua startup flag:

~~~bash
prometheus --config.file=/etc/prometheus/prometheus.yml
~~~

Ví dụ:

~~~yaml
global:
  external_labels:
    environment: "${DEPLOY_ENV}"
~~~

không tự biến thành `production` chỉ vì process có biến môi trường `DEPLOY_ENV=production`. Prometheus **không cung cấp template interpolation tổng quát** cho mọi trường config. Một số field, như `proxy_from_environment` của HTTP client, có semantics dùng environment variables riêng, không phải ngoại lệ cho phép mọi chuỗi trong YAML tự expand.

### 2.2. Render trước khi load

Các lựa chọn:

- Helm templates dùng `.Values` và values files theo environment.
- Kustomize base/overlays và generators.
- GitOps controller/CD render + deploy từ protected repository.
- Configuration management cho VM/host (Ansible, template generation).
- Custom renderer như `envsubst` với whitelist, required-field validation và tests.

Cẩn thận với `envsubst` trên file chứa `$` dùng cho Prometheus relabel replacement hoặc query strings. Nếu một biến thiếu và bị render thành chuỗi rỗng, YAML có thể **hợp cú pháp nhưng sai target hoặc môi trường**. Nên fail closed khi required values chưa được cấp.

### 2.3. Ba phiên bản của một cấu hình

~~~text
Git source template
  + environment overlay
  → rendered YAML/CRD
  → synced/mounted file
  → Prometheus loaded configuration
  → observed targets/rules/remote traffic
~~~

PR đã merge không chứng minh Pod có config mới; ConfigMap đã thay không chứng minh process reload. Cần đối chiếu artifact revision, runtime loaded config, flags và kết quả scrape.

### 2.4. Reload không tự xảy ra trong mọi deployment

Prometheus hỗ trợ reload cấu hình/rule files bằng **SIGHUP**, hoặc private `POST/PUT /-/reload` khi bật `--web.enable-lifecycle`; một số versions hỗ trợ `--config.auto-reload`. Flag startup thay đổi thường cần process restart.

`--web.config.file` phục vụ TLS/Basic Auth của **Prometheus web UI/API** có đường update khác: docs mô tả web configuration được đọc mỗi HTTP request. Không coi tất cả secret rotations giống nhau hoặc chỉ cần reload một lần là chắc chắn có hiệu lực.

### 2.5. File paths là contract runtime

~~~yaml
authorization:
  credentials_file: /etc/prometheus/secrets/exporter-token
~~~

Path có thể dùng chung ở cả dev/staging/prod, nhưng **file content khác** được mount từ Secret có quyền hẹp tại runtime. Nếu mount path khác nhau, chỉ render **path** từ environment values, không đưa token vào YAML.

### 2.6. Loaded config API có thể nhạy cảm

`/api/v1/status/config` trả loaded YAML giúp xác minh thay đổi; `/api/v1/status/flags` giúp xem flags. Một số secret fields có thể redact nhưng URLs/paths/target topology vẫn nhạy cảm. Bảo vệ quyền truy cập, không paste toàn bộ output vào public tickets hay assume redaction hoàn hảo.

## 3. Mẫu thiết kế dùng chung và overlay theo môi trường

### 3.1. Bố cục repository tham khảo

~~~text
monitoring/
  base/
    prometheus.yaml.template
    rules/
      recording.yml
      alerts.yml
  environments/
    dev.values.yaml
    staging.values.yaml
    prod.values.yaml
  policy/
    render-contract.json
    endpoint-allowlist.yml
  tests/
    rule-tests.yml
~~~

Đây là **mẫu thiết kế**, không yêu cầu tạo các file này. Secrets thật không nằm trong repo; nếu cần encrypted GitOps manifests phải có encryption key policy và kiểm tra không commit plaintext/history.

### 3.2. Một bộ environment values không chứa token

~~~yaml
environment: staging
cluster: obs-stg-01
region: ap-southeast-1
scrape_interval: 30s
scrape_timeout: 10s
checkout_exporter: checkout-exporter.staging.svc:9102
remote_write_url: https://metrics-staging.example.invalid/api/v1/write
tenant_id: staging-observability
~~~

`example.invalid` và DNS/service names là ví dụ. `tenant_id` có thể là metadata nhạy cảm; chỉ cấu hình HTTP header tenant-specific nếu backend thật có tài liệu.

### 3.3. Artifact sau render phải có values thật nhưng không có secret

~~~yaml
global:
  scrape_interval: 30s
  external_labels:
    environment: staging
    cluster: obs-stg-01
    region: ap-southeast-1

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout-api
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-exporter.staging.svc:9102
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/checkout-token

remote_write:
  - url: https://metrics-staging.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

Cấu hình này chỉ hoạt động khi file secrets và target thực có mặt. Tham chiếu file **không phải cơ chế mã hóa**: protection nằm ở Secret provider, volume permissions và scope của token.

### 3.4. `external_labels` là identity quan trọng

Một Prometheus staging dùng nhầm `environment: production` có thể:

- Gửi metrics vào remote storage với labels nhầm prod.
- Làm ảnh hưởng Alertmanager routing/dedup.
- Khiến Grafana global selectors gộp hoặc bỏ dữ liệu.
- Gây sai remote write retention/tenant policies.

Nếu có HA replicas, `replica` phải phân biệt từng collector theo backend dedup contract; `cluster` phải giống cho một HA group, khác giữa các clusters. Test label identity trước rollout.

**Không giả định external labels xuất hiện trên mọi local PromQL series.** Chúng được gắn vào đường external communication như remote write/alerts khi phù hợp, không tự động luôn là labels của local TSDB.

### 3.5. Recording/alerting rules nên giữ shared contract

Ví dụ:

~~~yaml
groups:
  - name: checkout-throughput
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
~~~

Có thể tái dùng nếu tên metric/labels thống nhất. Nhưng một query ở backend multi-cluster có thể cần `sum by (job,cluster,environment)` thay vì `sum by(job)`. Cần test tại đúng data source; tránh nhúng `cluster="prod"` vào rule pack dùng cho cả staging.

### 3.6. Không copy nguyên production sang staging

Một copy có thể mang theo remote URL prod, external labels prod, credentials prod, alert pager prod, namespace selectors rộng và sample/retention limits khác capacity. Hậu quả: lộ token, nhiễu SLO, alert giả, chi phí/dữ liệu sai tenant. Tạo artifact staging từ base + staging overrides, có tests assert không cross-write/cross-alert.


## 4. Dùng file references thay vì bí mật inline trong Prometheus

### 4.1. Những trường hỗ trợ secret files

Theo Prometheus configuration reference, HTTP clients có các lựa chọn sau:

| Chức năng | Inline field nên tránh trong shared source | File reference nên dùng |
|---|---|---|
| Bearer/Authorization | `authorization.credentials` | `authorization.credentials_file` |
| Basic Auth password | `basic_auth.password` | `basic_auth.password_file` |
| Basic Auth username (nếu nhạy cảm) | `basic_auth.username` | `basic_auth.username_file` |
| OAuth2 client secret | `oauth2.client_secret` | `oauth2.client_secret_file` |
| TLS client private key | `tls_config.key` | `tls_config.key_file` |
| TLS client certificate | `tls_config.cert` | `tls_config.cert_file` |
| Trusted CA file | `tls_config.ca` | `tls_config.ca_file` |
| Custom HTTP header values (nếu hỗ trợ) | `http_headers.*.secrets` | `http_headers.*.files` |

Các cặp inline/file tương ứng thường **mutually exclusive** theo schema. Không đặt cả `credentials` và `credentials_file` rồi cho rằng file có độ ưu tiên cao hơn; có thể khiến validation fail. Xác minh phiên bản Prometheus cụ thể khi dùng một field mới.

### 4.2. Bearer token để scrape exporter

~~~yaml
scrape_configs:
  - job_name: secure-exporter
    scheme: https
    static_configs:
      - targets: ["secure-exporter.internal:9443"]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/exporter-token
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.crt
~~~

Đường dẫn file phải đúng bên trong filesystem của **process Prometheus**, không phải trong máy tính chạy Helm. Token file chứa credential theo format mà `authorization` yêu cầu; Prometheus tự xử lý header `Authorization: Bearer ...`. Không để URL target do tenant chưa tin cậy tùy ý sửa khi Prometheus mang credential này.

### 4.3. HTTP Basic Auth password file

~~~yaml
scrape_configs:
  - job_name: legacy-internal
    static_configs:
      - targets: ["legacy-exporter.internal:9102"]
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/secrets/legacy-password
~~~

Basic Auth qua HTTP plaintext có thể làm lộ credentials trên đường truyền; phải dùng TLS/identity/network policy phù hợp. Nếu username cũng được coi là sensitive, có thể dùng `username_file` theo khả năng phiên bản. Không đưa password vào Helm `--set`, Pod args hoặc debug logs.

### 4.4. OAuth2 client secret file

~~~yaml
scrape_configs:
  - job_name: oauth2-exporter
    scheme: https
    static_configs:
      - targets: ["oauth2-exporter.internal:9443"]
    oauth2:
      client_id: prometheus-staging-reader
      client_secret_file: /etc/prometheus/secrets/oauth2-client-secret
      token_url: https://identity.example.invalid/oauth2/token
      scopes: ["metrics.read"]
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.crt
~~~

`token_url` là endpoint IdP được kiểm soát; bảo đảm staging dùng identity staging, production dùng identity production. Không vì bí mật đã tách vào file mà quên kiểm token audience/scopes và TLS hostname/certificate.

### 4.5. TLS private keys phải độc lập với CA

~~~yaml
tls_config:
  ca_file: /etc/prometheus/tls/ca.crt
  cert_file: /etc/prometheus/tls/client.crt
  key_file: /etc/prometheus/secrets/client.key
  server_name: metrics.internal.example
~~~

`ca.crt` là trust material; `client.crt` thường không cần bảo mật tuyệt đối như `client.key` nhưng vẫn cần integrity/expiry checks. Private key là **secret nghiêm ngặt**. Không đặt `insecure_skip_verify: true` trong production để né lỗi CA rotation; sửa CA chain/SAN/cert và route đúng.

### 4.6. Remote write là đường rò dữ liệu tiềm ẩn

~~~yaml
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

Giữ **scrape read credential** khác **remote-write credential**. `remote_write.url` phải được validate theo allowlist, đúng tenant/region, không có embedded userinfo hoặc token query parameter.

Một config PR có thể thay URL nhưng không thay token: điều đó vẫn có thể **gửi token và metrics sang một destination không được phép**. Vì vậy URL, proxy settings, credentials file scope và egress policy phải được review cùng nhau.

### 4.7. Alertmanager cũng cần phân vùng môi trường

Ví dụ cấu hình Prometheus chọn Alertmanager:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager.monitoring.svc:9093
~~~

Tên target là environment-specific, nhưng rules/labels có thể là shared. Nếu Prometheus chạy staging mà gửi alerts tới production Alertmanager, sự cố paging có thể xảy ra ngay khi token hoàn toàn an toàn.

Alertmanager **có cấu hình riêng** cho receivers/notification endpoints, thường chứa webhook tokens, SMTP passwords hoặc chat provider credentials. Không coi việc tách secrets của `prometheus.yml` là đã bảo vệ tất cả secrets của alerting pipeline. Review cả Alertmanager configuration, secret references và notification destination.

### 4.8. `--web.config.file` là một cấu hình độc lập

Prometheus web UI/API có thể sử dụng:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml
~~~

Một `web.yml` có TLS và bcrypt password hash:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/secrets/server.key

basic_auth_users:
  ops: "<bcrypt-hash-from-approved-secret-source>"
~~~

Chuỗi trong góc nhọn là **placeholder không phải bcrypt hash hợp lệ**, không copy chạy production. Hash bcrypt là verifier cần bảo vệ integrity và quyền đọc; không coi nó thay thế role-based authorization. Native Basic Auth cho web server **không tự phân quyền query-only vs lifecycle/admin per path**. Nếu cần vai trò khác nhau, dùng proxy/AuthZ per-route và chặn direct backend access.

### 4.9. Cấu hình đúng path chưa chắc đọc được secret

Các lỗi thường gặp:

- File chưa mount vào Pod/VM, path sai.
- Process chạy UID/GID khác owner file, permissions quá chặt/sai group.
- Symlink bị thay nhưng ứng dụng chỉ đọc content lúc startup hoặc cache client.
- Secret chứa newline/format không mong đợi.
- Secret trống hoặc key name khác, Kubernetes projection thiếu file.
- Certificate không khớp private key, CA rotation chưa đồng bộ.
- Token audience/scope sai, response 401/403.
- Remote backend tenant mapping không khớp URL/credential.

**Không chữa bằng cách chmod 777**. Thiết kế file ownership, read-only mounts và identity đúng rồi test với quyền tương đương process.

## 5. Helm, Kustomize và GitOps: tách cấu hình không biến CI thành kho secrets

### 5.1. Helm values là dữ liệu đầu vào, không phải mật mã

Ví dụ `values.yaml` dùng chung:

~~~yaml
prometheus:
  scrapeInterval: 30s
  externalLabels:
    environment: dev
  remoteWrite:
    credentialsFile: /etc/prometheus/secrets/remote-write-token
~~~

File `values-prod.yaml` có thể override environment/remote URL/retention nhưng **không chứa actual token**. Template:

~~~yaml
global:
  scrape_interval: {{ .Values.prometheus.scrapeInterval | quote }}
  external_labels:
    environment: {{ .Values.prometheus.externalLabels.environment | quote }}
~~~

Đoạn này là **template Helm**, không phải YAML Prometheus có thể nạp trực tiếp. Render bằng Helm ở CI/deploy trước khi chạy Prometheus.

### 5.2. Kiểm thực artifact sau render

Một quy trình kiểm thử khái niệm:

~~~bash
helm template obs ./chart -f values-staging.yaml \
  > rendered-staging.yaml
~~~

Sau đó test manifest schema/Secret references/allowlist và extracted Prometheus config. Không đưa `helm template --debug` output chứa bí mật vào logs. Đối với Secret generated trong Helm, **release state/history** có thể giữ data dù chart source không còn password; vì vậy tốt hơn là render **Secret name references** và để controller riêng tạo Secret.

Lệnh ở đây chỉ là ví dụ lab/CI, không được thực thi trong nhiệm vụ soạn bài này.

### 5.3. `--set password=...` là anti-pattern

Một chuỗi như:

~~~bash
# VÍ DỤ SAI - KHÔNG CHẠY
helm upgrade obs ./chart --set remoteWrite.password=ACTUAL_SECRET
~~~

có thể lộ vào terminal history, process arguments, CI logs và Helm release state. Dùng secret manager/CSI/External Secrets hoặc một cơ chế được thiết kế để không ghi plaintext vào rendered manifests và history.

Ngay cả nếu runner mask secrets trong logs, không nên coi masking là đủ: một giá trị có thể bị encode, split hoặc in trong YAML/debug output không được redact.

### 5.4. Kustomize base và overlays

Mẫu thiết kế:

~~~text
base:
  Prometheus / ServiceMonitor / PrometheusRule common structure
overlays/dev:
  namespace, replica limits, dev exporters/remote endpoints
overlays/staging:
  staging target selectors, tenant, Alertmanager
overlays/prod:
  prod target selectors, HA, retention, remote write
secret provider:
  per-environment Secret resources, không chứa plaintext Git
~~~

Kustomize generator/patches giúp gom source logic; nhưng **không tự giải quyết secret management**. Nếu `secretGenerator` nhận file plaintext dưới source tree và commit file đó, việc generate Kubernetes Secret vẫn làm lộ credential. Dùng pipeline có protected inputs hoặc encrypted secret workflow với key management.

### 5.5. External Secrets/CSI chỉ là một phần trust model

Ví dụ kiến trúc:

~~~mermaid
flowchart TD
  Git["Git: Secret name/key reference"] --> CD["GitOps controller"]
  SM["External secret manager"] --> ESC["External Secrets/CSI provider"]
  CD --> K["Kubernetes manifests"]
  ESC --> S["Kubernetes Secret hoặc CSI volume"]
  K --> P["Prometheus Pod"]
  S --> P
  P --> R["HTTPS scrape/remote write"]
~~~

Các công cụ như External Secrets Operator/Secrets Store CSI Driver là **controller riêng**, không phải khả năng native của `prometheus.yml`. Cần quản lý quyền đọc external store, identity liên kết, Secret update semantics và log/audit của từng controller.

### 5.6. Render matrix và deny rules trong CI

Một CI có thể render ít nhất dev/staging/prod và kiểm:

- `external_labels.environment` khớp môi trường.
- Remote write URLs thuộc allowlist của environment.
- Job targets không chứa production DNS trong staging.
- Không có inline `credentials`/`password`/`client_secret` khi policy yêu cầu file refs.
- Không có Ingress/Service exposing Prometheus admin/lifecycle endpoints rộng.
- Rules/PromQL expression vẫn parse và naming contract đúng.
- Secret references tồn tại theo schema nhưng **CI không cần secret values thật** để render.
- Hash/tag artifact và ghi version vào deployment metadata.
- Generated YAML **không** chứa biểu thức `${VAR}` chưa được render hoặc chuỗi rỗng ở required fields.

### 5.7. Helm/Template không đồng nghĩa mọi field được template an toàn

Một template bừa bãi có thể thay:

~~~yaml
relabel_configs:
  - target_label: cluster
    replacement: "${CLUSTER_NAME}"
~~~

bằng giá trị cluster lấy từ untrusted source, dẫn tới series identity thay đổi. Với Helm `{{ }}`, escaping/quoting phải chính xác; giá trị chứa special YAML characters cần được quote.

Không dùng `envsubst` không giới hạn trên toàn config vì `replacement: $1` trong relabel rules và các chuỗi có `$` có thể bị sửa ngoài ý định. Tạo allowlist biến, validate expected output và diff rendered artifacts.

### 5.8. Dùng chung rules không có nghĩa chung alert destination

Một staging alert có thể fire với label `severity=page` nhưng phải route đến **staging notification channel**, không phải production pager. Các labels `environment`, `team`, tenant và receiver config cần có mapping; một change giá trị môi trường là **change behavior** cần review.

### 5.9. Không commit encrypted secret rồi bỏ qua quyền giải mã

SOPS/Sealed Secrets/encrypted GitOps manifests có thể có ích, nhưng:

- Người giữ decryption key/cluster controller có quyền rất cao.
- Metadata, paths/URLs và Secret names vẫn có thể lộ.
- Key rotation/revocation cần runbook.
- Git history chứa ciphertext; khi khóa bị lộ, bản cũ vẫn là rủi ro.
- Decrypted secrets không được xuất vào logs/artifacts.
- Rollback phải xét secret version và credential expiry.

Đây là cách **quản lý encryption và distribution**, không phải lý do bỏ qua RBAC và audit.

## 6. Kubernetes ConfigMap và Secret: phạm vi quyền và vòng đời

### 6.1. ConfigMap cho cấu hình thường, Secret cho dữ liệu nhạy cảm

| Kubernetes object | Nên chứa | Không nên chứa |
|---|---|---|
| `ConfigMap` | Config/rules nonsecret, endpoints, label mappings | Plaintext token/private key/password |
| `Secret` | Credentials, TLS key, tokens (với RBAC/encryption) | Config chung không cần giấu |
| Pod `env` | Nonsecret values, hoặc SecretKeyRef khi bất khả kháng | Token plaintext hardcoded trong Pod spec |
| Projected volume | Config/Secret files đọc bởi đúng process | Toàn bộ secrets của namespace cho mọi sidecars |
| External secret store | Source secret values + version/audit | Không thay policy access/tenant scope |

Kubernetes Secret `data` được encode base64 trong YAML; **base64 không mã hóa**. Theo docs Kubernetes, Secrets có thể được lưu trong etcd **không mã hóa at rest nếu chưa bật encryption**, và quyền tạo Pod/đọc Secrets quá rộng có thể dẫn tới lộ dữ liệu. Cần encryption at rest, RBAC, audit và secrets manager/CSI khi phù hợp.

### 6.2. Không commit raw Secret manifest chỉ vì dùng `data` base64

~~~yaml
# VÍ DỤ KHÔNG ĐƯỢC COMMIT VỚI DATA THẬT
apiVersion: v1
kind: Secret
metadata:
  name: remote-write-auth
type: Opaque
data:
  token: <base64-encoded-real-token>
~~~

Đây là ví dụ cảnh báo, **không phải manifest chạy được**. Dùng `stringData` cũng không an toàn trong Git: nó là plaintext trước khi Kubernetes lưu. Giữ secret values trong hệ thống được ủy quyền và references trong shared manifests.

### 6.3. Secret mount vào Prometheus Pod

Đoạn Pod spec **minh họa** (chỉ field liên quan):

~~~yaml
spec:
  containers:
    - name: prometheus
      image: prom/prometheus:v3.0.0
      volumeMounts:
        - name: remote-write-secret
          mountPath: /etc/prometheus/secrets/remote-write
          readOnly: true
  volumes:
    - name: remote-write-secret
      secret:
        secretName: remote-write-auth
        items:
          - key: token
            path: token
~~~

Lúc này file tồn tại tại `/etc/prometheus/secrets/remote-write/token`, nên cấu hình cần trỏ **đúng path**, không phải path trong ví dụ `remote-write-token` khác. Hình minh họa không phải full Pod/StatefulSet manifest và `v3.0.0` là sample version để đọc hiểu; production nên pin image digest/version đã phê duyệt.

### 6.4. Secret volume update không đồng nghĩa process dùng value mới

Kubernetes cập nhật Secret-mounted volume theo **eventually-consistent propagation**. Độ trễ phụ thuộc kubelet sync/cache. Nhưng Prometheus HTTP client có thể cache/reopen credential files theo implementation: kiểm actual Prometheus version/config reload behavior, không tuyên bố thay file lúc nào cũng làm token được đọc lại ngay.

Dù file đã có giá trị mới, target/remote backend vẫn có thể trả 401 nếu credential bị revoke quá sớm. Dùng rotation window/canary/observability.

### 6.5. `subPath` không nhận update tự động

Một volume mount:

~~~yaml
volumeMounts:
  - name: remote-write-secret
    mountPath: /etc/prometheus/secrets/token
    subPath: token
    readOnly: true
~~~

không nhận Secret update thông qua cơ chế projection tự động như một directory mount thông thường. Có thể cần rollout/restart Pod để thấy value mới. Điều tương tự áp dụng với ConfigMap `subPath`. Hãy tránh subPath khi cần hot rotation nếu architecture cho phép.

### 6.6. Env vars cũng không cập nhật giữa vòng đời process

~~~yaml
env:
  - name: REMOTE_WRITE_TOKEN
    valueFrom:
      secretKeyRef:
        name: remote-write-auth
        key: token
~~~

Kubernetes truyền giá trị env tại lúc tạo container. Secret đổi không làm env của process đang chạy đổi; thường phải rollout restart để nhận value mới. Hơn nữa, Prometheus **không tự dùng `REMOTE_WRITE_TOKEN` cho `authorization.credentials`** nếu bạn không có mechanism render/wrapper cụ thể.

Env vars đôi khi lộ qua process introspection/debugging; file mounts có ACL là lựa chọn phù hợp hơn cho Prometheus credentials khi field hỗ trợ `*_file`.

### 6.7. Pod/ServiceAccount ownership và scopes

Một nhóm có quyền `get secrets` trên namespace có thể đọc nhiều credentials. Một người được quyền tạo/patch Pod có thể mount Secrets vào container khác nếu policy chưa chặn. Vì vậy:

- Prometheus ServiceAccount chỉ cần quyền SD/Secret phù hợp, không `cluster-admin`.
- Operator/controller có quyền đọc Secret references khi cần reconcile; không mở toàn bộ cluster.
- Giới hạn `pods/exec`/`pods/portforward`/ephemeral containers.
- Không mount cùng secret vào sidecar untrusted.
- PodSecurity/admission/network policy ngăn escalation.
- Secret managers ghi audit principals và rotations.

### 6.8. ConfigMap update và reloader

ConfigMap directory mounts cũng cập nhật theo cơ chế eventual consistency. Tuy nhiên `prometheus.yml` không được load lại chỉ vì volume đổi, trừ khi có `SIGHUP`, lifecycle reloader hoặc auto-reload đã bật/cấu hình đúng.

Với Prometheus Operator, config-reloader sidecar/controller thường đảm nhiệm cập nhật generated config. Kiểm actual Pod args/reloader logs/loaded config, không tự suy từ CR đã sync rằng reload thành công.

### 6.9. Secret bị thiếu key: lỗi rất khác token sai

| Tình trạng | Dấu hiệu có thể thấy |
|---|---|
| Kubernetes Secret không tồn tại | Pod pending / CreateContainerConfigError / MountVolume error |
| Secret có nhưng thiếu `token` key | Projected file không tạo/Pod không khởi động tùy optional settings |
| File tồn tại nhưng permissions sai | Prometheus báo lỗi đọc file/reload |
| File đọc được nhưng token sai | Scrape/remote write HTTP 401/403 |
| Token đúng nhưng server CA sai | TLS certificate/hostname validation |
| URL/tenant bị thay ngoài ý định | Wrong remote destination / authorization mismatch |
| Token rotated trên `subPath` | Runtime vẫn dùng value cũ |
| ConfigMap đã đổi nhưng chưa reload | Loaded config vẫn là version cũ |

Không debug tất cả các lỗi này bằng cách đổi exporter metrics format. Xác định đúng tầng K8s projection → file → process → HTTP backend.

## 7. Prometheus Operator: dùng Secret selector thay arbitrary file path

### 7.1. Monitor là một nguồn quyền điều khiển scrape

Một `ServiceMonitor`/`PodMonitor` có thể đặt URL path, port, relabeling, HTTP auth và TLS. Người được sửa Monitor **không nhất thiết** có quyền sửa `prometheus.yml`, nhưng vẫn có thể thay target/credential references trong generated config.

Prometheus Operator API cung cấp những kiểu Secret references như `authorization.credentials`, `basicAuth` và `tlsConfig.keySecret` theo CRD/version. Ưu tiên chúng thay vì `bearerTokenFile` trỏ arbitrary file có thể chứa Secret của Prometheus.

### 7.2. ServiceMonitor với Secret-backed Authorization

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: secure-exporter
  namespace: monitoring
spec:
  selector:
    matchLabels:
      app: secure-exporter
  endpoints:
    - port: metrics
      path: /metrics
      scheme: https
      authorization:
        type: Bearer
        credentials:
          name: secure-exporter-token
          key: token
~~~

Đoạn manifest minh họa; Service phải có label/port đúng, namespace selector đúng, Prometheus CR phải chọn Monitor, và Secret phải tồn tại **trong namespace được CRD yêu cầu**. Xác minh CRD version thực trước khi áp. Không dùng placeholder Secret có token thật trong Git.

### 7.3. File credential paths từ tenant chưa tin cậy là một nguy cơ

Nếu tenant tạo Monitor có:

~~~yaml
bearerTokenFile: /var/run/secrets/kubernetes.io/serviceaccount/token
~~~

Prometheus có thể đọc chính token của service account và gửi tới target do tenant điều khiển. Operator API giải thích nguy cơ này và cung cấp guard:

~~~yaml
spec:
  arbitraryFSAccessThroughSMs:
    deny: true
~~~

Field nằm trong Prometheus CR theo schema/version phù hợp. Cần **test tác động**, vì guard có thể chặn những Monitor cũ đang dựa vào arbitrary file references. Chuyển chúng sang Secret references theo policy, không tắt guard chỉ để “cho target UP”.

### 7.4. Namespace scoping của Secrets

Theo Operator API, một số `SecretKeySelector` yêu cầu Secret trong **cùng namespace với custom resource**. Không tự suy rằng Monitor ở `team-a` có quyền tham chiếu một Secret trong `monitoring` bằng name/key thông thường. Cách xử lý an toàn là thiết kế namespace ownership/reconciliation rõ ràng, không copy nguyên prod token sang mọi namespace.

### 7.5. Prometheus CR và rendered config là ba mức khác nhau

~~~text
Git Helm values / ServiceMonitor YAML
   → Operator-selected CRDs
   → Operator generated scrape configuration + Secret projection
   → Prometheus runtime loaded config
   → HTTP scrape with credentials
~~~

Nếu Monitor sửa rồi nhưng targets không đổi, xem selectors, Operator status, generated config và reload. Nếu targets UP nhưng HTTP 401, xem Secret projection/credential scope. Chỉ khi có evidence về loaded config và response mới kết luận nguyên nhân.

### 7.6. Bảo vệ người được sửa Prometheus/Monitor CR

Cần RBAC/admission policy:

- Ai có thể tạo/sửa `ServiceMonitor`/`PodMonitor`?
- Ai có thể patch Prometheus CR selectors và `additionalScrapeConfigs` Secret?
- Ai có thể đọc/ghi các Secret chứa credentials?
- Ai có thể thay `external_labels`/`remote_write` destinations?
- Ai có thể sửa Operator helm chart/reloader flags?
- Có cho một tenant chọn exporter target tùy ý trên network nội bộ không?
- Có enforce allowed namespaces/ports và file references không?

Chỉ dùng SecretKeySelector không tự bảo đảm quyền tối thiểu nếu người sửa Monitor có thể chọn **mọi Secret được Operator đọc**. Bảo vệ cả selector, namespace, controller permissions và network egress.


## 8. Triển khai trên VM/systemd: không có Kubernetes Secret vẫn phải tách bí mật

### 8.1. Nguyên tắc tương tự, cơ chế phân phối khác

Một Prometheus chạy trên VM thường nhận config từ Ansible, Puppet, cloud-init hoặc artifact deployer. Dù không có ConfigMap/Secret, vẫn cần:

~~~text
/etc/prometheus/prometheus.yml        shared template đã render, không chứa token
/etc/prometheus/rules/*.yml           shared rules đã kiểm chứng
/etc/prometheus/secrets/*             secret manager/controller cung cấp
/etc/prometheus/tls/*                 CA/cert/key với ownership phù hợp
/var/lib/prometheus                   TSDB writable, tách config/secret volumes
~~~

Đây là layout minh họa; directory permissions/UID được quyết định bởi OS package và security policy. Không cho web frontend hoặc một developer user bất kỳ quyền ghi file Prometheus.

### 8.2. Quyền file cần kiểm theo process user

Ví dụ kế hoạch permissions:

| Loại file | Prometheus process | Config deployer | Người xem dashboard |
|---|---|---|---|
| `prometheus.yml` | Read | Controlled write | Không có OS write |
| Rules | Read | Controlled write | Không có OS write |
| Token/password file | Read đúng file cần thiết | Secret controller | Không có read |
| TLS private key | Read đúng file | Secret controller | Không có read |
| TSDB data directory | Read/write | Backup/DB admin theo policy | Không có filesystem access |
| Audit/change records | Không cần ghi/xóa | Restricted append | Read nếu được cấp |

Chỉ “chmod 600” mà owner là root không đồng nghĩa Prometheus chạy non-root có thể đọc. Kiểm UID/GID, ACL và SELinux/AppArmor nếu có. Đừng khắc phục permission-denied bằng `chmod -R 777 /etc/prometheus`.

### 8.3. systemd EnvironmentFile không phải universal templating

Một unit có thể khai báo:

~~~ini
[Service]
User=prometheus
EnvironmentFile=/etc/prometheus/prometheus.env
ExecStart=/usr/local/bin/prometheus --config.file=/etc/prometheus/prometheus.yml
~~~

EnvironmentFile cấp biến cho **process**, không biến toàn bộ strings `${CLUSTER}` trong `prometheus.yml` thành values. Nếu cần template expansion, deployer phải render file trước startup hoặc dùng wrapper được review.

Không đặt bearer token trong `ExecStart=... --token SECRET` hoặc systemd unit public vì command args/diagnostic output có thể làm lộ.

### 8.4. Cơ chế atomic update

Với host config management:

1. Render config vào tệp staging có quyền hẹp.
2. Chạy validator tương thích với Prometheus target version.
3. Viết đích qua **atomic rename** hoặc release directory/symlink có chủ đích.
4. Reload qua SIGHUP/private controller nếu supported; restart khi flags yêu cầu.
5. Đọc lại loaded config và targets/rules/remote traffic.
6. Lưu last-known-good artifact cho rollback.

Nếu ghi đè `prometheus.yml` từng dòng và reloader đọc giữa chừng, process có thể thấy file malformed. Nếu secret writer rename symlink, cần xác minh actual client có đọc file lại theo semantics yêu cầu.

### 8.5. Đồng bộ cả cấu hình và secrets mà không trộn trách nhiệm

Config deployer có quyền ghi config/rules không đương nhiên được đọc plaintext secrets. Secret controller/manager có thể tạo token file nhưng không nên tự sửa arbitrary scrape targets/remote-write URLs. Separation of duties giới hạn tình huống một người vừa redirect destination vừa lấy credential.

## 9. Secret rotation: đổi token mà không đánh mất metrics

### 9.1. Rotation không đơn thuần là replace một chuỗi

Một token đang được Prometheus dùng cho HTTP scrape/remote write có **hai đầu**:

- **Producer/secret manager/IdP** cấp hoặc quản lý phiên bản credential.
- **Consumer** là process Prometheus đọc secret file và gửi HTTP request tới target/receiver.

Thay source Secret trong Vault/Kubernetes nhưng runtime vẫn dùng token cũ hoặc remote backend chưa cho phép token mới sẽ gây 401/403. Nếu revoke token cũ trước khi credential mới hoạt động, gap scrape/remote write có thể xuất hiện.

### 9.2. Quy trình overlap rotation an toàn

~~~mermaid
flowchart TD
  A["Current credential v1 healthy"] --> B["Issue v2 with minimal scope"]
  B --> C["Backend accepts v1 and v2"]
  C --> D["Project/mount v2 into runtime"]
  D --> E["Reload or rollout as implementation requires"]
  E --> F["Canary scrape/remote write with v2"]
  F --> G{"All consumers healthy?"}
  G -- "No" --> H["Rollback reference/rotation; diagnose"]
  G -- "Yes" --> I["Revoke v1 after overlap"]
  I --> J["Audit and verify no old use"]
~~~

Overlap window cần tuân thủ policy bảo mật; không giữ hai credentials vĩnh viễn. Nếu backend không hỗ trợ hai tokens đồng thời, cần maintenance/HA capacity plan phù hợp và đánh giá nguy cơ telemetry gap.

### 9.3. Các bước thực tế

1. **Inventory consumers:** Bao nhiêu Prometheus replicas, agents, exporters/jobs/remote-write queues đang dùng credential?
2. **Inventory path:** Token được mount directory, `subPath` hay env var? Có sidecar reloader/auto-reload không?
3. **Cấp v2:** Scope/tenant/audience/expiry thích hợp, không dùng production admin token.
4. **Allow overlap:** Backend chấp nhận v1 và v2 khi được phép.
5. **Đổi source Secret:** Qua secret manager/controller, không commit raw value vào Git.
6. **Xác minh runtime file projection:** Process có quyền đọc value mới (không in plaintext).
7. **Kích hoạt reload/restart nếu cần:** Phụ thuộc field/Prometheus version/rotation mechanism.
8. **Canary:** Targets `up`, HTTP 401/403, remote-write queue/failed samples, query freshness.
9. **Mở rộng HA replicas theo thứ tự:** Tránh tất cả consumers mất kết nối đồng thời.
10. **Revoke v1:** Sau khi mọi consumer xác nhận dùng v2.
11. **Audit:** Credential version ID, approvals, UTC timeline, affected jobs và evidence.
12. **Cleanup:** Xóa old secrets/backups theo retention, kiểm Git/CI không có plaintext.

### 9.4. Đừng ghi raw secret vào bằng chứng rotation

Biên bản nên ghi:

~~~text
Secret reference/name: remote-write-auth
Old version ID: v1 (not value)
New version ID: v2 (not value)
Consumers: prometheus-a, prometheus-b
Backend tenant/destination:
Approved change ID:
Projection method: directory volume / subPath / env / external CSI
Reload mechanism:
Health check:
Revoke time (UTC):
Rollback conditions:
~~~

Không ghi HTTP Authorization header, Base64 token, bcrypt input password hoặc private key vào ticket. Token hash/fingerprint dùng cho evidence cũng cần policy vì một số fingerprint của low-entropy secrets có thể bị đoán.

### 9.5. Rotation của TLS certificate/key

TLS client cert/key phải tương thích cùng key pair. Server cert cần đúng hostname/SAN, CA trust chain và thời gian hợp lệ. Trình tự có thể cần:

- Phân phối CA trust bundle mới **trước** khi backend chuyển cert sang CA mới.
- Backend tạm thời tin cả CA cũ/mới nếu policy cho phép.
- Cập nhật cert/key atomically hoặc theo Secret revision.
- Reload/rollout clients để đọc CA/key mới.
- Test full TLS handshake với hostname verification.
- Thu hồi CA/cert cũ khi mọi peer đã chuyển.

Không bật `insecure_skip_verify: true` hoặc tắt mTLS làm workaround mặc định.

### 9.6. Rotation của OAuth2 client secret

IdP có thể chấp nhận client secret mới nhưng process vẫn cache token OAuth hiện còn hạn. Scrape có thể **tiếp tục UP vài phút** rồi fail khi cần refresh token.

Canary phải chạy đủ qua refresh window hoặc có cách test reauthentication được ủy quyền trong staging. Một lần `up=1` ngay sau mount không chứng minh rotation thành công dài hạn.

### 9.7. Remote write queues che lỗi credential trong thời gian ngắn

Khi remote write bị HTTP 401/403, local scrape/TSDB có thể vẫn khỏe; dashboard query local Prometheus không thấy vấn đề. Remote write queue có thể retry và tăng backlog; sau thời gian đủ dài có thể ảnh hưởng WAL retention/remote samples chưa gửi.

Kiểm **remote-write metrics/queue/failed samples, backend arrival/freshness**, không chỉ `up` của exporters. Không tự khẳng định khả năng retry/backfill vô hạn: phụ thuộc WAL và configuration/version.

### 9.8. Rollback phải xét quyền của credential cũ

Nếu token v1 đã revoke, “rollback file v2 → v1” **không có tác dụng** dù về kỹ thuật có thể khôi phục Secret. Một rollback strategy đúng phải xác định:

- v1 vẫn còn hiệu lực trong overlap hay đã bị revoke?
- Có thể cấp v3 nhanh không?
- Có secret manager audit và on-call approver không?
- Môi trường có thể tạm dùng read-only/no-remote-write mà giữ data local không?
- Data gap/RPO ở remote backend là bao nhiêu?

Không hứa rollback sau rotation luôn đồng nghĩa khôi phục ngay dữ liệu.

### 9.9. Các self-metrics kiểm tra reload và scrape

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
up{job="secure-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="secure-exporter"}
~~~

Reload successful chỉ xác nhận **config mới hợp lệ và đã nạp** theo metric, không chứng minh credential scope/TLS/backend tenant đúng. Xác minh tên metric trên Prometheus version thực và đối chiếu UTC deployment window.

## 10. Quyền truy cập: người sửa config khác người được xem secret

### 10.1. Tách ba vai trò vận hành

**Config author** thay jobs/rules/targets/labels; **secret owner** cấp/rotate/revoke credentials; **deployer/controller** đồng bộ manifests và đảm bảo runtime. Trong mô hình production nghiêm túc, những vai trò này không nên cùng sở hữu một quyền admin bao trùm mọi môi trường nếu không có lý do.

Một người sửa `remote_write.url` có thể redirect metrics và credential; nếu người đó cũng đọc được secret file, rủi ro càng lớn. Ngược lại, một secret owner tạo token mới không nên tự mở Ingress/public port cho Prometheus.

### 10.2. Ma trận quyền tối thiểu

| Role | Shared config Git | Env override | Secret plaintext | Deploy | Reload / HTTP admin |
|---|---|---|---|---|---|
| Developer instrumentation | PR/review code, rules theo ownership | Read dev/staging cần thiết | Không đọc prod | Dev/test có policy | Không prod |
| SRE config owner | PR/review, CI | Write qua PR/approval | Reference + metadata, không nhất thiết đọc secret | Qua controller | Reload theo quy trình |
| Secret administrator | Read references theo nhu cầu | Thường không sửa targets | Create/rotate/revoke đúng scope | Secret controller | Không tự mở admin |
| CI validator | Read config/tests | Read nonsecret values | Không cần prod secret | Không production write | Không |
| GitOps deployer | Read approved artifact | Apply allowed resources | Chỉ đủ quyền projection/controller | Write bounded resources | Private reloader nếu cần |
| Grafana/viewer | Không cần | Không cần | Không | Không | Chỉ query gateway |
| Incident break-glass | Elevated time-limited | Có audit | Chỉ khi được duyệt | Controlled | Controlled, expire |

Đây là **thiết kế policy**, không phải native Prometheus RBAC. Kubernetes RBAC, Git permissions, secret manager ACL và gateway AuthZ phải thực thi cụ thể.

### 10.3. Secrets trong metrics/labels cũng là leakage

Không thêm labels:

~~~text
api_requests_total{api_key="...",customer_email="...",session_id="..."} 1
~~~

Credentials/PII trong labels đi vào TSDB, remote write, query API, snapshots và dashboards. Hơn nữa dynamic IDs tăng cardinality. Bảo vệ config files không giải quyết vấn đề nếu instrumentation đưa secret vào metric values/labels. Dùng traces/logs có kiểm soát riêng cho correlation IDs, không đưa raw tokens vào bất kỳ telemetry channel nào.

### 10.4. Remote destination là security boundary

Một config PR đổi `remote_write.url` từ private backend A sang host B có thể đưa **mọi metrics** ra ngoài mà không phải biết secret value. Review remote URL/tenant mapping, proxy settings và HTTPS validation theo allowlist. Network egress filtering giúp giảm khả năng secret/metric exfiltration khi config writer bị lạm dụng.

### 10.5. Monitor/SD writer cũng có thể thay endpoints

Người sửa `file_sd_configs` target file, Kubernetes Service labels hoặc ServiceMonitor có thể thay đích scrape, dù không sửa main `prometheus.yml`. Nếu Prometheus mang Authorization credentials cho scrape target, cần giới hạn ai được thêm target và kiểm target/namespace allowlist.

Secret reference không phải “vô hại” khi target URL do untrusted tenant chọn; credential vẫn có thể được gửi đến đích khác.

### 10.6. Audit secrets không có plaintext

Audit cần log **ai, khi nào, Secret name/version, namespace/tenant, result**, không log raw content. Không cho cùng một identity vừa sửa config/secret vừa xóa Git/Kubernetes/secret manager audit logs nếu không có kiểm soát độc lập.

### 10.7. Tại sao Kubernetes Secret vẫn cần encryption at rest?

Kubernetes docs cảnh báo Secrets trong etcd mặc định không mã hóa nếu chưa cấu hình encryption at rest; người có API/etcd access phù hợp có thể lấy plaintext sau decode. Nên:

- Bật EncryptionConfiguration hoặc managed-cluster equivalent.
- Hạn chế quyền `get/list/watch secrets`.
- Hạn chế tạo Pod và mount secrets qua admission/RBAC.
- Review managed-secret storage, snapshots/backup protections.
- Audit access/rotation/revoke.
- Cân nhắc external secret store/CSI khi đáp ứng trust model tốt hơn.

### 10.8. Shared repo quyền đọc rộng nhưng artifacts vẫn cần bảo vệ

Một repo chứa templates không secret có thể được nhiều nhóm đọc. Nhưng **rendered artifacts** có thể lộ URLs/namespaces/labels nhạy cảm; cấu hình hiệu lực/target inventory có thể cần giới hạn quyền đọc. Dữ liệu metadata được phân loại theo security policy, không tự dán nhãn “public” vì không phải password.

## 11. Quy trình thay đổi GitOps có gates kiểm soát

### 11.1. State machine của một thay đổi

~~~mermaid
flowchart LR
  PR["PR: shared rules + env override"] --> V["Render all envs + lint"]
  V --> S["Secret/reference policy scan"]
  S --> R["SRE/security review"]
  R --> C["Canary staging"]
  C --> A["Approved merge"]
  A --> D["CD/GitOps deploy"]
  D --> L["Reload/rollout per replica"]
  L --> O["Runtime verify, audit"]
~~~

Một PR có thể chỉ đổi `region` nhưng làm một cluster chuyển remote endpoint; vì vậy environment override change phải được review như một **production data-routing change**, không chỉ “sửa YAML”.

### 11.2. CI nên render **mọi môi trường**, không chỉ môi trường bị sửa

Nếu một shared template mới thêm field, có thể phá staging/prod theo cách khác nhau. Render dev/staging/prod trong CI để bắt:

- Missing required variables.
- Invalid YAML sau quoting.
- Unknown values/undefined references.
- Unsupported Prometheus flags/fields theo version target.
- Empty or wildcard target selectors ngoài policy.
- Wrong remote tenant/Alertmanager destination.
- Data contract changes.
- Secret values bị nhúng vào rendered artifact.

Cần dùng template engine đúng, không kỳ vọng `promtool` tự hiểu Helm syntax hoặc `${ENV_VAR}`.

### 11.3. Cổng kiểm tra cú pháp và rules

Sau khi render **Prometheus config thật** ở environment phù hợp:

~~~bash
promtool check config /path/to/rendered/prometheus.yml
promtool check rules /path/to/rendered/rules/recording.yml
promtool test rules /path/to/rendered/tests/rule-tests.yml
~~~

`promtool check config` có thể cần file references hiện hữu (rules, TLS, credentials) và paths hợp lệ. Trong CI nên tạo environment test dùng mock secret files được cấp với quyền phù hợp hoặc kiểm tra config trong container layout tương tự; **không dùng production secrets** để thỏa path check. Không bỏ qua validation toàn bộ chỉ vì CI path chưa setup.

Rule tests kiểm expression, không chứng minh remote write tenant đúng hoặc token có quyền thật.

### 11.4. Tests kiểm environment isolation

Một policy test có thể assert:

~~~text
staging.external_labels.environment == "staging"
staging.remote_write.url in APPROVED_STAGING_ENDPOINTS
production.remote_write.url in APPROVED_PROD_ENDPOINTS
staging.scrape.targets != PRODUCTION_ONLY_TARGETS
staging.alertmanager.targets != PRODUCTION_PAGER_DIRECT
no rendered config contains plaintext Authorization/BasicAuth password
no unresolved template token / empty mandatory host
every secret reference resolves to permitted namespace/name/key
~~~

Đây là **pseudo-assertions do team tự triển khai**, không phải syntax của `promtool`. Việc so domains/tenant labels phải theo dữ liệu đã được duyệt; không hardcode một regex “contains prod” thay cho allowlist chuẩn.

### 11.5. Secret scanning và lịch sử Git

Chặn token patterns/private keys và accidental `stringData` secrets trước merge bằng secret scanner. Nhưng scanner không thay code review: mật khẩu dạng ngẫu nhiên hay token bị split/encode có thể không bị phát hiện.

Nếu secret đã commit vào Git, xóa nó khỏi commit mới **không đủ**: bản cũ nằm trong history/clones/cache. Ưu tiên revoke/rotate token, xác định phạm vi lộ, theo incident process; history rewrite chỉ được dùng khi có plan phù hợp và không thay việc revoke.

### 11.6. CD identity có quyền hẹp

- CI chỉ test/scan; không cần prod token.
- GitOps controller chỉ patch resources cần thiết trong namespaces được giao.
- Secret controller có identity để fetch secret phù hợp, không cluster-admin mặc định.
- Prometheus Server SA chỉ có permissions SD/credentials phù hợp.
- Người sửa Alertmanager routing/remote write nhận approval từ owner đúng.
- Repo branch protection, CODEOWNERS, two-person approval cho thay đổi nhạy cảm.
- Break-glass có TTL, audit và reconcile về source-of-truth.

### 11.7. Không để drift giữa hai HA replicas

Trong HA, mỗi replica có thể nạp config ở thời điểm khác nhau. Nếu replica A đã chuyển remote URL/credential còn B chưa, metrics có thể đi hai destinations; nếu external labels lệch, dedup cũng có thể sai.

Rollout theo thứ tự và verify **per replica**: desired revision, loaded config, secret projection, target health, remote write success, alerts. Duy trì capacity N-1 và tránh cả hai restart đồng thời nếu có thể.

### 11.8. Rollback artifact không có nghĩa rollback secret

Config/rules có thể rollback về commit trước; nhưng secret rotation có vòng đời riêng. Nếu key cũ đã revoke, rollback manifest tham chiếu version cũ sẽ không khôi phục access. Cần cơ chế phối hợp secret version/approval, hoặc cấp credential mới có scope phù hợp.

Không ghi Secret plaintext vào Git để phục vụ rollback. Lưu **reference/version identifiers** và runbook tái cấp credential, không lưu bản sao token cũ trong source repo.

## 12. Kiểm chứng sau deploy: đúng môi trường, đúng bí mật, đúng dữ liệu

### 12.1. Năm trạng thái khác nhau

~~~text
1. PR + CI approved
2. Config/Secret references đã render đúng
3. ConfigMap/Secret/volume đã đến Pod/VM
4. Prometheus đã nạp config, credentials đang có hiệu lực
5. Scrape, rules, remote write, Grafana/alerts hoạt động đúng
~~~

Bước 1 không suy ra bước 3. Bước 3 không suy ra bước 4. Bước 4 không suy ra bước 5. Đọc evidence ở từng tầng, đặc biệt khi Kubernetes Secret mount update có độ trễ hoặc cấu hình dùng `subPath`/env vars.

### 12.2. Kiểm trạng thái config loaded

API read-only (với credential/viewer policy hợp lệ):

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

**Không tự dán full output vào public ticket**. Kiểm values nonsecret: cluster/environment labels, remote URLs, scrape jobs và revision. Với secret field, chỉ xác nhận file reference và trạng thái sử dụng qua health/logs, không dump content.

### 12.3. Kiểm target health và schema

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

~~~promql
up{job="secure-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="secure-exporter"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="secure-exporter"}
~~~

Với `up=0`, xem `lastError` phân biệt TLS/auth/timeout/parse/limits. Với `up=1` nhưng business metric rỗng, xem relabeling, namespace selectors, metric names và query contract. Một credential mới có thể scrape được nhưng không có quyền truy cập metric groups quan trọng nếu server filter theo role.

### 12.4. Kiểm HTTP auth mà không in token

Khi cần debug, lấy HTTP status và metadata từ logs/gateway **có redact**, tránh `curl -v` in Authorization header vào artifact. Đối với Basic Auth với quyền hợp lệ có thể dùng prompt tương tác trên lab:

~~~bash
curl --fail --silent --show-error \
  --user metrics-reader \
  'https://exporter.example.invalid/metrics'
~~~

Không dùng `curl -u user:actual-password` trong shell history. HTTP 401/403 sau rotation không nói token sai hay namespace policy sai nếu chưa đối chiếu audience/scopes/tenant.

### 12.5. Kiểm remote write không thể chỉ nhìn `up`

Local `up=1` và TSDB series mới không bảo đảm remote backend nhận được data. Đọc remote-write metrics theo version, queue backlog/retries/failed samples và **query ở destination backend** xem dữ liệu mới với đúng labels/tenant.

Một remote URL sai có thể vẫn trả HTTP 2xx nếu token hợp lệ tại destination khác; chỉ kiểm 2xx không phát hiện **cross-environment routing**. Phải so allowlisted endpoint/tenant + observed series labels.

### 12.6. Kiểm alerts và routing

Sau đổi environment labels/Alertmanager endpoint, có thể dùng **staging synthetic alert** với quy trình được phê duyệt để kiểm route không tới pager prod. Không cố tình fire production pager hoặc disable alerts để thử.

Kiểm loaded rules, rule evaluation errors, Alertmanager connectivity và active notification receiver theo môi trường. Recording rules local queries có thể không mang `external_labels`; test ở receiver/remote backend khi xét routing.

### 12.7. Kiểm version lệch trong HA

Một truy vấn Grafana thông qua load balancer có thể che instance A/B khác config. Ghi per instance:

~~~text
Instance:
Desired commit/artifact:
Loaded config revision:
Secret version reference:
Config reload timestamp:
Target count / up:
Remote write destination/tenant:
Alertmanager target:
Observation UTC:
~~~

Nếu A dùng env=staging, B dùng env=prod, không coi health xanh của một instance là rollout PASS.

### 12.8. Kết quả chấp nhận của một deployment

Một change được xem đạt khi:

- Required secrets tồn tại đúng nơi, không lộ plaintext.
- Loaded config khớp artifact phiên bản được phê duyệt.
- External/target labels gắn đúng environment/cluster/replica.
- Targets/metrics/rules có data phù hợp.
- Remote write/backend arrival đúng tenant và freshness.
- Alerts route đúng người/nhóm.
- Không có unusual 401/403/TLS errors/queue growth.
- Audit và rollback plan sẵn sàng; không có outstanding UNKNOWN đáng kể.

**YAML hợp cú pháp không đồng nghĩa data-routing bảo mật và quan sát đúng.**


## 13. Chẩn đoán sự cố do giá trị môi trường hoặc secrets bị tách sai

### 13.1. A — Sau deploy, exporter `up=0` và HTTP 401

Các khả năng:

- Secret file chưa được mount hoặc mount sai path.
- Token file có content cũ do `subPath` hoặc env var stale.
- Token mới đã cấp nhưng target chưa chấp nhận (rotation overlap thiếu).
- Token audience/scopes/tenant khác môi trường.
- `authorization` bị thay bằng `basic_auth` ngoài ý định.
- Exporter/Ingress routing sang endpoint khác có yêu cầu auth khác.

**Kiểm:** Targets `lastError`/`scrapeUrl`, loaded config auth reference, Secret name/key/version, projection status, IdP/target audit logs. Không in token và không chuyển sang HTTP plaintext để “test nhanh”.

### 13.2. B — `up=0`, TLS cert verify failure sau CA rotation

Nguyên nhân có thể là `ca_file` sai, certificate SAN không khớp `server_name`, CA chưa phân phối tới mọi Pod, cert/key không đồng bộ, hoặc một replica backend vẫn dùng CA cũ.

**Kiểm:** Certificate chain, expiry, SNI/hostname, Secret versions trên tất cả replicas và kết quả TLS handshake trong diagnostic context được phép. Sửa thứ tự rotation/trust bundle, không mặc định `insecure_skip_verify: true`.

### 13.3. C — `prometheus.yml` đã đổi nhưng Targets vẫn như cũ

Kiểm:

1. Generated YAML đã được deploy chưa?
2. ConfigMap volume có được cập nhật? Có dùng `subPath` không?
3. Prometheus đã được SIGHUP/reload/auto-reload hoặc rollout chưa?
4. `prometheus_config_last_reload_successful` và timestamp?
5. `/api/v1/status/config` khớp expected artifact?
6. Operator có chọn ServiceMonitor/PodMonitor mới không?
7. Có config invalid khiến reload giữ phiên bản cũ?

**Không** vội restart tất cả HA replicas; một file invalid trên disk có thể khiến restart fail, trong khi process đang chạy bằng config cũ vẫn khỏe.

### 13.4. D — Staging metrics xuất hiện trong production dashboard

Có thể do `remote_write.url` sai, tenant header mapping sai, `external_labels.environment` bị hardcode production, Grafana datasource trỏ backend chung, hoặc backend chưa enforce tenant isolation.

**Kiểm:** Desired/rendered/loaded env values, remote URL allowlist, receiver tenant, series labels, query tenant scope. Không chỉ kiểm remote HTTP 2xx; một backend sai vẫn có thể nhận dữ liệu.

**Mitigation:** Cô lập route gửi sai, sửa mapping, đánh giá data governance/retention và cảnh báo downstream ảnh hưởng. Không xóa hàng loạt series/TSDB bằng Admin API trước khi có backup/approval/runbook.

### 13.5. E — Remote write backlog tăng sau token rotation

Local exporters vẫn `up=1` vì scrape không phụ thuộc remote-write token. Nhưng backend trả 401/403, retry/backoff/backlog tăng.

**Kiểm:** Remote-write errors/queue, token version, tenant scope, backend receiver logs và WAL/queue limits. Nếu rollback token cũ đã revoke, cần issue v3 hoặc phối hợp IdP, không thể chỉ đổi Secret reference về v1.

### 13.6. F — Prod vẫn dùng token cũ dù Kubernetes Secret updated

Rà:

- Token được dùng qua `SecretKeyRef env`? Env vars chỉ đọc tại Pod creation.
- Secret mount dùng `subPath`? Không tự nhận update.
- Projected Secret directory đã đến kubelet/Pod chưa?
- Prometheus HTTP client đọc credential file lúc nào theo implementation?
- Có cần reload/rollout controller? Reconciler có healthy?
- Có nhiều replicas chưa được sync?

Không suy kết quả từ thời điểm `kubectl apply secret` duy nhất; kiểm runtime version và backend access.

### 13.7. G — Helm deploy “PASS” nhưng lộ password trong history

Một job CI dùng `--set remoteWrite.password=...`, chart render Secret object plaintext/base64, Helm giữ release record. Dù `prometheus.yml` được mount chỉ với `credentials_file`, password vẫn nằm ở deploy artifacts.

**Khắc phục:** Revoke/rotate, giới hạn quyền read Helm release storage, xóa/bảo vệ artifacts theo incident policy, thay chart để chỉ tham chiếu Secret đã được external controller cấp. Không coi việc xóa password khỏi values ở commit tiếp theo là đủ.

### 13.8. H — Team A tự tạo ServiceMonitor trỏ đến Secret không thuộc họ

Nếu Operator có quyền đọc nhiều Secrets và Monitor spec cho phép tùy ý chọn `authorization.credentials.name`, một user có thể gây lạm dụng credential/target. Tùy namespace/CRD rules, request có thể bị reject, hoặc có nguy cơ dùng secret không được phép.

**Khắc phục:** RBAC/admission/namespace/Secret ownership, restrict Monitor writer and target endpoints, `arbitraryFSAccessThroughSMs.deny` khi hỗ trợ. Không dùng một cluster-wide credential chung cho mọi namespace.

### 13.9. I — Metrics biến mất sau khi đổi `cluster` label

Nếu dashboard/rule chọn `{cluster="prod-a"}` nhưng deploy đã đổi thành `cluster="production-a"}`, query trả rỗng, dù scrape vẫn tốt.

**Khắc phục:** Quản lý `external_labels`/target label migration có contract và query compatibility, test Grafana/remote backend. Không điền zero vô điều kiện để che missing series.

### 13.10. J — Đã đổi Secret nhưng target chỉ lỗi sau một giờ

Nếu OAuth2 client secret mới chỉ được dùng khi access token cần refresh, sau rotate có thể có khoảng thời gian `up=1`. Sau token expiry, IdP từ chối client auth.

**Khắc phục:** Test qua token refresh cycle ở staging hoặc có health checks phù hợp; xác minh `client_id`/`client_secret_file`/`token_url`/scopes và IdP policy. Một scrape thành công đầu tiên không chứng minh rotation đã hoàn tất.

### 13.11. Bảng triệu chứng → tầng lỗi

| Triệu chứng | Tầng nghi ngờ | Cần đọc |
|---|---|---|
| Pod không lên: missing Secret/key | Kubernetes projection | Events/Secret ref/key, RBAC |
| Prometheus config reload fail: permission denied | Filesystem/Secret mounts | Process UID/GID, path, logs |
| `up=0`, HTTP 401/403 | Credential/scope/backend auth | Target lastError, IdP audit |
| `up=0`, TLS verify error | CA/cert/SNI/trust | TLS chain/Secret version |
| `up=1` nhưng business metric rỗng | Labels/relabeling/query | Raw vs ingested series |
| Local data có, remote backend no-data | Remote write | URL/tenant/queue/auth |
| Env override trong Git đổi, runtime vẫn cũ | Render/sync/reload | Generated/loaded config |
| Một replica HA dùng Secret khác | Projection/rollout drift | Per-Pod version/effective config |
| Alert route sang prod từ staging | External labels/Alertmanager env | Routing/receiver config |
| Secret value xuất hiện trong logs | CI/deployer/HTTP debug leakage | Logs, revocation/incident |
| Config trong image chứa prod token | Supply chain artifact | Image/build context/history |
| `external_labels` bị nhầm | Env values/render policy | Remote labels/dedup |
| Target mới gửi credential sang host lạ | Service discovery/Monitor abuse | Target URL, auth refs, egress |
| `promtool` PASS nhưng API 401 | Runtime secret, không phải config syntax | HTTP auth/Secret projection |
| Reload success nhưng Grafana sai cluster | Data contract/routing | Series labels/datasource |

### 13.12. Tám câu hỏi để bắt đầu incident

1. Môi trường/cluster/replica nào chịu ảnh hưởng?
2. Thay đổi gần nhất là template, environment values, Secret version hay binary/Operator?
3. Giá trị thật ở **rendered/loaded config** là gì?
4. Secret được phân phối qua volume, subPath, env hay external provider?
5. Chỉ scrape bị lỗi hay remote write/alerts cũng bị ảnh hưởng?
6. HTTP status/TLS/IdP/error logs xác nhận tầng nào?
7. Có cross-environment data/credential exposure không?
8. Rollback artifact có cần cấp lại credential hay không?

Nếu chưa có evidence, đánh dấu `UNKNOWN` thay vì đoán từ HTTP 200 hoặc Kubernetes Secret update timestamp.

## 14. Di trú từ hardcoded secrets sang references theo từng giai đoạn

### 14.1. Đừng chỉ đổi YAML rồi quên credential đã bị lộ

Anti-pattern cũ (chỉ minh họa):

~~~yaml
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      credentials: "PLACEHOLDER_SECRET_NEVER_USE"
~~~

Even if the string above is placeholder, cấu trúc **inline credential** là rủi ro nếu repo/artifact có token thật. Trong dự án thực, giả định credential đã từng được commit/CI expose, phải đánh giá phạm vi và **rotate/revoke token cũ** theo security process.

### 14.2. Mục tiêu của migration

Sau migration:

~~~yaml
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

Token thật được cấp bởi secret manager/controller có quyền hẹp. Remote URL là environment value. Không đưa credential vào chart values hay ConfigMap.

### 14.3. Các giai đoạn khuyến nghị

**Giai đoạn 0 — Inventory:** Tìm tất cả bản sao secret trong Git, Git history, CI logs/artifacts, Helm releases, images, host files, backups, wiki/docs và Alertmanager config. Không in token trong báo cáo.

**Giai đoạn 1 — Thiết kế:** Chọn Secret owner, ACL, per-environment token scopes/expiry, runtime paths và update mechanics. Chọn cả fallback/incident owner.

**Giai đoạn 2 — Tạo credential mới:** Cấp v2 có quyền hẹp, backend cho overlap nếu được phép, giữ v1 hoạt động để tránh gap.

**Giai đoạn 3 — Cập nhật config references:** Thay inline credential bằng `*_file` trong shared template, render per-env paths đúng, canary staging.

**Giai đoạn 4 — Áp Secret projection:** Mount v2 vào right container/path, check permissions và config parser, reload/rollout có kiểm soát.

**Giai đoạn 5 — Canary data:** Verify targets, remote queue, backend arrival/tenant, Grafana/alerts.

**Giai đoạn 6 — Revoke old:** Khi tất cả consumers dùng v2, revoke v1, xử lý leaked artifacts và ghi security audit.

**Giai đoạn 7 — Harden:** Add CI secret scanning, forbid inline fields, branch protection, network endpoint allowlists và regression tests.

### 14.4. Tách triển khai schema khỏi revoke khi có thể

Nếu bạn vừa đổi all jobs từ inline token sang file và ngay lập tức revoke v1 trước khi bất kỳ Pod nào nạp v2, cả cụm monitoring có thể mất khả năng scrape. Tách thành hai change windows liên kết và có rollback:

- Change A: File mounted + config references, token v2 được backend chấp nhận, canary PASS.
- Change B: Revoke v1, tighten roles, audit no old use.

Trong security incident nghi token v1 bị lộ, có thể cần revoke gấp thay vì overlap; ghi rõ trade-off data gap và incident priority, không áp quy trình “không downtime” bất chấp bảo mật.

### 14.5. Kế hoạch rollback độc lập

| Đối tượng | Rollback khả thi? | Điều kiện |
|---|---|---|
| Shared config template | Restore previous commit | Không chứa secret compromised |
| Environment values | Restore previous values | Old remote destination/tenant còn đúng |
| Secret projection path | Restore mount/ref | File/Secret version còn tồn tại |
| Credential v1 | Có thể không | Đã revoke thì không dùng lại |
| Certificate CA | Có điều kiện | Backend/clients còn trust old CA |
| Helm/Operator version | Có điều kiện | CRD/api compatibility và data state |
| Missing scrape samples | Không tự phục hồi | Chỉ có thể backfill nếu pipeline riêng được phép |

### 14.6. Mẫu change ticket cho migration

~~~text
Change ID and owner:
Affected environments/jobs/remote destinations:
Old inline credential locations (no raw values):
New Secret name/key/path:
Old/new credential version IDs:
Backend overlap policy:
Render/CI validation:
Per-replica deployment order:
Target and remote-write canary:
Revoke time and security evidence:
Rollback plan excluding compromised credentials:
Data/alert impact and follow-ups:
~~~

## 15. Lab read-only: đánh giá sự tách lớp trong một triển khai giả định

### 15.1. Phạm vi lab

Giả định có artifact test và Prometheus lab cho `dev`/`staging`, không đụng production. Người học kiểm logic và references, **không cần xem plaintext token thật**. Nếu không có cluster, dùng bảng và examples trong bài để trả lời thay cho lệnh.

### 15.2. Đề bài: đánh giá config trước migration

~~~yaml
global:
  external_labels:
    environment: production
    cluster: prod-eu-01
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.prod.internal:9102"]
    authorization:
      credentials: "DEMO_NOT_REAL_TOKEN"
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      credentials: "DEMO_NOT_REAL_TOKEN"
~~~

Đây là **anti-pattern để học**, không chứa token thật. Hãy chỉ ra những điều sai nếu copy nguyên file sang staging.

**Đáp án khung:** staging có `environment`/`cluster`/target/remote endpoint production, dùng chung credential inline cho scrape và remote-write, thiếu secret ownership/canary/tenant isolation. Việc đổi `environment=staging` duy nhất không sửa được toàn bộ rủi ro.

### 15.3. Thiết kế bản thay thế an toàn

Yêu cầu:

1. Shared source giữ job `checkout` và authentication **file references**.
2. Staging override cấp `environment=staging`, `cluster=stg-eu-01`, staging targets và remote URL.
3. Hai credential paths khác nhau: `checkout-token` và `remote-write-token`.
4. Secret provider cấp actual values đúng namespace/tenant, không qua Git.
5. CI render cả staging/prod và kiểm endpoint allowlists.
6. Prometheus lab reload, Targets `up` và remote-write arrival canary.

Ví dụ kết quả nonsecret:

~~~yaml
global:
  external_labels:
    environment: staging
    cluster: stg-eu-01
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.staging.internal:9102"]
    authorization:
      credentials_file: /etc/prometheus/secrets/checkout-token
remote_write:
  - url: https://metrics-staging.example.invalid/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

### 15.4. Test giá trị môi trường bằng bảng

| Assertion | Staging | Production |
|---|---|---|
| `external_labels.environment` | staging | production |
| `cluster` | stg-eu-01 | prod-eu-01 |
| Checkout target | staging-only | prod-only |
| Remote URL | staging backend | prod backend |
| Secret names | staging scoped | prod scoped |
| Credential contents trong Git | Không | Không |
| Pager destination | staging channel | prod on-call |
| Owner và approvals | Staging owner | Prod owner |

Nếu một assertion thiếu evidence, kết luận `UNKNOWN`; không coi sự khác nhau của filename là đủ chứng minh dữ liệu khác.

### 15.5. Kiểm tra Prometheus lab (read-only)

Với lab đã được cấp quyền đọc:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

Không paste raw loaded config vào tài liệu công khai vì có thể chứa topology, paths hoặc fields sensitive; chỉ trích thông tin cần kiểm. Không dump Secret content bằng `kubectl get secret -o yaml` trong bài lab.

### 15.6. Kiểm với `kubectl auth can-i` nếu có cluster

Lệnh hỏi quyền (không mutate):

~~~bash
kubectl auth can-i get secrets -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer

kubectl auth can-i patch prometheuses.monitoring.coreos.com -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i create pods/portforward -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer
~~~

`--as` đòi caller có quyền impersonation; nếu bị Forbidden vì không được impersonate, **không suy** service account đích có deny permission. Tham vấn cluster owner để kiểm policy; không thử vượt quyền.

### 15.7. Thử secret update không gây gián đoạn bằng giả lập

Trong staging riêng hoặc giấy mô phỏng:

- v1 credential hoạt động, backend chấp nhận cả v1/v2 trong overlap.
- Secret provider cấp v2 và mount directory update.
- Controller reload/rollout theo đúng mechanics.
- Query canary cho scrape và remote write.
- Revoke v1 sau khi tất cả replicas xác nhận.
- Xác minh không còn v1 use và logs không ghi token.

Nếu architecture dùng `subPath` hoặc env vars, kế hoạch phải có **Pod restart/rollout**, không giả định hot update.

### 15.8. Mẫu biên bản lab

~~~text
Environment/UTC:
Source template revision:
Environment overlay revision:
Rendered config file/hash:
Secret refs/name/key/path (no values):
Secret projection method:
Prometheus/Operator/Helm versions:
Effective external labels and remote endpoint:
Targets/rules/local queries:
Remote write arrival/tenant evidence:
RBAC/AuthZ findings:
Rotation/canary/rollback plan:
PASS / FAIL / UNKNOWN:
~~~

Một lab chỉ đạt khi nêu được **secret nào nằm đâu**, **giá trị môi trường nào do ai cung cấp**, **người nào có quyền thay đổi**, và **runtime có thật sự dùng đúng version hay không**.

## 16. Runbook xử lý sự cố thay đổi môi trường/bí mật

### 16.1. Mục tiêu xử lý

Khi credential/config change làm mất metrics hoặc nghi dữ liệu gửi sai nơi:

1. Giữ một Prometheus replica còn hoạt động nếu có HA.
2. Chặn hành động/truy cập trái phép mà không làm gián đoạn alerting không cần thiết.
3. Bảo toàn logs/change versions/Secret metadata (không raw secret).
4. Xác định đúng tầng lỗi: render, projection, reload, auth, TLS, routing, TSDB.
5. Phục hồi bằng artifact/credential hợp lệ có approval.
6. Đánh giá data gap và cross-tenant exposure.
7. Cập nhật CI/admission policies để không lặp lại.

### 16.2. Bước 1 — Đóng băng scope thay đổi

Ghi:

~~~text
Affected environment/namespace/Prometheus instances:
UTC timeline and first bad deployment:
Shared template and overlay revisions:
Secret version IDs and projection method:
Backend/target endpoints and tenants:
Change owner/reviewer/CI job:
Target health/remote write/alerts:
Untrusted access or exposure suspected?:
~~~

Không chia sẻ credential content; giữ evidence trong hệ thống có quyền thích hợp.

### 16.3. Bước 2 — So desired, rendered và loaded

- Source Git template đúng không?
- Env overlay có trỏ remote backend/tenant chính xác?
- Rendered artifact có unresolved `${...}`/empty required fields không?
- Generated ConfigMap/Operator CR có applied đúng revision không?
- Secret projection path có đúng không?
- Prometheus đã reload/rollout? Last reload metrics/loaded config?
- Mỗi HA replica có cùng config policy và Secret version không?

Nếu Prometheus đang chạy config cũ hợp lệ nhưng disk file mới malformed, **đừng restart vội**, vì có thể làm process không khởi động được.

### 16.4. Bước 3 — Tách auth/TLS khỏi label/metric lỗi

| Quan sát | Ưu tiên |
|---|---|
| `up=0` + permission denied on file | Mount, UID/GID, ACL |
| `up=0` + HTTP 401/403 | Token scope/expiry/backend audience |
| `up=0` + TLS verify failure | CA, cert, SAN, SNI, time |
| `up=1` nhưng missing metric | Relabel/metric naming/query |
| Local TSDB OK, remote lag | Remote queue/auth/URL |
| Data đến sai tenant | Env values/external_labels/backend mapping |
| Alert page sai môi trường | Labels/Alertmanager route/receiver |
| Reload successful nhưng không thấy commit mới | Deployment controller/revision mismatch |

### 16.5. Bước 4 — Mitigation và rollback

- Với token rotation fail, xác minh v1 còn hiệu lực trước khi rollback; nếu revoked, cấp v3 theo incident runbook.
- Với sai URL/tenant, hạn chế egress tới unauthorized destination và khôi phục allowlisted URL có review.
- Với TLS trust-chain mismatch, triển khai CA overlap/valid certificate, không tắt verification toàn bộ.
- Với ConfigMap/Secret mount stale, rollout/reloader theo actual update mechanics.
- Với `external_labels` sai, sửa source-of-truth rồi verify remote data identity.
- Với Operator selection issue, kiểm namespace/label selectors/Secret namespace ownership.

Đừng xóa TSDB/remote data không có approval/evidence khi nghi data leak; phối hợp đội bảo mật và data-governance owners.

### 16.6. Bước 5 — Xác minh kết thúc incident

Một incident chỉ đóng khi:

- Config/references đã được load đúng vào mọi replicas.
- Token/cert đang được backend chấp nhận, no unauthorized use.
- Targets/alerts/rules đủ freshness và meaning.
- Remote samples đến đúng tenant/region, backlog bình thường.
- Mọi compromised credentials đã revoke/rotate.
- Audit timeline/approvals/CI gates đã được cập nhật.
- Data gaps và downstream contamination được ghi rõ.

### 16.7. Post-incident template

~~~text
Incident ID, severity, UTC start/end:
Impacted environments, Prometheus instances:
Change type: shared/env/secret/flag/controller:
Secret refs/version IDs, never plaintext:
Wrong destination/tenant or exposure:
Render/deploy/reload timeline:
What monitoring/alerts were lost:
Data gap/backlog/remote storage impact:
Root cause and contributing permission/policy gaps:
Restoration and credential revocation evidence:
Regression test, owner, deadlines:
~~~

**Kết luận:** Xử lý sự cố bí mật không dừng ở việc “scrape lại được”; còn phải bảo đảm đúng identity, đúng tenant, đúng nơi lưu dữ liệu và không còn credential bị lộ.


## 17. Tình huống vận hành: cùng “deploy thành công” nhưng hậu quả khác nhau

### 17.1. Tình huống A — Một token chung cho staging và production

**Hiện trạng:** Hai môi trường dùng chung `remote-write-token` do tiện vận hành; cùng quyền ghi backend.

**Rủi ro:** Một staging workload bị compromise có thể ghi metrics dưới identity prod nếu tenant isolation/labels chỉ được kiểm bằng convention. Rotation staging buộc prod rollout.

**Thiết kế lại:** Token khác nhau theo environment/tenant, quyền ghi chỉ destination cần thiết, remote URL allowlist, labels và tenant enforcement ở backend, rotation độc lập. Không chỉ đặt tên token khác mà giữ nguyên global admin scope.

### 17.2. Tình huống B — Một chart dùng `--set password=...`

**Hiện trạng:** CI không commit token vào Git nhưng truyền plaintext qua command line, rồi `helm upgrade` thành công.

**Rủi ro:** Process args/command logs/Helm release history có thể giữ credential. Log masking không chứng minh artifacts sạch.

**Sửa:** Chart dùng Secret references có sẵn; controller riêng fetch secret từ external store; hạn chế quyền đọc Helm release storage; rotate token từng được truyền inline và đánh giá lịch sử.

### 17.3. Tình huống C — ConfigMap đã cập nhật, Prometheus vẫn dùng config cũ

**Hiện trạng:** GitOps báo Synced; exporter mới chưa có trong Targets.

**Khả năng:** ConfigMap projection delayed, `subPath`, Prometheus chưa reload, Operator không chọn Monitor hoặc config mới invalid nên reload không apply.

**Sửa:** So source → rendered → mounted → loaded config → Targets. Đừng restart toàn bộ HA instances trước khi xác nhận file trên disk hợp lệ.

### 17.4. Tình huống D — Secret updated nhưng remote write vẫn dùng v1

**Hiện trạng:** Secret source v2 đúng; remote backend thấy v1 và sau khi revoke báo 401.

**Khả năng:** Token đưa qua env var nên Pod chưa restart; `subPath` không cập nhật; client cache; một HA replica chưa rollout.

**Sửa:** Kiểm từng Pod/cơ chế projection và reload/rollout; cấp lại credential hợp lệ theo approval. Không in token để so diff trực tiếp; dùng version IDs/audit logs.

### 17.5. Tình huống E — Staging gây production paging

**Hiện trạng:** Alert rules shared nhưng staging `external_labels.environment=production` hoặc Alertmanager target trỏ production receiver.

**Nguyên nhân:** Environment values không có gate chống cross-route. File rule đúng nhưng notification behavior sai.

**Sửa:** CI assert labels/Alertmanager per environment, staging synthetic alert test, rollback mapping, ghi false alerts và tác động on-call.

### 17.6. Tình huống F — Prometheus Server SA có quyền đọc mọi Secret

**Hiện trạng:** SRE thêm ClusterRole `get/list secrets` toàn cluster để “đơn giản hóa Monitor auth”.

**Rủi ro:** Compromise process/target selection có thể dẫn tới lộ nhiều credentials; writer của Monitor có thể tận dụng tham chiếu arbitrary file.

**Sửa:** Restrict Secret ownership/namespace/roles; Operator sử dụng `authorization.credentials` Secret selectors; xem `arbitraryFSAccessThroughSMs.deny` và policies phù hợp. Không áp một cluster-admin token cho mọi target.

### 17.7. Tình huống G — Sửa `remote_write.url` nhưng không sửa credentials

**Hiện trạng:** PR chỉ đổi URL từ staging backend sang host lạ, token file giữ nguyên.

**Rủi ro:** Metrics cùng Authorization header có thể gửi ra ngoài vùng tin cậy nếu egress cho phép. Việc token không xuất hiện ở diff **không có nghĩa change an toàn**.

**Sửa:** Validate endpoint allowlist/tenant/TLS, review network egress và user authorization thay config, audit requests và cân nhắc rotate nếu nghi credential đã bị gửi đi.

### 17.8. Tình huống H — Đổi CA làm chỉ một số targets DOWN

**Hiện trạng:** Secret chứa CA bundle mới đã cập nhật trên một số nodes, backend rollout không đồng bộ.

**Nguyên nhân:** Rotation order/volume update delay hoặc server certificate SAN mismatch. Không phải lỗi PromQL.

**Sửa:** Dual-trust CA migration khi phù hợp, kiểm Pod-specific projections và TLS handshake, ngừng rollout nếu canary fail; không tắt server verification.

### 17.9. Tình huống I — Operator Monitor bị từ chối do Secret namespace

**Hiện trạng:** `ServiceMonitor` ở `team-a` tham chiếu Secret đặt ở namespace `monitoring` chỉ bằng name/key. Operator không resolve được.

**Nguyên nhân:** Secret selector có namespace scope theo CRD/API, không có cross-namespace lookup tự động.

**Sửa:** Thiết kế Secret ownership và sync phù hợp, đúng namespace/CRD; không copy nguyên prod secret bừa bãi. Kiểm Operator reconcile logs và rendered config trước kết luận.

### 17.10. Tình huống J — Khóa cũ revoke làm rollback thất bại

**Hiện trạng:** Sau rotation v2 gặp lỗi và CI rollback về manifest v1, nhưng token v1 đã bị thu hồi.

**Nguyên nhân:** Rollback configuration không rollback hiệu lực credential ngoài hệ thống. Một commit cũ không thể tái tạo secret đã revoke.

**Sửa:** Issue v3 hoặc backend-approved recovery; thiết kế overlap/rollback boundaries và phối hợp secret owner trong change ticket.

### 17.11. Tình huống K — Trong Git không có secret nhưng image chứa nó

**Hiện trạng:** Docker build từng dùng `COPY credentials.json /etc/prometheus/secrets/` rồi xóa trong layer sau, image push lên registry.

**Rủi ro:** Secret có thể còn trong image layer/history/build cache. Không đủ khi nhìn final filesystem không thấy file.

**Sửa:** Remove from build context, dùng runtime mount/secret manager, rotate compromised credential, audit registry/cache/access. Không để CI build nhận prod secret nếu chỉ build image Prometheus.

### 17.12. Tình huống L — `envsubst` phá relabel replacement

**Hiện trạng:** Deployer render toàn bộ Prometheus YAML bằng `envsubst`. Một rule có `replacement: "$1"` để copy regex capture group. Sau render, chuỗi bị thay/để rỗng theo shell environment.

**Hậu quả:** Nhãn target sai, có thể gộp series identity hoặc mất targets dù YAML vẫn valid.

**Sửa:** Dùng Helm/Kustomize renderer đúng schema hoặc whitelist biến render; escape `$` trong quy tắc, snapshot-test generated config và compare to expected.

### 17.13. Tình huống M — Reuse metric rules nhưng không xét remote multi-cluster

**Hiện trạng:** Recording rule `sum by(job)(rate(...))` đúng trên một Prometheus local, nhưng khi query global backend có nhiều clusters thì tỷ lệ/lưu lượng gộp nhầm.

**Nguyên nhân:** Environment/cluster labels và query aggregation contract không nhất quán; `external_labels` propagation khác local/global.

**Sửa:** Xác định query plane, giữ namespace/cluster identity và test rule/SLI trên remote backend. Không chỉ sửa một regex trong config source mà thiếu migration plan.

### 17.14. Tình huống N — Một user đọc status/config và lộ topology

**Hiện trạng:** Viewer có quyền đọc status API và đưa full YAML vào public issue. Secrets có thể đã redact nhưng target URLs, remote endpoints, tenant labels và file paths bị lộ.

**Khắc phục:** Điều chỉnh gateway/AuthZ và policy chia sẻ artifacts; redact metadata trước khi đưa vào issue; không giả định native secret redaction bao phủ mọi thứ nhạy cảm.

### 17.15. Tình huống O — Scrape OK, remote write chỉ lỗi ở đợt refresh OAuth

**Hiện trạng:** Trong 30 phút đầu sau rotation, mọi dashboards local vẫn khỏe. Khi access token hết hạn, remote sender phải xin token mới bằng client secret sai và remote write fail.

**Khắc phục:** Test OAuth token refresh trong staging và quan sát remote backend ingestion/queue xuyên qua refresh window; không chốt PASS chỉ bằng một request đầu tiên.

### 17.16. Bảng chẩn đoán nhanh

| Quan sát | Đọc gì đầu tiên | Không làm gì vội |
|---|---|---|
| `up=0`, 401/403 | Target lastError, Secret version/scope | Tắt auth |
| `up=0`, TLS verify fail | CA bundle, cert SAN, projection | `insecure_skip_verify` |
| ConfigMap changed, no new target | Render, selected Monitor, reload state | Restart toàn bộ replicas |
| Helm Success nhưng token từng truyền inline | Helm history/logs và secret incident | Chỉ xóa token ở current values |
| Remote write no data, local UP | URL, tenant, queue, credential scope | Sửa PromQL tùy tiện |
| Staging metrics trong prod | External labels/remote URL/backend tenant | Đổi dashboard thành zero |
| Alert route sai môi trường | External labels, Alertmanager endpoints | Disable all alerts |
| Secret mount path không tồn tại | Pod volumes/Secret key/namespace | chmod 777 |
| v1 revoked, rollback fails | Credential lifecycle/IdP | Chạy lại rollback liên tục |
| Prometheus SA đọc Secret quá rộng | RBAC/Operator/Monitor policy | Dùng thêm admin token |
| Generated YAML còn `${VAR}` | Template render/check required values | Bỏ validation |
| Hai HA replicas khác labels | Per-replica artifacts/projection | Kết luận một replica đủ |
| Metric label chứa `api_key` | Instrumentation/TSDB/remote data leak | Chỉ xóa config secret |

### 17.17. Cách viết kết luận sự cố có bằng chứng

Một postmortem tốt phân biệt rõ:

- **Nguồn gốc:** shared template, env override, Secret source, controller, runtime process hay backend.
- **Bằng chứng:** commit/revision, exact Secret reference/version (không giá trị), loaded config, UTC timestamp, HTTP status/target labels.
- **Ảnh hưởng:** scrape gaps, remote write backlog, wrong tenant, alert routing, credential exposure.
- **Kiểm soát mới:** policy test, admission, RBAC, secret rotation schedule, canary, rollback.
- **Điểm chưa chắc:** ghi `UNKNOWN` và owner/due date để điều tra, không tự biến thiếu dữ liệu thành PASS.

**Đừng xem dấu xanh của pipeline như bằng chứng dữ liệu đã tới đúng môi trường.** Cần runtime verification ở đúng nơi query/nhận dữ liệu.


## 18. Bài tập có đáp án (24 câu)

### Bài A — Phân loại một giá trị

`cluster=prod-eu-1`, `remote_write.url` và bearer token nên nằm trong cùng file dùng chung không?

**Đáp án:** Không. `cluster` và remote-write URL thuộc **environment values** (có thể vẫn giới hạn quyền đọc vì topology); token là **secret**. Shared template chỉ nên giữ logic và Secret reference/path.

### Bài B — Mẫu `${DEPLOY_ENV}` có tự mở rộng?

Prometheus được chạy với `DEPLOY_ENV=staging` và `external_labels.environment: "${DEPLOY_ENV}"` trong YAML. Nó có tự tạo label staging không?

**Đáp án:** Không mặc định. Prometheus không có template interpolation tổng quát cho mọi YAML field. Renderer/deployer phải tạo effective config với `staging` trước khi Prometheus load và kiểm thành công.

### Bài C — Dùng envsubst có nguy cơ nào?

Một relabel rule dùng `replacement: "$1"`. Vì sao chạy `envsubst` vô điều kiện lên cả YAML nguy hiểm?

**Đáp án:** `$1`/`${...}` có thể bị renderer thay ngoài ý định; kết quả có thể sai label identity dù YAML hợp lệ. Dùng whitelist biến, renderer phù hợp và golden diff test.

### Bài D — Password file thay cho inline password

Cần Basic Auth password cho exporter. Trường Prometheus thích hợp để tránh ghi plaintext trong shared config là gì?

**Đáp án:** `basic_auth.password_file`. Value là path mà Prometheus process có quyền đọc; secret content phải do secret manager/mount cấp, có TLS và scope phù hợp. Không đặt đồng thời `password` và `password_file`.

### Bài E — Bearer token cho remote write

Có thể dùng `authorization.credentials_file` cho remote write không? Vì sao nên tách với token scrape?

**Đáp án:** Có. Remote write là quyền **ghi metrics tới receiver/tenant**, còn scrape token thường là quyền đọc exporter. Dùng credentials có phạm vi riêng để giảm blast radius và cho phép rotation độc lập.

### Bài F — OAuth2 client secret

Prometheus `oauth2.client_id` ở YAML, client secret lấy từ file nào?

**Đáp án:** `oauth2.client_secret_file` theo schema/version hỗ trợ. `client_id` thường có thể là nonsecret nhưng vẫn được quản lý theo environment; không dùng production OAuth client ở staging, và kiểm token URL/audience/scopes.

### Bài G — TLS private key thuộc lớp nào?

CA bundle và client private key có thể cùng commit vào Git vì đều là file `.pem`?

**Đáp án:** Không. CA có thể là public trust material với integrity controls; private key là **secret** và phải được phân phối qua protected storage/mount. Filename extension không quyết định sensitivity.

### Bài H — Base64 có mã hóa không?

Một Kubernetes Secret `data.token` là base64 string. Có an toàn để commit plaintext token đã encode vào public repo không?

**Đáp án:** Không. Base64 là encoding có thể decode, không phải encryption. Kubernetes Secrets còn cần encryption at rest, RBAC/Pod controls và quản lý key/backup.

### Bài I — ConfigMap cho token?

Tại sao không nên đặt token trong ConfigMap rồi mount vào Prometheus cho tiện?

**Đáp án:** ConfigMap dành cho cấu hình nonsecret, có thể bị nhiều users/controllers đọc. Secret cần access controls riêng; tốt nhất dùng secret store/Secret object với RBAC, encryption và scopes, không đưa password vào ConfigMap.

### Bài J — Update Secret volume

Secret mount dưới directory đã cập nhật trong Kubernetes. Process chắc chắn đang dùng token mới ngay lập tức?

**Đáp án:** Không. Projection là eventually consistent, và Prometheus client có thể có cơ chế đọc/cache/reload riêng. Kiểm runtime version và backend acceptance; không chỉ dựa vào API timestamp.

### Bài K — `subPath`

Nếu Secret được mount bằng `subPath`, nó có tự nhận cập nhật như một mounted directory thông thường?

**Đáp án:** Không theo Kubernetes docs. `subPath` Secret/ConfigMap mount không tự nhận updated content; thường cần rollout/Pod replacement hoặc thiết kế khác.

### Bài L — SecretKeyRef env var

Token được inject qua env var của container. Secret đổi có làm biến môi trường process đang chạy đổi theo không?

**Đáp án:** Không. Environment variables được thiết lập lúc Pod/container start; cần tạo lại container/rollout để nhận giá trị mới. Prometheus cũng không tự dùng env var làm `authorization.credentials` trừ khi có renderer/wrapper riêng.

### Bài M — Prometheus config reload

ConfigMap đã cập nhật và `gitops sync=success`. Có thể kết luận Prometheus đang dùng config mới không?

**Đáp án:** Không. Cần kiểm volume projection/reloader/restart và `/api/v1/status/config` cùng reload metrics. Nếu config mới invalid, process có thể tiếp tục dùng config cũ.

### Bài N — `--web.config.file` khác main config?

Một TLS certificate/private key của Prometheus UI/API thay đổi. Có thể giả định cơ chế cập nhật y hệt `prometheus.yml` không?

**Đáp án:** Không. Web config được docs mô tả đọc mỗi HTTP request; main config/rules có reload semantics khác. Kiểm file/mount/cert chain/client behavior trên version thực.

### Bài O — Alertmanager và environment

Staging dùng chung recording/alert rules nhưng Alertmanager target trỏ prod pager. Đây là lỗi tách secrets hay lỗi environment?

**Đáp án:** Chủ yếu là **environment routing values**/configuration. Nó vẫn nghiêm trọng dù token không lộ. CI nên assert staging receiver không page prod và có canary notification test.

### Bài P — External labels sai

Staging `external_labels.environment=production` nhưng local `up` vẫn 1. Có đủ để cho deploy PASS không?

**Đáp án:** Không. External labels có thể ảnh hưởng remote write/alerts và remote query/HA dedup; local `up` không chứng minh nhãn external đúng. Xem remote/backend series identity và routing.

### Bài Q — Remote write URL sai

Credential file vẫn đúng, nhưng PR đổi remote write URL sang một host ngoài allowlist. Rủi ro gì?

**Đáp án:** Metrics và Authorization header có thể được gửi sang endpoint không tin cậy. Phải review URL/tenant/TLS/egress cùng credential scope, không coi PR an toàn vì không đổi token.

### Bài R — Helm `--set password`

Một nhóm không commit secret trong Git nhưng dùng `helm upgrade --set password=...`. Bí mật có thể tồn tại ở đâu?

**Đáp án:** Shell/process args, CI logs, Helm release state/history, rendered resources và backups. Dùng Secret references và controller riêng, rotate nếu credential đã bị lộ.

### Bài S — Operator Secret selector

Trong ServiceMonitor, cách nào tốt hơn: dùng `authorization.credentials` SecretKeySelector hay `bearerTokenFile` trỏ arbitrary path của Prometheus container?

**Đáp án:** Dùng SecretKeySelector theo CRD/namespace policy, kèm RBAC/admission. Arbitrary file paths có thể khiến token ServiceAccount bị gửi tới target không tin cậy; kiểm `arbitraryFSAccessThroughSMs.deny` khi hỗ trợ.

### Bài T — Rollback sau revoke

Token v1 đã revoke, deployment v2 fail. Rollback Git commit về v1 có làm authentication khôi phục không?

**Đáp án:** Không nếu credential v1 không còn hiệu lực. Cần secret owner cấp phiên bản hợp lệ mới hoặc backend recovery/overlap plan; artifact rollback và credential lifecycle độc lập.

### Bài U — Remote write queue sau rotate

Exporters đều `up=1` nhưng remote receiver không có samples mới. Kiểm gì trước?

**Đáp án:** Remote write URL/tenant/header/credential version, backend HTTP status và queue/backlog/failed samples. `up` chỉ cho biết scrape local, không chứng minh remote write thành công.

### Bài V — Quyền ConfigMap và Secrets

Một user có quyền tạo Pod tùy ý trong namespace nhưng không có `get secrets` trực tiếp. Có thể mặc định họ không truy cập được Secret không?

**Đáp án:** Không. Kubernetes docs cảnh báo người có quyền tạo Pod có thể mount Secret vào Pod và truy cập gián tiếp tùy policy. Cần RBAC, admission, PodSecurity, namespace isolation và secret provider controls.

### Bài W — Render all environments

Tại sao thay template common phải render dev, staging và prod trong CI, dù PR chỉ nói “sửa dev”?

**Đáp án:** Common template có thể làm các overlays khác mất required variables, sai YAML/targets, đổi auth fields/remote endpoints hoặc làm rules không parse. Render/test matrix bắt regression trước rollout.

### Bài X — Chọn cách xử lý sau secret rotation

Staging vừa rotate remote-write token: Secret source hiển thị v2, `up=1`, nhưng remote backend báo 401. Người thứ nhất muốn đổi PromQL, người thứ hai muốn dump token ra logs, người thứ ba muốn đối chiếu projection/loaded auth reference, backend tenant/scope và remote-write queue. Chọn ai?

**Đáp án:** Người thứ ba. `up=1` là scrape local, không kiểm remote write; cần xác minh Secret mount/env/subPath, token version, backend authorization và queue. Không in credential, không đổi PromQL tùy tiện và không rollback về v1 nếu đã revoke.


## 19. Checklist production: tách môi trường, bảo vệ bí mật, kiểm soát thay đổi

### 19.1. Source-of-truth và phân lớp

- [ ] Có một source-of-truth rõ ràng cho shared Prometheus config/rules.
- [ ] Environment overrides được quản lý theo dev/staging/prod, không copy-paste file toàn bộ.
- [ ] Mỗi environment value có owner, allowed range và reviewer.
- [ ] Secret values không xuất hiện trong shared source hoặc nonsecret values files.
- [ ] Phân loại hostname/tenant/cluster metadata có thể nhạy cảm dù không là password.
- [ ] Metric names/labels/units/rules có versioned contract dùng chung.
- [ ] `external_labels.environment`/`cluster`/`replica` có identity policy rõ ràng.
- [ ] Local PromQL và global remote query không mặc định có cùng external labels.
- [ ] Các khác biệt retention/capacity/alert receiver có lý do và policy.
- [ ] Không có production targets/tenant/credentials bị copy sang staging.
- [ ] Không có unresolved `${VAR}` hay required values rỗng sau render.

### 19.2. Prometheus secret references và runtime files

- [ ] Scrape Bearer `authorization.credentials_file` thay plaintext `credentials`.
- [ ] Basic Auth `password_file` thay inline password khi field hỗ trợ.
- [ ] OAuth2 `client_secret_file` thay inline secret.
- [ ] TLS private key được mount qua `key_file`, không nằm trong ConfigMap/Git.
- [ ] Scrape credentials và remote-write credentials khác scope/token.
- [ ] Không bật `insecure_skip_verify` để tránh phải xoay CA/cert đúng cách.
- [ ] `*_file` paths đúng với container/VM runtime filesystem.
- [ ] Prometheus UID/GID/ACL chỉ đọc các secrets cần thiết.
- [ ] Không mount tất cả secrets namespace vào cùng Pod/sidecar.
- [ ] Secrets không xuất hiện trong image layers/build context hoặc `ExecStart` flags.
- [ ] Web UI/API `--web.config.file` và Alertmanager secrets được đánh giá riêng.
- [ ] HTTP status/config/debug logs không bị coi là an toàn public chỉ vì secret redaction.

### 19.3. Kubernetes và Operator

- [ ] Kubernetes Secrets có RBAC hẹp và encryption at rest được bật/đánh giá.
- [ ] Không nhầm base64 encoding với encryption.
- [ ] Không commit Secret manifest plaintext vào Git hay image.
- [ ] ConfigMap dành cho nonsecret config; Secret cho key/token/password.
- [ ] Dùng directory Secret volume cho hot rotation khi phù hợp, tránh `subPath` stale.
- [ ] Nếu dùng env var cho secret, có rollout plan khi secret đổi.
- [ ] Kubelet projection delay/Secret refresh semantics được đưa vào runbook.
- [ ] Operator/Prometheus/ServiceMonitor CRD versions và generated config được kiểm.
- [ ] ServiceMonitor/PodMonitor dùng SecretKeySelectors được hỗ trợ; không arbitrary file refs.
- [ ] `arbitraryFSAccessThroughSMs.deny` được cân nhắc/bật khi phù hợp với workloads.
- [ ] Namespace/Secret ownership và RBAC cho Monitor creators được giới hạn.
- [ ] Prometheus Server SA, Operator SA, GitOps SA có trách nhiệm/permissions khác nhau.
- [ ] `pods/exec`/`pods/portforward` không mở đường bypass tới secrets hoặc admin HTTP.
- [ ] NetworkPolicy/egress hạn chế destinations có thể nhận metric/token.

### 19.4. CI/CD/GitOps

- [ ] CI render tất cả environments từ base + overlays, không chỉ một values file.
- [ ] `promtool check config` và `check rules` chạy trên artifact đã render và tool version phù hợp.
- [ ] Rule unit tests được cập nhật khi metric contract thay đổi.
- [ ] CI kiểm config/Secret references bằng schema/policy, không cần prod raw secrets.
- [ ] Có test remote URL/tenant/alert receiver per environment.
- [ ] Secret scanner chặn token/private key/`stringData` accidental commit.
- [ ] Không truyền secret qua Helm `--set`/CLI args hoặc dump `helm template --debug`.
- [ ] Helm release history/Secret resources/CI artifacts có access/retention controls.
- [ ] Container build không copy secret vào layer/cache.
- [ ] PR branch protection/CODEOWNERS/security approval cho changes nhạy cảm.
- [ ] GitOps/CD identity chỉ patch đúng resources/namespaces.
- [ ] Generated config/CRD revisions/hash truy vết được với change ticket.
- [ ] Config files update atomically; deployment logs không lộ credentials.
- [ ] Có canary/reload/rollback plan trước khi merge production changes.

### 19.5. Rotation, availability và data consistency

- [ ] Secret inventory đầy đủ: source, consumers, auth scope, version, expiry.
- [ ] Token/CA rotation có kế hoạch overlap khi backend hỗ trợ.
- [ ] Không revoke credential cũ trước khi canary/new consumers PASS nếu không có incident urgency.
- [ ] Cập nhật Secret mount/reload/rollout theo cơ chế thực, không giả định mọi field tự hot-reload.
- [ ] OAuth2 rotation được test qua token-refresh window.
- [ ] TLS cert/key pair và CA chain có kiểm tra SAN/expiry/hostname.
- [ ] Per-replica HA rollout xác minh Secret version/config revision.
- [ ] `up`/scrape samples/lastError trở lại baseline.
- [ ] Remote-write queue/failed samples/backend arrival đúng tenant.
- [ ] Alertmanager routing và notification receivers đúng môi trường.
- [ ] Không dùng local `up=1` làm bằng chứng remote write thành công.
- [ ] Nếu token cũ đã revoke, rollback plan cho credential mới thay vì restore old token.
- [ ] Data gaps/alert gaps không được tự coi đã backfill sau rollback.

### 19.6. An toàn dữ liệu và audit

- [ ] Không có password/token/PII trong metric labels, exemplars, logs hoặc dashboards.
- [ ] `remote_write.url`/proxy/tenant được allowlist/egress policy kiểm soát.
- [ ] Người sửa Monitor/file SD/target selectors được giới hạn quyền.
- [ ] Người sửa URL không tự có quyền đọc raw credential, trừ khi được phê duyệt.
- [ ] Secret manager/IdP/Kubernetes audit logs ghi principal/version/timestamp không chứa plaintext.
- [ ] Audit/config/Helm history được bảo vệ khỏi người có quyền xóa evidence.
- [ ] Tài liệu incident không đính kèm `kubectl get secret -o yaml` hoặc full config nhạy cảm.
- [ ] Nếu secret từng nằm trong Git/history/CI, có revoke/rotate và security incident assessment.
- [ ] Backup/snapshot/remote copies chịu data-governance policy.
- [ ] Rollback không bỏ qua token revocation và destination/tenant integrity.
- [ ] Thay đổi prod có approver/owner và closeout evidence theo UTC.
- [ ] Có synthetic/out-of-band monitoring nếu chính Prometheus ngừng hoạt động.

### 19.7. Ma trận quyết định nhanh

| Trường hợp | Điều đầu tiên cần xác minh | Chống chỉ định |
|---|---|---|
| `${CLUSTER}` còn trong loaded config | Render source/overlay + validation | Sửa runtime tay rồi bỏ Git |
| ConfigMap đổi nhưng loaded config cũ | Reconcile/mount/reload/subPath | Restart cả HA replicas |
| Secret đổi nhưng token vẫn cũ | Projection method, client reload | In token ra logs |
| `up=0` HTTP 401/403 | Credential version/scope/target | Tắt auth |
| TLS verify fail | CA/cert/SAN/Secret rotation | Disable TLS verification |
| Staging data ở prod backend | URL/tenant/external labels | Tô dashboard zero |
| Remote queue tăng nhưng local UP | Remote auth/endpoint/queue | Đổi recording rules vô căn cứ |
| Helm history chứa token | Rotate/incident + storage ACL | Chỉ xóa current values |
| Operator Monitor dùng arbitrary token file | Secret selectors/RBAC/admission | Cấp rộng quyền SA |
| Rollback dùng secret bị revoke | Reissue/IdP recovery | Retry old token vô hạn |
| Alert page sai team | Alertmanager receiver/env labels | Disable all alerting |
| Counter/SLI sai sau label migration | Metric contract/query layer | Đổ lỗi token ngay |
| File permissions lỗi | UID/GID/ACL/mount | chmod 777 |
| Một HA replica gửi sang tenant lạ | Per-replica loaded config | Chỉ xem Grafana qua LB |

**Tổng kết:** Shared templates làm giảm drift, nhưng phải giữ **environment values** có nguồn kiểm soát và **secret values** ngoài repo/rendered artifacts. Đúng quy trình gồm **render có validation → Secret projection → reload/rollout → kiểm Targets/rules/remote destinations → audit/rollback**. Không tự coi config hợp YAML, Pod Ready hoặc `up=1` là bằng chứng credentials an toàn và dữ liệu đến đúng tenant.

## 20. Tài liệu tham khảo và phạm vi phiên bản

Các nguồn sau là tài liệu chính thức hoặc đặc tả của những nền tảng được đề cập. Khi triển khai, đối chiếu theo **Prometheus/Operator/Kubernetes/Helm versions thực** và chính sách bảo mật doanh nghiệp.

1. [Prometheus — Configuration: scrape_configs, remote_write, HTTP auth fields và file references](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
2. [Prometheus — Command-line flags: config.file, web.config.file, lifecycle và reload](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
3. [Prometheus — Management API: health, ready, reload](https://prometheus.io/docs/prometheus/latest/management_api/)
4. [Prometheus — HTTPS and authentication: web.config.file, TLS, bcrypt hashes](https://prometheus.io/docs/prometheus/latest/configuration/https/)
5. [Prometheus — Basic Auth guide](https://prometheus.io/docs/guides/basic-auth/)
6. [Prometheus — Getting Started: configuration reload](https://prometheus.io/docs/prometheus/latest/getting_started/)
7. [Prometheus — Configuring recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
10. [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — HTTP API targets, config, query](https://prometheus.io/docs/prometheus/latest/querying/api/)
12. [Prometheus — Data model, labels và series identity](https://prometheus.io/docs/concepts/data_model/)
13. [Prometheus — Naming best practices và cardinality](https://prometheus.io/docs/practices/naming/)
14. [Prometheus — Remote Write tuning and performance](https://prometheus.io/docs/practices/remote_write/)
15. [Prometheus — Security model](https://prometheus.io/docs/operating/security/)
16. [Prometheus Operator — API reference (Secret selectors, ServiceMonitor, arbitraryFSAccessThroughSMs)](https://prometheus-operator.dev/docs/api-reference/api/)
17. [Prometheus Operator — RBAC](https://prometheus-operator.dev/docs/platform/rbac/)
18. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/)
19. [Kubernetes — Secrets: security practices, volumes, env vars, update limitations](https://kubernetes.io/docs/concepts/configuration/secret/)
20. [Kubernetes — ConfigMaps: updates, environment variables, subPath](https://kubernetes.io/docs/concepts/configuration/configmap/)
21. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
22. [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/)
23. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
24. [Helm — Values Files and Template Rendering](https://helm.sh/docs/chart_template_guide/values_files/)
25. [Kubernetes — Kustomize declarative resource management](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)
26. [Secrets Store CSI Driver — Documentation](https://secrets-store-csi-driver.sigs.k8s.io/)
27. [External Secrets Operator — Documentation](https://external-secrets.io/latest/)
28. [SOPS — Encrypted file editing and GitOps workflow](https://getsops.io/)

**Ghi chú phiên bản (06/12/2026):** Prometheus configuration HTTP fields, startup flags, Operator Secret selectors/CRD behavior và Kubernetes Secret refresh semantics có thể thay đổi theo version. Không giả định raw `${ENV_VAR}` trong `prometheus.yml` được tự interpolate. Web config được docs mô tả đọc mỗi HTTP request nhưng main config và secret-backed outbound clients có reload/caching behavior riêng; kiểm thực tại environment. Các YAML, domain `example.invalid`, paths, lệnh `kubectl`, Helm và API trong bài đều là **ví dụ giảng dạy**, không chứa credentials thật và không phải thao tác đã được thực thi trên Prometheus/Kubernetes production khi soạn bài.
