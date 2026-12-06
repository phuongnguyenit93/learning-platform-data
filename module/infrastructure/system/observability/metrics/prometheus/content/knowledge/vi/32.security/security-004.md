# Thông tin xác thực cho service discovery, remote_write và remote_read

Một nhóm triển khai Prometheus để giám sát ứng dụng trong Kubernetes và đẩy dữ liệu sang kho metrics tập trung. Họ thấy target scrape chuyển thành `DOWN`, remote write backlog tăng, và khi bật `remote_read` thì truy vấn dữ liệu cũ không trả kết quả. Họ thử dùng **một API token chung** cho tất cả cấu hình vì nghĩ “Prometheus chỉ cần đăng nhập một lần”. Điều này vừa không giải quyết đúng nguyên nhân, vừa tạo rủi ro: token có thể được trao quá nhiều quyền, bị lộ qua URL/logs hoặc bị dùng nhầm cho một dịch vụ khác.

Muốn xử lý đúng phải xác định **ai gọi API nào, theo phương thức nào, dùng danh tính nào và được cấp quyền gì**. Prometheus có thể truy cập **API service discovery** để biết targets, tiếp tục gọi **endpoint metrics của từng target** để scrape, rồi **POST samples** vào remote-write receiver hoặc **đọc dữ liệu** từ remote-read service. Bốn mối quan hệ mạng này có thể sử dụng **bốn credentials và bốn cơ chế authorization riêng**.

Bài thuộc chương **Bảo mật** của module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ time-series metrics, scrape, discovery và relabeling tới PromQL, rules, TSDB, Grafana, hiệu năng và cardinality. Trọng tâm đúng đề bài là **thông tin xác thực cho service discovery, `remote_write` và `remote_read`**; phần bảo mật web UI chỉ được nhắc để phân biệt client/server role, không thay thế chủ đề.

**Quy tắc cốt lõi:** **authentication** xác định *bạn là ai*; **authorization** giới hạn *bạn được làm gì*; **TLS** bảo vệ kênh và xác nhận danh tính máy chủ (có thể thêm client certificate); **tenant/label scope** quyết định *dữ liệu nào được tiếp cận*. HTTP 200 hoặc `up=1` ở một chặng **không chứng minh** các chặng khác đã được cấp quyền đúng.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Vẽ đường đi của credentials và phân biệt **service-discovery API**, **scrape target**, **remote_write** và **remote_read**.
2. Chọn và cấu hình **Basic Auth**, **Bearer token/Authorization header**, **OAuth2 client credentials** và **TLS/mTLS** khi endpoint hỗ trợ.
3. Sử dụng `credentials_file`, `password_file`, `client_secret_file`, `ca_file`, `cert_file` và `key_file` một cách an toàn.
4. Phân quyền Kubernetes ServiceAccount/RBAC đúng theo vai trò service discovery, tránh dùng `cluster-admin` cho Prometheus.
5. Phân biệt credential của cloud discovery (ví dụ AWS IAM role) với credential ký **remote_write SigV4**.
6. Thiết kế **write-only** và **read-only** permissions riêng cho remote storage cùng tenant scope.
7. Giải thích vì sao `required_matchers`, `filter_external_labels`, relabeling và `honor_labels` **không phải rào chắn bảo mật thay cho RBAC/tenant auth**.
8. Lên kế hoạch cấp phát, mount, reload, rotation, revocation, kiểm tra access và audit credentials mà không lộ giá trị.
9. Chẩn đoán 401, 403, TLS x509 errors, timeouts, 404/405, OAuth2 failures, remote-write backlog và remote-read queries rỗng.
10. Xây runbook triển khai có kiểm chứng, phương án rollback và cảnh báo cho cả ba đường truy cập.

## 2. Bốn “khách hàng HTTP” khác nhau trong một Prometheus

```mermaid
flowchart TB
    P["Prometheus Server / Agent"] -->|"① GET/list/watch với SD identity"| SD["Service discovery API"]
    SD -->|"Trả metadata và địa chỉ targets"| P
    P -->|"② GET /metrics với scrape identity"| EX["Application/exporter"]
    EX -->|"Exposition response"| P
    P -->|"③ POST PRW với write identity"| WR["Remote-write ingest endpoint"]
    P -->|"④ POST remote-read với read identity"| RD["Remote-read query endpoint"]
    P --> TSDB["Local TSDB/WAL (Server mode)"]
```

Trong thực tế, `remote_write` lấy các samples từ luồng local WAL/queue, còn `remote_read` được gọi theo nhu cầu truy vấn và cấu hình; hai request đi tới **hai API endpoints** có thể cùng nhà cung cấp nhưng **khác quyền truy cập**.

| Chặng | HTTP caller | Nguồn xác thực | Quyền tối thiểu |
|---|---|---|---|
| ① SD | Prometheus → Kubernetes/HTTP SD/cloud API | ServiceAccount token, HTTP token/OAuth, IAM role… | **Read/list/watch** metadata cần để khám phá |
| ② Scrape | Prometheus → `/metrics` của targets | Basic/Bearer/mTLS theo job | Chỉ đọc metrics của endpoints được phép |
| ③ Remote write | Prometheus → receiver | Bearer/OAuth2/Basic/SigV4/identity provider | **Ingest/write** trong đúng workspace/tenant |
| ④ Remote read | Prometheus → read endpoint | Bearer/OAuth2/Basic/mTLS theo service | **Query/read** đúng tenant/series policy |

**Lỗi thường gặp:** token đọc Kubernetes API hợp lệ không đồng nghĩa exporter tại `https://service:9443/metrics` chấp nhận token đó. Ngược lại, bearer token đọc `/metrics` không tự có quyền liệt kê pods qua `kubernetes_sd_configs`.

### 2.1. Ngược hướng cũng cần bảo mật nhưng là bài toán khác

Prometheus có **HTTP server** phục vụ UI, `/api/v1/query`, `/metrics` và tùy flags có thể phục vụ ingest endpoints. Khi cần bảo vệ **người dùng hoặc Grafana truy cập Prometheus**, cấu hình `--web.config.file` với TLS/Basic Auth hoặc dùng reverse proxy/SSO. Cấu hình này **không tự cấp credential cho outgoing `remote_write`/`remote_read`**. Hai vai trò client và server không thể hoán đổi. Cần bảo vệ đồng thời cả hai bên nếu triển khai production.

### 2.2. “Remote” có hai chiều dữ liệu

```text
remote_write:
  local samples ──POST WriteRequest──► remote ingest

remote_read:
  PromQL query engine ──POST ReadRequest──► remote read backend
                                    ◄── ReadResponse
```

`remote_read` **không phải** remote Prometheus `/api/v1/query` và không phải Grafana datasource URL. Nó dùng **Prometheus Remote Read protocol** (trong các cấu hình/backend hỗ trợ). Đừng cấu hình `remote_read.url: https://prometheus-b/api/v1/query` vì hai endpoints không trao đổi cùng payload.

## 3. Authentication ≠ authorization ≠ transport protection

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Client là danh tính nào? | Bearer token, OAuth2 access token, mTLS client certificate |
| Authorization | Danh tính được phép làm gì? | Kubernetes `get/list/watch pods`; backend ingest-only/read-only |
| TLS server verification | Có thật đang nói chuyện với server được phép? | TLS CA, hostname/SAN và `server_name` |
| mTLS client verification | Server có xác minh client qua certificate? | `cert_file` + `key_file` và server trust store |
| Network policy | Connection được đi đến đâu? | Egress chỉ tới SD API, exporters và storage endpoints |
| Tenant isolation | Dữ liệu thuộc workspace/tenant nào? | API key gắn tenant, proxy kiểm header tenant, backend RBAC |
| Audit | Ai truy cập, bị từ chối, khi nào? | Auth logs, SD failures, remote write/read request logs |

### 3.1. Basic Auth chỉ an toàn khi có TLS

HTTP Basic Auth truyền thông tin dưới dạng **Base64 trong Authorization header**, không phải mã hóa password. Nếu HTTP không có TLS, bất cứ thành phần nào quan sát traffic trên đường đi có thể đọc lại credentials. **Không dùng Basic Auth qua plaintext HTTP trên mạng không đáng tin**.

### 3.2. Bearer token là quyền trong tay người cầm token

`Authorization: Bearer TOKEN` cung cấp quyền theo scope của token; người có token có thể mạo danh client đến khi token hết hạn/revoked. Token **không thuộc về metric label, URL query string hoặc logs**. Hãy cấp token **khác nhau theo môi trường/chức năng** và TTL ngắn khi có thể.

### 3.3. mTLS có thể thay hoặc bổ sung token

mTLS dùng client certificate/key để server xác thực caller, đồng thời TLS xác thực server. mTLS chứng minh client có private key hợp lệ, nhưng **authorization vẫn do server kiểm**: certificate hợp lệ chưa có nghĩa được đọc mọi tenant. Đánh giá certificate SAN/subject mapping, CA trust, expiry, revocation và rotation.

## 4. Các trường HTTP authentication trong Prometheus

Cấu hình HTTP client được Prometheus tái sử dụng ở nhiều phần, bao gồm scrape jobs, một số service discovery integrations, `remote_write` và `remote_read`.

| Cơ chế | YAML chính | Khi dùng |
|---|---|---|
| Basic | `basic_auth.username`, `password_file` | Endpoint dùng username/password |
| Bearer/Authorization | `authorization.type`, `credentials_file` | API token/Bearer, đôi khi loại Authorization custom |
| OAuth2 | `oauth2.client_id`, `client_secret_file`, `token_url`, `scopes` | Client tự lấy access token theo client credentials |
| TLS trust | `tls_config.ca_file`, `server_name` | Server có CA nội bộ hoặc hostname custom |
| mTLS | `tls_config.cert_file`, `key_file` | Server yêu cầu client certificate |
| Cloud IAM | `sigv4` (remote write nếu hỗ trợ), cloud SD credentials | Cloud endpoint dùng request signing/identity |

### 4.1. `basic_auth` dùng file thay password inline

```yaml
# Trích đoạn cấu hình HTTP client hợp lệ khi endpoint yêu cầu Basic.
basic_auth:
  username: prom-reader
  password_file: /etc/prometheus/secrets/discovery-basic-password
```

Không viết:

```yaml
# CHỈ LÀ ANTI-EXAMPLE: không commit secret trong YAML.
basic_auth:
  username: prom-reader
  password: super-secret-password
```

`password` và `password_file` **loại trừ nhau**; với phiên bản hỗ trợ `username_file`, `username` và `username_file` cũng loại trừ nhau. File phải được Prometheus process đọc được (không chỉ Pod yaml có mount path).

### 4.2. `authorization.credentials_file` cho Bearer

```yaml
authorization:
  type: Bearer
  credentials_file: /etc/prometheus/secrets/storage-write-token
```

File nên chứa **giá trị token thuần**, không kèm chuỗi `Bearer `. Prometheus sẽ tạo Authorization header theo `type`. Nếu bạn đưa cả `Bearer xxx` vào file, header có thể thành `Authorization: Bearer Bearer xxx` và server từ chối.

### 4.3. `oauth2`: lấy token thay vì giữ Bearer tĩnh

```yaml
oauth2:
  client_id: prometheus-sd
  client_secret_file: /etc/prometheus/secrets/sd-oauth-client-secret
  token_url: https://idp.example.internal/oauth2/token
  scopes:
    - discover.read
```

Prometheus yêu cầu token theo OAuth2 flow được version hỗ trợ rồi dùng access token cho request. **Token URL và service API URL là hai endpoints khác nhau**; client cần network/TLS trust tới **cả hai**. Nếu OAuth token cấp audience/scope sai, token request có thể thành công nhưng API trả 403.

### 4.4. Không phối trộn nhiều phương thức trên cùng một client

`basic_auth`, `authorization` và `oauth2` có các quy tắc loại trừ theo schema Prometheus hiện hành; không bật cả ba để “thử xem cái nào được”. Với `remote_write`, `sigv4`/`azuread` cũng có các ràng buộc tương tự; kiểm tra **tài liệu version chính xác** và `promtool check config`. Nếu endpoint cần hai lớp khác nhau (ví dụ proxy mTLS + backend token), đó là một thiết kế đặc biệt phải cấu hình rõ tại đúng hai vị trí.

### 4.5. Fields có thay đổi qua versions

Các bản Prometheus cũ có `bearer_token_file` hoặc ví dụ cloud-specific fields; bản mới ưu tiên `authorization.credentials_file` trong `http_config`. **Không copy một YAML mới sang binary cũ rồi coi chắc chắn hợp lệ.** Luôn chạy `prometheus --version`, `promtool --version` và validate bằng binary tương thích.

## 5. TLS client config: ba mục tiêu khác nhau

```yaml
# TLS client settings có thể nằm trong một HTTP client config.
tls_config:
  ca_file: /etc/prometheus/certs/internal-root-ca.pem
  cert_file: /etc/prometheus/certs/prometheus-client.pem
  key_file: /etc/prometheus/secrets/prometheus-client.key
  server_name: sd-api.example.internal
  min_version: TLS12
```

- `ca_file` là CA tin cậy để **xác thực chứng chỉ của server**.
- `cert_file` + `key_file` là **client credential** cho mTLS, chỉ cần nếu server yêu cầu.
- `server_name` chọn hostname để verify/SNI khi target dùng địa chỉ khác tên chứng chỉ; không sửa được chứng chỉ hết hạn hoặc sai CA.
- `min_version` và cipher/TLS policy cần được phối hợp với khả năng của server; không chọn TLS quá cũ để vượt lỗi.

**Không dùng `insecure_skip_verify: true` trong production** để “chữa” lỗi x509. Làm vậy bỏ bước xác minh danh tính server, tăng nguy cơ gửi API token hoặc metrics nhạy cảm tới endpoint giả.

### 5.1. Common name, SAN và endpoint DNS

Nếu URL `https://10.1.2.3:8443` nhưng certificate chỉ có SAN `sd-api.example.internal`, TLS verification có thể thất bại. Giải pháp là dùng DNS được certificate công nhận, cấp certificate có SAN đúng hoặc chỉ định `server_name` phù hợp khi thiết kế cho phép; **không tắt kiểm tra certificate**.

### 5.2. TLS không tự giải quyết tenant authorization

Bạn có thể kết nối TLS thành công tới receiver, nhưng nhận 403 vì write-only token hết scope, thiếu workspace header hoặc OAuth audience không đúng. Ngược lại, HTTP 200 thành công nhưng server chấp nhận token có quyền quá rộng vẫn là vấn đề bảo mật cần khắc phục.

## 6. Secret material: vì sao dùng file thay plaintext

Một secret có thể xuất hiện trong:

- Git repository/Helm values chưa mã hóa.
- Prometheus config inline và bản backup của nó.
- PodSpec environment variables và debug dumps của process.
- URL `?token=...` trong config/API logs/proxy access logs.
- Shell history nếu gọi `curl -H 'Authorization: Bearer ...'`.
- `kubectl describe`/CI logs hoặc in nhầm file trong test output.
- Kubernetes Secret objects mà RBAC cấp quyền đọc quá rộng.

**Ưu tiên** secrets manager/identity provider hoặc Secret được mount thành **file chỉ đọc** với permissions giới hạn, tránh đưa raw value vào args hoặc labels. Đừng tin rằng “Prometheus che các secret fields trong status/config” nghĩa là mọi vị trí của secret đều an toàn: chỉ **những trường được định nghĩa là secret** mới có masking thích hợp. Metadata từ service discovery và series labels không được coi là nơi chứa bí mật.

### 6.1. Đặt tên files theo quyền, không theo người

```text
/etc/prometheus/secrets/
├── sd-http-bearer-token        # discover.read
├── sd-oauth-client-secret      # discover.read
├── scrape-exporter-token       # metrics.read
├── remote-write-token          # metrics.ingest
└── remote-read-token           # metrics.query
```

Các paths chỉ minh họa **tên file**, không yêu cầu tạo 5 secrets cho mọi deployment. Chọn đúng những cơ chế endpoint thực cần. **Không tái dùng remote-write token làm remote-read token** chỉ vì receiver cùng domain.

### 6.2. Linux file permissions là một lớp phòng thủ

Ví dụ chính sách:

```text
Owner/group: service identity thực chạy Prometheus
Read access: chỉ process được cấp quyền
Writable: không cho Prometheus tự sửa secrets trong runtime
Mount: read-only, giới hạn tới Pod/container cần
Backups: có encryption và access controls
```

Trên Kubernetes, phân quyền file còn phụ thuộc `securityContext`, projected Secret volume, filesystem group và cách CSI driver mount files. **Không khuyến cáo `chmod -R 777`** khi gặp permission denied.

## 7. Bảng quyền tối thiểu cho ba tích hợp

| Integration | Identity ví dụ | Có quyền | Không nên có |
|---|---|---|---|
| Kubernetes SD | SA `prom-discovery` | `get/list/watch` Pods/Services/EndpointSlices cần thiết | `create/update/delete` Secrets/Pods, `cluster-admin` |
| HTTP SD | Token `sd-reader` | GET endpoint trả danh sách targets | Sửa/delete targets hoặc admin API |
| EC2 SD | IAM role `prom-ec2-discovery` | DescribeInstances và read metadata tối thiểu | EC2 stop/start/modify, S3 write |
| Exporter scrape | `scrape-reader` | GET `/metrics` tại những instances cho phép | Đổi cấu hình exporter/admin endpoints |
| Remote write | Token `metrics-ingestor` | POST write samples vào đúng tenant | Query/read khác tenant, xóa series |
| Remote read | Token `metrics-querier` | Read series trong đúng tenant | Ingest/write, administration |

**Mức cụ thể phụ thuộc backend.** Một sản phẩm có thể chỉ cung cấp một token chung read/write theo thiết kế; khi đó ghi rõ giới hạn, giảm network exposure, tách tenants và tránh hứa read/write isolation nếu backend không hỗ trợ. Với RBAC Kubernetes, Role/ClusterRole phải khớp **discovery role và namespace scope**.

## 8. Kubernetes service discovery: dùng ServiceAccount thay token quản trị

Khi Prometheus chạy **bên trong Kubernetes** và `kubernetes_sd_configs` không khai báo API server cụ thể, Prometheus có thể dùng Kubernetes in-cluster config: API server trong môi trường Pod, CA và ServiceAccount token được mount tại `/var/run/secrets/kubernetes.io/serviceaccount/`. Kubernetes API xác thực token rồi áp RBAC.

```mermaid
flowchart LR
    POD["Prometheus Pod\nServiceAccount: prom-discovery"] -->|"Bearer SA token + TLS"| API["Kubernetes API server"]
    API -->|"RBAC get/list/watch: Pods trong namespace shop"| RES["Pod metadata / target list"]
    POD -->|"GET /metrics theo job scrape"| APP["Application Pods"]
```

**Đây là hai quyền khác nhau:** token SA dùng để truy cập **Kubernetes API**, còn xác thực khi scrape `/metrics` thuộc config HTTP client của **scrape job**. Nếu exporter bảo vệ `/metrics` bằng mTLS/token riêng, phải cấu hình thêm cho job đó.

### 8.1. ServiceAccount chuyên dụng

```yaml
# Namespace monitoring (được tạo bởi nhóm platform).
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prom-discovery
  namespace: monitoring
automountServiceAccountToken: true
```

Một Prometheus Pod sử dụng:

```yaml
# Chỉ là trích đoạn Pod spec.
spec:
  serviceAccountName: prom-discovery
  automountServiceAccountToken: true
```

Kubernetes hiện đại thường cấp **projected, bound, short-lived ServiceAccount token** được rotate (khi dùng cơ chế TokenRequest). Tránh tạo Secret chứa SA token dài hạn hoặc copy token admin từ máy cá nhân. Nếu Pod/ServiceAccount đặt `automountServiceAccountToken: false` mà không mount projected token thay thế, in-cluster discovery có thể thất bại.

### 8.2. RBAC chỉ đọc Pods ở namespace cụ thể

Ví dụ một Prometheus chạy trong namespace `monitoring`, chỉ discover **Pods trong namespace `shop`**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prom-discover-pods
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prom-discover-pods-binding
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: prom-discovery
    namespace: monitoring
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: prom-discover-pods
```

Không cấp `secrets`, `create`, `update`, `delete` hay `*` nếu chỉ cần read pod metadata. Nếu dùng `role: endpointslice` hoặc `role: service`, phải bổ sung đúng tài nguyên và `apiGroup` tương ứng; **Role chỉ đọc pods không đủ** để khám phá EndpointSlices.

### 8.3. Prometheus config cho Kubernetes Pod SD

```yaml
scrape_configs:
  - job_name: shop-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [shop]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
```

Config trên chọn Pods có annotation scrape; nó **không xác thực exporter**. Ngoài ra, namespace/annotation là dữ liệu do người dùng được Kubernetes API cho phép sửa; nếu một actor có quyền sửa Pod annotations hoặc target address, họ có thể **điều hướng Prometheus scrape sang target khác** trong phạm vi mạng cho phép.

**Do đó:** kiểm soát quyền tạo/sửa Pods, namespaces, annotations và relabeling, kèm egress firewall/NetworkPolicy. Đừng tin mọi metadata SD là trusted secret-bearing routing input.

### 8.4. Kiểm chứng RBAC (không in token)

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop

kubectl auth can-i watch pods \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop

kubectl auth can-i get secrets \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop
```

Kỳ vọng **yes** cho list/watch pods, **no** cho get secrets với Role mẫu (trừ khi role khác đang được cấp). Lệnh `--as` chỉ hoạt động nếu người chạy có quyền **impersonate**; kết quả `Forbidden` vì thiếu quyền impersonate **không tự chứng minh SA thiếu quyền**. Thử thêm bằng integration test/in-cluster status với quyền phù hợp.

### 8.5. RBAC chỉ một namespace khác quyền toàn cluster

Nếu Prometheus phải discover Pods trong **tất cả namespaces**, cần RoleBindings phù hợp nhiều namespaces hoặc ClusterRole/ClusterRoleBinding; điều đó mở rộng dữ liệu metadata có thể đọc. Chọn namespace allowlist nếu đáp ứng yêu cầu nghiệp vụ. Với `endpointslice`, cần `discovery.k8s.io` và `endpointslices`; với `nodes`, cần cluster-scoped quyền tương ứng.

## 9. Kubernetes API 401/403 không phải exporter `up=0`

Trong hoạt động thường:

1. Prometheus SD watcher gửi request tới Kubernetes API.
2. API xác thực token SA.
3. RBAC chấp nhận hoặc từ chối list/watch.
4. Prometheus nhận targets và tiến hành scrape từng exporter.

Nếu token thiếu/hết hạn, API có thể trả **401 Unauthorized**; nếu SA được nhận dạng nhưng RBAC từ chối, thường **403 Forbidden**. Target list có thể bị thiếu hoặc không cập nhật. `up==0` **không bảo đảm** sẽ xuất hiện cho mọi target khi SD không còn trả nó; một số series có thể biến khỏi discovery/stale.

### 9.1. Chẩn đoán theo thứ tự

```text
Kubernetes SD không có targets mới
  ↓
Kiểm tra status/logs Service Discovery (không in token)
  ↓
Kiểm tra Pod dùng SA nào, projected volume có mount?
  ↓
Kiểm tra CA/API server DNS/network
  ↓
401? -> token/issuer/audience/expiry
403? -> RBAC verbs/resources/namespaces
  ↓
Nếu targets có, kiểm tra relabeling / scrape auth riêng
```

Kubernetes watcher lỗi do RBAC nhưng scrape các targets **đã được biết trước** vẫn có thể trông bình thường một lúc tùy lifecycle. Do đó cần monitor cả **SD refresh/watch errors và expected target inventory**, không chỉ `up`.

## 10. HTTP service discovery: xác thực ngay tại `http_sd_configs`

Prometheus hỗ trợ HTTP SD: định kỳ GET một endpoint trả JSON danh sách targets. Không dùng token của HTTP SD làm credential cho chính targets nếu không có lý do rõ ràng.

```yaml
scrape_configs:
  - job_name: inventory-node-exporters
    http_sd_configs:
      - url: https://sd-api.example.internal/prometheus/targets
        refresh_interval: 1m
        authorization:
          type: Bearer
          credentials_file: /etc/prometheus/secrets/sd-http-bearer-token
        tls_config:
          ca_file: /etc/prometheus/certs/sd-root-ca.pem
          server_name: sd-api.example.internal

    # Đây là thông số HTTP của các exporter targets, KHÔNG phải HTTP SD API.
    scheme: https
    metrics_path: /metrics
    tls_config:
      ca_file: /etc/prometheus/certs/exporter-root-ca.pem
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/scrape-exporter-token
```

**Hai blocks `authorization` có hai tác dụng khác nhau:**

- Bên trong `http_sd_configs`, token đọc **danh sách targets**.
- Ở cấp `scrape_configs`, token đọc **`/metrics` từ mỗi target**.

Endpoint SD có thể trả JSON:

```json
[
  {
    "targets": ["node-a.example.internal:9100", "node-b.example.internal:9100"],
    "labels": { "environment": "production", "service": "nodes" }
  }
]
```

Đây là JSON hợp lệ về format HTTP SD. **Không nhúng token vào JSON/labels** và không dùng URL có `?api_key=...`. HTTP SD GET cần HTTP 200, response `Content-Type: application/json` và cấu trúc JSON đúng; auth thành công nhưng schema sai vẫn làm SD không cập nhật targets.

### 10.1. OAuth2 cho HTTP SD

Nếu SD API dùng OAuth2 client credentials:

```yaml
http_sd_configs:
  - url: https://inventory.example.internal/api/prometheus
    refresh_interval: 1m
    oauth2:
      client_id: prom-inventory-reader
      client_secret_file: /etc/prometheus/secrets/sd-oauth-client-secret
      token_url: https://idp.example.internal/oauth2/token
      scopes: [inventory.read]
    tls_config:
      ca_file: /etc/prometheus/certs/inventory-root-ca.pem
```

Đây chỉ là snippet của `scrape_config`; `oauth2` ở mức **HTTP SD** không biến exporter scrape thành OAuth client. Khi token request bị lỗi, kiểm tra HTTPS tới IdP, client secret, scopes/audience và clock skew trước khi đổi relabeling.

### 10.2. File-based SD không sử dụng HTTP credentials

`file_sd_configs` đọc targets từ files local, không tự phát HTTP request. Vì vậy không đặt `authorization` bên trong `file_sd_configs` để “bảo vệ file”; dùng filesystem ownership/permissions và kiểm soát thành phần ghi file. Nếu file target list có thể bị sửa bởi actor không tin cậy, họ có thể hướng Prometheus tới endpoints khác; xem đây là **nguồn điều khiển scrape**, không chỉ dữ liệu vô hại.

## 11. Cloud service discovery: identity theo API từng nhà cung cấp

Không có một token chung cho mọi `*_sd_configs`:

| SD backend | Cơ chế điển hình | Điều cần cấp quyền |
|---|---|---|
| AWS EC2 SD | IAM instance role, IRSA/workload identity, profile/SDK credential chain | `ec2:DescribeInstances` và read metadata/regions cần thiết |
| Kubernetes SD | ServiceAccount token + API RBAC | `get/list/watch` resources đúng role |
| HTTP SD | Basic, Bearer, OAuth2, mTLS | GET read-only discovery endpoint |
| Consul/Nomad SD | API token/ACL theo integration | Read services/targets trong scope |
| File SD | Permission local file/volume | Read target list, không sửa file |
| DNS SD | DNS resolver/network trust | Không có API bearer credential mặc định cho DNS lookup |

### 11.1. IAM role thay static access keys trong EC2 discovery

```yaml
scrape_configs:
  - job_name: aws-ec2-exporters
    ec2_sd_configs:
      - region: eu-west-1
        port: 9100
        filters:
          - name: tag:PrometheusScrape
            values: ["true"]
    relabel_configs:
      - source_labels: [__meta_ec2_private_ip]
        action: replace
        target_label: instance_ip
```

Với AWS role/identity được cung cấp cho process, `ec2_sd_configs` có thể dùng AWS credential chain mà không ghi access key vào YAML. Một filter giới hạn EC2 metadata **không thay IAM permissions**. Tách IAM role cho SD `DescribeInstances` với **SigV4 signer của remote_write** nếu tổ chức có tách quyền; cùng một role có thể được dùng khi architecture buộc, nhưng phải hiểu blast radius.

### 11.2. Không sao chép cloud API token vào label

Prometheus **không xem service discovery metadata là bí mật**; có thể xuất hiện qua status API, targets UI và logging. Không dùng discovery tag `api_key` hoặc custom label để “đính kèm token” cho exporter. Token phải được cấp qua fields `authorization/basic_auth/oauth2` hoặc credential provider chuyên dụng, không thông qua `relabel_configs` dựng thành nhãn.

## 12. Remote write: quyền **ghi samples** và quota của receiver

`remote_write` gửi samples từ Prometheus tới remote backend; cấu hình **outbound client authentication** phải ở **mỗi remote write destination**.

```yaml
global:
  external_labels:
    cluster: prod-eu-1
    replica: a

remote_write:
  - name: central-metrics
    url: https://metrics-write.example.internal/api/v1/write
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem
      server_name: metrics-write.example.internal
    queue_config:
      capacity: 10000
      max_shards: 10
```

**Mục tiêu quyền:** token chỉ được ingest/append metrics vào workspace/tenant **prod-eu-1**, không có quyền delete hoặc query toàn bộ histories. `queue_config` là thiết kế buffering/throttling, **không phải kiểm soát quyền truy cập**.

### 12.1. Remote Write receiver là POST, không phải `/api/v1/query`

```text
Prometheus sender
  -> HTTP POST Remote Write protobuf + compression
  -> remote backend write endpoint
  -> nhận samples, validate tenant, rate limit/quota, trả status
```

Backend URL/path tùy sản phẩm (ví dụ `/api/v1/write`, `/api/v1/push` hoặc endpoint vendor riêng). Không copy path Prometheus receiver sang Mimir/Cortex/Thanos Receive/managed service mà không xem docs. Token HTTP 200 ở endpoint `/api/v1/query` không chứng minh có thể write samples.

### 12.2. Bearer auth không phải SigV4

Remote backend có thể yêu cầu **AWS SigV4**, không chấp nhận Bearer static token. Khi đó phải cấu hình `sigv4` **thay** `authorization`, không đồng thời:

```yaml
# Ví dụ cho remote-write backend dùng AWS SigV4/APS,
# địa chỉ và IAM permissions phụ thuộc account/workspace thật.
remote_write:
  - name: aws-aps
    url: https://aps-workspaces.eu-west-1.amazonaws.com/workspaces/ws-EXAMPLE/api/v1/remote_write
    sigv4:
      region: eu-west-1
      service_name: aps
```

**Không đưa AWS access key/secret key trực tiếp vào YAML.** Ưu tiên IAM role/workload identity/temporary credentials do AWS SDK chain cung cấp. IAM policy cho Managed Service for Prometheus cần quyền write tương ứng (ví dụ `aps:RemoteWrite`) và resource workspace đúng scope; quyền EC2 Describe cho SD **không tự cấp** quyền này.

### 12.3. Multiple write endpoints cần credentials riêng

```yaml
remote_write:
  - name: tenant-a
    url: https://rw-a.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/tenant-a-write-token

  - name: tenant-b
    url: https://rw-b.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/tenant-b-write-token
```

**Không để một token của tenant A dùng được ở tenant B** nếu backend hỗ trợ isolation. Nếu proxy yêu cầu tenant header như `X-Scope-OrgID`, header **không tự là authentication**: chỉ server/proxy mới quyết định có tin header do client gửi hay không. Không thể có bảo mật tenant chỉ bằng cách đặt một header tự chọn trong YAML mà không có authz kiểm chứng phía receiver.

## 13. Remote write với OAuth2 client credentials

Nếu central receiver chỉ chấp nhận OAuth2 access token, cấu hình cho **đúng destination**:

```yaml
remote_write:
  - name: metrics-production
    url: https://ingest.example.internal/prometheus/write
    oauth2:
      client_id: prom-writer-prod
      client_secret_file: /etc/prometheus/secrets/remote-write-oauth-secret
      token_url: https://idp.example.internal/oauth2/token
      scopes: [metrics.write]
    tls_config:
      ca_file: /etc/prometheus/certs/central-root-ca.pem
```

Trong flow này có **ít nhất hai HTTP destinations**: IdP cấp token và receiver nhận samples. Phải xét:

1. Client có mở mạng tới **`token_url` và `url`** không?
2. IdP có công nhận `client_id`/secret còn hạn không?
3. Access token có **audience, scope, tenant** mà backend cho phép không?
4. Server TLS cert/hostname tại cả hai endpoint hợp lệ không?
5. Token refresh có xảy ra đúng hạn không và có warning khi lỗi không?

**Không trộn `oauth2` với `authorization` trên cùng remote write config.** Một token request HTTP 200 không chứng minh backend ingest chấp nhận token đó; cần kiểm tra queue metrics và sample readback ở backend.

### 13.1. OAuth client secret không phải token cuối cùng

`client_secret_file` lưu **client credential** để xin token; `authorization.credentials_file` lưu **giá trị credentials trực tiếp** gắn vào HTTP Authorization header. Đây là **hai mô hình quản lý khác nhau**. Không trỏ cả hai cùng một file rồi hy vọng ứng dụng tự nhận biết nội dung.

### 13.2. HTTP redirect khi gửi kèm auth

Nếu `remote_write.url` hoặc `http_sd_configs.url` trả redirect sang domain khác, cần kiểm tra proxy chính sách forward Authorization header, TLS/SNI và backend identity. Với endpoints mang credentials, ưu tiên **URL cuối cùng** và có thể đặt `follow_redirects: false` để phát hiện thay đổi routing ngoài ý định:

```yaml
remote_write:
  - name: strict-ingest
    url: https://ingest.example.internal/api/v1/write
    follow_redirects: false
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

Không xem redirect là “thành công auth” chỉ vì trả HTTP 302. Cần **bằng chứng đã ingest samples** ở đích cuối. Một số hệ thật sự cần redirect; khi đó phải thiết kế trust boundary thay vì chặn máy móc.

## 14. Remote read: quyền **truy vấn dữ liệu**, không phải quyền scrape

`remote_read` cho Prometheus Server lấy samples từ remote storage theo những queries/intervals mà query engine yêu cầu. Nó không tự chạy một `GET /metrics`, không dùng bearer token của `scrape_configs` và **không dùng query URL `/api/v1/query`**.

```yaml
remote_read:
  - name: historical-store
    url: https://metrics-read.example.internal/api/v1/read
    remote_timeout: 1m
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-read-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem
      server_name: metrics-read.example.internal
    read_recent: false
```

**Quyền token:** đọc metric series phục vụ người dùng hợp lệ trong tenant cụ thể; **không** cấp ingest/delete/admin nếu không cần. Nếu tổ chức dùng Grafana kết nối Prometheus này, người truy vấn được phép query Prometheus có thể **gián tiếp kích hoạt remote_read**. Do đó token remote read mạnh và Prometheus HTTP query endpoint có thể mở rộng blast radius đáng kể.

### 14.1. `read_recent` và `remote_timeout` không phải authorization

- `read_recent: false` mặc định hạn chế remote reads vào phạm vi gần đây mà local TSDB được giả định còn đủ dữ liệu; nó là **quyết định routing/query coverage**.
- `remote_timeout: 1m` giới hạn thời gian request, không giới hạn quyền đọc.
- `filter_external_labels` và `required_matchers` điều chỉnh cách chọn query để đưa vào remote backend, **không thay backend authorization**.

Không xem việc đặt `read_recent: false` là một “rào chắn dữ liệu nhạy cảm”, vì người dùng vẫn có thể query các time ranges được route remote.

### 14.2. `required_matchers` không thay RBAC hoặc tenant isolation

```yaml
remote_read:
  - url: https://metrics-read.example.internal/api/v1/read
    required_matchers:
      environment: production
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-read-prod-token
```

`required_matchers` làm Prometheus chỉ chọn route tới remote read endpoint khi selector đáp ứng matchers yêu cầu, theo semantics cấu hình. Nó **không** làm backend từ chối người dùng cố truy vấn khác tenant qua một endpoint khác. Quyền **đọc đúng tenant** phải được xác thực và thực thi **phía receiver/proxy**. Tương tự, `filter_external_labels` không phải tenant ACL.

### 14.3. Remote read có thể cho phép query đắt và rộng

Prometheus Security Model cảnh báo dữ liệu query từ remote read có thể khiến remote backend chạy những truy vấn phức tạp, kể cả khi backend kết nối đến database khác. Nếu nhiều người dùng Grafana/PromQL có quyền query vào một Prometheus mà remote read token được cấp quyền quá lớn, họ có thể đọc nhiều dữ liệu hoặc tạo load lớn.

**Biện pháp:** bảo vệ Prometheus query API với authentication/authorization thích hợp (thường reverse proxy/tenant isolation), cấp remote read token tối thiểu, giới hạn backend query concurrency/timeouts, áp quotas và audit. Dashboard permission của Grafana **không mặc nhiên là data source permission**.

### 14.4. Remote read receiver phải hỗ trợ đúng protocol

```text
Prometheus remote_read:
  -> Remote Read request/response protobuf protocol
  -> backend có tính năng Remote Read

Không tương đương:
  -> GET /api/v1/query_range?query=...
```

HTTP 404/405 có thể do URL không phải endpoint Remote Read, không nhất thiết sai token. Một endpoint REST queries trả 200 khi GET không bảo đảm sẽ trả Remote Read response protobuf cho POST.

## 15. Remote write và remote read dùng endpoint cùng domain nhưng khác token

Ví dụ:

```yaml
remote_write:
  - name: central-writes
    url: https://metrics.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/central-write-only-token

remote_read:
  - name: central-history
    url: https://metrics.example.internal/api/v1/read
    authorization:
      credentials_file: /etc/prometheus/secrets/central-read-only-token
```

**Đây là mô hình authorization mong muốn** nếu backend hỗ trợ write-only/read-only credentials. Cùng hostname không có nghĩa endpoints dùng cùng ACL. Cần xác nhận cả hai hoạt động trên **đúng tenant**, cùng source labels và timestamps mong đợi.

### 15.1. HA replicas cần quyền và identity rõ

Hai Prometheus HA replicas có thể cùng remote write vào backend; nếu backend có HA dedup/tracker, hai luồng thường phải mang `cluster` giống nhau, `replica` khác nhau. Dù dùng **cùng write tenant**, vẫn phải kiểm tra mỗi process dùng đúng identity và secret scope. Một API token có thể dành riêng cho một **team/tenant**; không dùng token ghi của cluster A cho cluster B trừ khi policy cho phép.

**Cảnh báo:** `write_relabel_configs` để drop samples/labels nhằm giảm dữ liệu là một phép **biến đổi dữ liệu**, không phải tường lửa authorization. Nếu backend chỉ xác thực token nhưng không kiểm soát tenant và labels, một actor có thể vẫn giả nhãn tenant trong payload; receiver phải cưỡng chế isolation riêng.

### 15.2. Read permission khác write permission trong IAM

Một cloud service có thể có:

```text
Role A: discovery reader   -> Describe/List targets
Role B: ingest writer      -> Push/RemoteWrite metrics
Role C: query reader       -> Query/RemoteRead metrics
```

Đây là **ba vai trò logic**. Tên IAM action, endpoint path và khả năng `remote_read` của từng cloud provider khác nhau; không mặc định nhà cung cấp có đúng ba roles/capabilities. Phải xác minh product API, tenant model, service principal/workload identity và cloud audit logs.

## 16. OAuth2, API keys và mTLS: chọn theo trust boundary

| Cơ chế | Ưu điểm | Giới hạn/quy trình bắt buộc |
|---|---|---|
| Static Bearer token trong Secret file | Đơn giản, được nhiều backend hỗ trợ | Rotation/revocation/TTL, tránh dùng chung |
| Basic Auth qua HTTPS | Tương thích nhiều hệ legacy | Password lâu hạn, hạn chế read/write ACL |
| OAuth2 client credentials | Access token có TTL/scope, rotation IdP | IdP token_url availability, client secret/audience |
| mTLS client certificate | Xác thực cả hai chiều, private key không gửi đi | CA/SAN/expiry/renewal, server mapping ACL |
| AWS SigV4 với workload role | Tránh khóa AWS tĩnh, signed requests | IAM role/policy/region/service/clock skew |
| Cloud workload identity | Cấp credentials tạm theo workload | OIDC audience/trust policy, provider-specific integration |

**Ưu tiên identity ngắn hạn và quyền nhỏ** khi nền tảng hỗ trợ. Không coi mTLS là thay thế tenant authorization, không coi OAuth2 là chữa thiếu network policy, và không coi Signed AWS request bảo đảm receiver chấp nhận mọi resource/tenant.

### 16.1. Khi nào không thể dùng token chung?

Nếu service discovery dùng OAuth2 token có scope `targets.read` còn metrics backend dùng scope `samples.write` và `samples.read`, một token không thể có ba scopes một cách an toàn mà không mở rộng blast radius. Đặt ba client identities hoặc ít nhất ba access tokens với đúng scope và audit riêng.

### 16.2. Nguyên tắc default deny

Với SD/control plane, chỉ cho đọc loại object và namespace cần thiết; với exporters, chỉ cho GET `/metrics` tới địa chỉ đã cho; với remote backend, cấp đúng ingest/query APIs và tenant. **Chặn outbound traffic** tới endpoints không được duyệt, không chỉ dựa vào auth header.

## 17. Secret lifecycle: cấp phát → lưu → mount → xoay → thu hồi

```mermaid
flowchart LR
    ISSUE["Provision identity + least privilege"] --> STORE["Secret manager / encrypted secret"]
    STORE --> MOUNT["Read-only file projection"]
    MOUNT --> USE["Prometheus HTTP client"]
    USE --> ROT["Rotate with overlap/verification"]
    ROT --> REVOKE["Revoke old credential + audit"]
```

Mỗi credential nên có:

| Trường vận hành | Ví dụ |
|---|---|
| Owner | Platform Observability |
| Scope | `remote_write` production tenant A |
| Secret location | Secret manager path/Secret reference, không lưu value |
| Storage policy | Mount read-only, access chỉ Prometheus |
| TTL/expiry | Theo chính sách issuer, có cảnh báo trước hạn |
| Rotation trigger | Lịch định kỳ, nhân viên rời quyền, nghi ngờ lộ |
| Verification | Target discovery, writer queue, reader query, tenant scope |
| Revocation | Thu hồi credential cũ sau khi xác minh mới |
| Audit | Lỗi auth, truy cập từ nguồn bất thường, thay đổi policy |

### 17.1. Vì sao “đổi Secret là xong” chưa chắc đúng?

Kubernetes Secret mounted volume có thể được cập nhật sau một khoảng trễ. Nhưng client có thể **cache token/HTTP transport**, file path có thể được mount bằng **`subPath`** khiến rotation không tự phản ánh, hoặc Prometheus chỉ đọc một số cấu hình khi **reload**. Vì vậy:

1. Bảo đảm Secret projection cập nhật tới Pod/container.
2. Xác minh **file tồn tại và readable** từ process identity, nhưng không dump nội dung.
3. Xác định hành vi reread/reload của **Prometheus version/field cụ thể**.
4. Làm **controlled reload/rolling restart** nếu cần, có fallback.
5. Chỉ revoke old token khi request thực tế đã chuyển sang credential mới.

Không hứa tất cả `*_file` được đọc lại tức thì trong mọi phiên bản; kiểm tra docs và test rotation staging.

### 17.2. Atomic rotation, không tạo khoảng token rỗng

Nếu cập nhật secret file bằng thao tác **truncate → write**, một request có thể đọc trúng file tạm rỗng. Dùng secret manager/CSI/projected volume hoặc atomic replacement được hỗ trợ; cấp credential mới song song ngắn hạn, xác minh rồi thu hồi credential cũ. Tránh restart **tất cả HA replicas đồng thời** khi thay token.

### 17.3. Secret leak là một sự cố, không chỉ config typo

Nếu phát hiện token đã vào Git/CI logs/Prometheus label:

1. Xác định credential, scopes và endpoints có thể bị truy cập.
2. Thu hồi/rotate token ngay theo quy trình security incident.
3. Loại secret khỏi source/log/labels; lưu ý xóa commit cuối chưa xóa lịch sử.
4. Kiểm tra audit và khả năng truy cập trái phép.
5. Tạo credentials mới với scope nhỏ hơn, theo dõi sau rotation.

Không in lại token trong postmortem, diff, ticket hoặc dashboard screenshot.

## 18. Đừng để credentials đi qua relabeling, metadata hay metrics

Các đối tượng sau **không phải secret store**:

- `__meta_*` và service discovery metadata.
- `relabel_configs.target_label` và `metric_relabel_configs`.
- Prometheus metric labels, `external_labels` và recording rule labels.
- `http_sd_configs.url` hoặc `remote_write.url` với query parameter chứa API key.
- `scrape_configs.params` chứa bearer token.
- `headers` dạng plaintext khi có phương thức secret-aware thay thế.

Prometheus Security Model xem metadata dịch vụ và metrics là dữ liệu mà người được phép đọc Prometheus có thể thấy. Nếu gắn `Authorization` token vào label, mọi client đọc metrics sẽ có thể tiếp cận nó. Nếu cần HTTP header, dùng fields auth chuyên dụng hoặc secret-file reference; hạn chế khả năng sửa service-discovery metadata và routes.

### 18.1. Egress và SSRF từ service discovery

Một hệ discovery không đáng tin có thể cung cấp targets do attacker kiểm soát. Nếu job `scrape_configs` có `authorization.credentials_file` và Prometheus được phép scrape target tùy ý, client có nguy cơ gửi credentials của exporter đến host attacker khi scrape. Do đó:

- Không cho actors không tin cậy tùy ý viết SD targets/relabeling rules.
- Pin được phép các domain/ports/network ranges khi có thể; dùng firewall/NetworkPolicy.
- Tách jobs theo trust domain, cấp **token khác nhau** cho từng group.
- Không đặt một cluster-wide bearer token vào job có target discovery từ nhiều tenants.
- Đánh giá `follow_redirects`; tránh credential forwarding ngoài boundary tin cậy.

### 18.2. `honor_labels` không phải authentication

`honor_labels: true` cho phép label từ exporter ghi đè một số nhãn do scrape target cung cấp khi trùng. Với exporters không đáng tin, điều này có thể làm một target **giả mạo labels của target khác**, gây nhầm alert/routing. Bảo vệ bằng cấu hình job/relabel, quyền thay đổi exporters và query policy; **không** coi `honor_labels` là ACL.

## 19. Kubernetes Secret mount: một cách triển khai mẫu

Một cấu hình production thường mount secret files riêng, không chèn value vào YAML Prometheus:

```yaml
# Trích đoạn Pod spec minh họa; tên Secret và container cần có thật.
spec:
  serviceAccountName: prom-discovery
  securityContext:
    runAsNonRoot: true
  containers:
    - name: prometheus
      image: prom/prometheus:v3.0.0
      volumeMounts:
        - name: remote-write-secret
          mountPath: /etc/prometheus/secrets
          readOnly: true
  volumes:
    - name: remote-write-secret
      secret:
        secretName: prom-remote-write-auth
        defaultMode: 0400
        items:
          - key: token
            path: remote-write-token
```

**Ví dụ minh họa, chưa phải manifest chạy đầy đủ:** image/version phải được lựa chọn theo hệ thật; config volume, TSDB volume, ports, service selectors và scheduling còn thiếu. Nếu container chạy với UID khác owner của file `0400`, nó có thể **không đọc được secret**. Kiểm tra UID/GID thực, projected secret ownership và `fsGroup`/modes theo Kubernetes security policy; thay đổi **quyền tối thiểu phù hợp** thay vì mở `0777`.

### 19.1. Vì sao tránh `subPath` cho secret cần rotation?

Kubernetes Secret volume projection có cơ chế cập nhật mounted content theo chu kỳ/khi controller thay đổi. Nhưng khi mount **một secret file bằng `subPath`**, Pod thường **không nhận cập nhật tự động** qua đường subPath đó. Vì thế, nếu dùng dynamic token rotation, ưu tiên mount **toàn bộ secret volume** hoặc CSI driver hỗ trợ và kiểm tra behavior version/driver, kết hợp reload nếu Prometheus cần.

### 19.2. Tên Secret không phải chính giá trị token

Kubernetes Secret object được base64-encoded, **không phải encrypted chỉ vì là Secret**. Quyền đọc Kubernetes Secret theo RBAC, etcd encryption at rest, namespace isolation, secrets manager integration và audit log cần được triển khai riêng. Không xem việc “file nằm trong Pod” là bằng chứng đã an toàn.

### 19.3. Không để PodSpec vô tình đưa secrets vào args

Không đặt:

```text
--config.file=/etc/prometheus/prometheus.yml?token=abc...
--remote-write-token=some-long-secret
```

Đây là pseudo-args **không phải flags hợp lệ**, dùng để minh họa vấn đề đưa credentials vào command line. Process command lines, deployment specs và debug dumps có thể bị xem bởi những principal không nên đọc secrets.

## 20. Cấu hình tổng hợp an toàn theo vai trò

Đây là ví dụ mô hình đầy đủ dùng **các credential files tách biệt** cho ba mối quan hệ chính. Các DNS names và certs chỉ là placeholders, phải có services thật thì mới chạy:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    environment: production
    cluster: prod-eu-1

scrape_configs:
  - job_name: external-nodes
    metrics_path: /metrics
    scheme: https
    http_sd_configs:
      - url: https://inventory.example.internal/prometheus/targets
        refresh_interval: 1m
        authorization:
          credentials_file: /etc/prometheus/secrets/sd-http-bearer-token
        tls_config:
          ca_file: /etc/prometheus/certs/inventory-root-ca.pem

    # Credential thuộc về exporter scrape, không phải inventory API.
    authorization:
      credentials_file: /etc/prometheus/secrets/scrape-exporter-token
    tls_config:
      ca_file: /etc/prometheus/certs/exporter-root-ca.pem

remote_write:
  - name: cluster-ingest
    url: https://metrics-write.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem

remote_read:
  - name: cluster-history
    url: https://metrics-read.example.internal/api/v1/read
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-read-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem
```

### 20.1. Vì sao có bốn secret files dù đề bài có ba mục?

`http_sd_configs` gọi một API để lấy danh sách target, **sau đó** scrape job gọi exporters. Vì vậy **service discovery** và **scrape authentication** thường là hai trust boundaries. Hai mục remote storage khác nữa: write và read. Đây là sơ đồ tham khảo, không bắt buộc dùng bốn token nếu một endpoint không yêu cầu auth hoặc dùng mTLS/workload identity thay thế.

### 20.2. Chỉ sử dụng secret thực qua trusted manager

Mẫu trên **không** chứa password/token thật. Khi đưa vào production, secret files cần được provision bằng cơ chế quản trị của tổ chức, mount vào đúng container, hạn chế người đọc, rotation và revoke. Không đưa secret vào config snippet để làm test cho nhanh.

## 21. Validation: cú pháp, quyền file và kết nối là ba bước khác nhau

```bash
prometheus --version
promtool --version
promtool check config /etc/prometheus/prometheus.yml
```

**Validation config PASS** chỉ cho biết syntax/schema và một số kiểm tra static được chấp nhận theo phiên bản tool. Nó **không** chứng minh:

- ServiceAccount token vẫn còn hạn.
- Kubernetes API hoặc HTTP SD server chấp nhận token.
- CA certificate được trust bởi API server/remote backend.
- IAM role có quyền `aps:RemoteWrite`.
- Remote-write backend đã lưu sample thực.
- Remote-read endpoint trả đúng tenant/cửa sổ dữ liệu.

### 21.1. Đọc trạng thái config an toàn

```bash
# Gọi trong môi trường quản trị được cấp quyền.
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/status/config
```

Prometheus dự định che những fields được schema đánh dấu là secret, nhưng có thể hiển thị **non-secret metadata, URLs, hostnames, file paths và labels**. Không gửi nguyên response vào chat, ticket, CI log hay repo nếu chứa thông tin hạ tầng nhạy cảm. **Không đặt token vào URL/query string** vì URL không được xem là secret field.

### 21.2. Lỗi config không đồng nghĩa request 401

`promtool` báo “field not found” có thể do dùng schema khác phiên bản, chứ **không phải** token bị từ chối. Ngược lại, `promtool check config` PASS nhưng API trả 403 có thể do IAM/RBAC policy; không chỉnh parser YAML để chữa thiếu quyền.

### 21.3. Validation của secret file không được in secret

Khi kiểm tra file mount:

```bash
# Chỉ kiểm tra tồn tại/quyền đọc, không in nội dung.
test -r /etc/prometheus/secrets/remote-write-token
```

Khi chạy shell bằng user khác, `test -r` chỉ xác nhận quyền đọc **của user đó**, không khẳng định Prometheus service identity đọc được. Không dùng `cat`/`head` lên file rồi lưu stdout trong logs; nếu cần debug, chạy kiểm tra từ chính container/user của Prometheus nhưng **chỉ kiểm tra boolean** và permissions metadata.

## 22. TLS troubleshooting không làm lộ token

| Lỗi mẫu | Ý nghĩa thường gặp | Kiểm tra an toàn |
|---|---|---|
| `x509: certificate signed by unknown authority` | CA bundle không tin chain server | `ca_file`, issuer/intermediate, mount trust |
| `x509: certificate is valid for ..., not ...` | Hostname/SAN sai | URL DNS và `server_name` |
| `certificate has expired or is not yet valid` | Thời gian hoặc certificate expired | Cert validity, UTC clock, rotation |
| `remote error: tls: bad certificate` | Server từ chối client cert | Client `cert_file`/`key_file`, CA trust server |
| `tls: handshake failure` | TLS version/ciphers/client policy không khớp | Server/client logs và TLS config |
| TCP timeout/connection refused | Không tới endpoint hoặc listener down | DNS/NetworkPolicy/Service/port |
| 401 sau TLS OK | Authentication thiếu/sai/expired | Token/IdP/Authorization type |
| 403 sau TLS OK | Identity có nhưng scope/tenant/RBAC sai | ACL/RBAC/workspace, audit |

### 22.1. Tách TLS check khỏi credential check

Một lệnh kiểm tra **TLS connection** mà không gửi Authorization header:

```bash
# Trong lab với OpenSSL và CA đã được cấp phát hợp lệ.
openssl s_client \
  -connect metrics-write.example.internal:443 \
  -servername metrics-write.example.internal \
  -CAfile /etc/prometheus/certs/remote-storage-root-ca.pem \
  -verify_return_error
```

Đây **không** phải kiểm tra remote-write protocol/authorization. Một TLS handshake PASS chỉ chứng minh **transport identity/trust** tại thời điểm test; ứng dụng vẫn có thể trả HTTP 401/403 hoặc không hỗ trợ Remote Write. Lệnh in certificate metadata; không nhập token.

### 22.2. Vì sao không dùng `-k` hoặc `insecure_skip_verify`?

`curl -k`/`tls_config.insecure_skip_verify: true` bỏ certificate verification. Trong môi trường có bearer token, điều này có thể dẫn đến gửi token tới một server giả mạo. Không dùng làm giải pháp cuối cùng cho CA mismatch. Nếu cần đánh giá lỗi trong **lab cô lập**, ghi rõ rủi ro và sau đó khôi phục trust chain đúng.

## 23. HTTP 401, 403, 404, 429 và 5xx: không cùng một loại lỗi

| HTTP status | Khả năng nguyên nhân | Cách xử lý |
|---|---|---|
| 200/2xx | Endpoint chấp nhận request ở tầng HTTP | Kiểm tra payload/samples/tenant và query readback |
| 301/302/307/308 | Redirect/rewrite endpoint | Kiểm tra URL cuối, Authorization forwarding, TLS |
| 400 | Body/scope/header/schema sai | Lấy error class đã được redacted; xem protocol |
| 401 | Không có hoặc sai/expired credential | Kiểm token type, TTL, audience, mounted secret |
| 403 | Authenticated nhưng bị từ chối quyền | Kiểm RBAC/IAM/scope/tenant policy |
| 404 | Path/route sai hoặc backend cố che resource | Kiểm endpoint chính xác, ingress rewrite |
| 405 | HTTP method không đúng | Phân biệt GET SD/scrape với POST remote protocol |
| 413 | Payload quá lớn | Cấu hình batch/receiver limits, không phải tăng quyền |
| 415 | Content-Type/encoding không hỗ trợ | PRW protobuf/Snappy vs JSON/OTLP |
| 429 | Quota/rate limit | Xem backend capacity/tenant throttling, retry policy |
| 5xx | Backend/proxy đang lỗi hoặc overload | Observe retries, queue lag, capacity/availability |

**Không tăng retries hoặc queue vô hạn để chữa 401/403**, vì token/permission sai không tự trở nên hợp lệ theo thời gian. Phân loại **permanent** so với **temporary errors** dựa trên backend/Prometheus version và thông báo thật, rồi sửa nguyên nhân.

### 23.1. 401 ở HTTP SD vs 401 ở remote write

```text
HTTP SD API 401
  -> Prometheus không có danh sách targets mới đáng tin.

Remote write 401
  -> Prometheus vẫn có thể scrape và lưu local samples,
     nhưng sender không upload được lên backend.

Remote read 401
  -> Query bị ảnh hưởng khi cần remote historical samples;
     local scrape/TSDB không nhất thiết hỏng.
```

Đây là ba failure modes khác nhau, phải có dashboard/alert khác nhau.

### 23.2. 403 không có nghĩa chỉ “thiếu token”

Nếu Kubernetes API trả 403, hãy xem verb `list/watch`, `pods/services/endpointslices` và namespace scope. Nếu AWS SigV4 remote write trả 403, xem IAM permission/workspace ARN, AWS region/signing service và STS identity. Nếu remote read trả 403, xem token có quyền query hay không và có sai tenant header không.

### 23.3. Clock skew làm OAuth/IAM khó chẩn đoán

Access token JWT và signed cloud requests thường phụ thuộc thời gian. Đồng hồ process/node lệch đáng kể có thể gây token “not yet valid”, expired hoặc signature mismatch. Kiểm tra NTP/UTC/timezone và logs, không bypass timestamp validation ở server.

## 24. Metrics để giám sát auth cho service discovery

HTTP SD có Counter:

```promql
rate(prometheus_sd_http_failures_total[5m])
```

Metric này giúp phát hiện tăng lỗi refresh của HTTP SD (tên/labels thực cần đối chiếu `/metrics` của phiên bản chạy). **Nó không chứa HTTP status code nguyên nhân theo mọi version**; cần thêm logs/SD status, HTTP proxy/backend audit và expected inventory.

### 24.1. Tại sao `up` chưa đủ?

Kubernetes SD hoặc HTTP SD auth lỗi có thể khiến targets **không được discover** hoặc danh sách cũ không cập nhật. `up==0` chỉ có ý nghĩa đối với target còn được Prometheus scrape. Vì vậy ngoài scrape status cần:

- Watch/refresh errors từ SD clients.
- Tổng số targets expected vs discovered, theo job/namespace.
- Target changes sau khi rotate SA token/HTTP SD token.
- Auth/access-denied events từ API server và identity provider.
- Sự tồn tại của các services quan trọng từ nguồn kiểm kê độc lập.

**Không tạo dashboard “100% target healthy” khi target list rỗng**: denominator zero hoặc empty vector không tương đương availability 100%.

### 24.2. Theo dõi Kubernetes RBAC từ đâu?

Kubernetes audit logs/Events có thể cho biết caller ServiceAccount nào, verb/resource/namespace nào bị từ chối. Tránh ghi token raw. Prometheus logs có thể báo watch/list errors; liên kết thời gian thay Secret/RoleBinding với sự kiện. Quyền audit log và nội dung bị ẩn có thể khác theo cluster policy.

## 25. Metrics để giám sát `remote_write` authentication

Trên Prometheus sender, tên metrics thường gặp (có thể khác qua versions):

| Metric | Loại | Dùng để |
|---|---|---|
| `prometheus_remote_storage_samples_pending` | Gauge | Backlog/queue đang chờ gửi |
| `prometheus_remote_storage_samples_total` | Counter | Samples sender báo đã gửi thành công |
| `prometheus_remote_storage_samples_failed_total` | Counter | Gửi thất bại theo phân loại backend/version |
| `prometheus_remote_storage_samples_retried_total` | Counter | Retries do lỗi tạm |
| `prometheus_remote_storage_samples_dropped_total` | Counter | Samples bị drop |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Tiến độ timestamp đã gửi |

Ví dụ query:

```promql
prometheus_remote_storage_samples_pending{remote_name="central-metrics"}
```

```promql
rate(
  prometheus_remote_storage_samples_failed_total{
    remote_name="central-metrics"
  }[5m]
)
```

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  remote_name="central-metrics"
}
```

**Các names/labels trong self-metrics không có compatibility guarantee như API config.** Kiểm tra `/metrics` trên process thật và dùng labels thực. Time lag chỉ có ý nghĩa khi data có timestamp đang được gửi và metric tồn tại; không coi empty vector là 0s lag. Một job có traffic 0 hợp lệ có thể không gửi sample mới; thiết kế alert cần heartbeat/sample liveness riêng.

### 25.1. 401/403 có thể làm queue/backlog phát triển

Nếu remote write token hết hạn mà Prometheus vẫn scrape 20.000 samples/s:

```text
Outage upload: 15 phút = 900s.
Samples chưa tới receiver: ~20.000 × 900 = 18.000.000.
```

Đây là lượng sample events cần được buffer/retry theo nghĩa logic, **không phải 18 MB**. WAL truncation, queue capacity, backoff, receiver errors và thời gian outage quyết định thực tế mất bao nhiêu. Nếu auth sai lâu, tăng `max_shards` không giải quyết; **rotate/sửa scope** và giám sát quá trình catch-up.

### 25.2. 2xx vẫn cần receiver readback

Remote write HTTP success có thể xác nhận receiver chấp nhận batch theo giao thức, nhưng để nghiệm thu permission + tenant routing cần **query sample canary ở backend đúng workspace/tenant**. Nếu backend có eventual consistency hoặc ingestion delay, cần thỏa freshness SLO đã định nghĩa, không yêu cầu xuất hiện tức thì trong mọi trường hợp.

## 26. Metrics và logs cho `remote_read` failures

Remote read thường được kích hoạt bởi các PromQL queries, không phải scrape loop riêng. Một lỗi credentials có thể lộ ra khi dashboard query lịch sử hoặc khi query engine cần dữ liệu ngoài local retention.

**Kiểm tra:**

1. `remote_read.name` để phân biệt destinations trong logs/metrics.
2. Query nào đã thực sự kích hoạt remote read (time range, matchers, local coverage)?
3. Remote read endpoint có hỗ trợ Remote Read protocol không?
4. Backend có trả 401/403 hay timeout không, tại đúng tenant?
5. Query result có partial data/warnings/error không?
6. Query latency và resource load của backend có vượt budget không?

Prometheus versions/exporters có **các self-metrics về remote read** khác nhau; tìm nhóm `prometheus_remote_storage_*read*` bằng metadata từ `/metrics` thực thay vì cứng một metric name không được cam kết tồn tại.

### 26.1. Query gần đây có thể không thử remote read

Với `read_recent: false` (mặc định), một query chỉ chứa dữ liệu gần hiện tại có thể được trả hoàn toàn từ local TSDB, **không gửi request remote read**. Do đó “query `up` hiện tại PASS” không chứng minh remote-read token còn hợp lệ.

Muốn test remote read, chọn **cửa sổ lịch sử có dữ liệu được biết là ở remote backend** và được routing đúng theo config; kiểm tra server-side read request logs/metrics. Không query một khoảng thời gian nhạy cảm hoặc dữ liệu của tenant khác ngoài phạm vi được phép.

### 26.2. Query errors cần liên kết theo chặng

```text
Grafana query → Prometheus API → PromQL planner →
  remote_read authorization → backend remote read →
  samples trả về → PromQL result
```

Lỗi 403 có thể xảy ra ở **Grafana→Prometheus** hoặc **Prometheus→remote backend**. Từ HTTP status trên trình duyệt một mình **chưa xác định** chặng bị từ chối. Dùng request ID/correlation ID (không chứa secret), access logs được redacted và labels tenant/source thích hợp.

## 27. Threat model cho ba đường truy cập

Một bài toán authentication không thể hoàn chỉnh nếu chỉ có câu “tạo token rồi đưa vào config”. Hãy xác định **tài sản cần bảo vệ, actor không tin cậy, quyền và hành vi sai cần phát hiện**.

| Tài sản | Actor/rủi ro | Tác động | Biện pháp |
|---|---|---|---|
| Kubernetes SD token | Actor đọc Secret volume/Pod | Lấy metadata nhiều namespace | RBAC least privilege, short-lived SA token, Pod isolation |
| HTTP SD endpoint | Actor sửa target list | Redirect scrape sang host khác/SSRF | TLS/auth, kiểm nguồn thay đổi, egress allowlist |
| Scrape exporter token | Attacker kiểm soát target/redirect | Nhận Bearer credential | Trusted discovery/relabel, host boundary, unique job secrets |
| Remote-write token | Leak từ YAML/Git/logs | Ghi dữ liệu giả vào tenant, quota exhaustion | Write-only scope, secure mount, rotation/revocation |
| Remote-read token | Leak hoặc user chạy query rộng | Truy vấn/exfil metrics của tenant | Read-only scope, query API authz, audit, quotas |
| mTLS private key | File bị đọc trộm | Giả mạo client tới API | Key file permissions, certificate expiry/revocation |
| OAuth client secret | CI/log leak | Xin access token mới tới hết hạn secret | Vault file, scope, rotate secret, IdP audit |
| Cloud IAM role | Workload compromise | Cloud API access ngoài monitoring | Scoped role policy, workload identity, egress/STS audit |
| Tenant header | Client tự khai bất kỳ tenant | Cross-tenant read/write nếu proxy tin header | Derive tenant từ identity phía server |
| Prometheus query API | Client query arbitrary ranges | Tạo remote-read load lớn/exfil dữ liệu | Proxy/SSO/RBAC, query budgets, tenant isolation |

### 27.1. Confidentiality và integrity không giống availability

- **Confidentiality:** người không có quyền không đọc được metrics/secrets.
- **Integrity:** attacker không thể ghi samples giả hoặc thay đổi scrape target để làm alert sai.
- **Availability:** OAuth IdP/secret rotation/backend outage không làm monitoring dừng quá SLO.

Tách IAM scope theo role giúp hạn chế confidentiality/integrity blast radius. Nhưng nếu OAuth token issuer chung bị mất, tất cả client phải dùng IdP đó vẫn có thể cùng lỗi; cần **redundancy, TTL/caching policy và alert**.

### 27.2. Có thể thấy metrics mà không nhìn thấy secrets

Prometheus Security Model giả định người có quyền vào Prometheus HTTP endpoint có thể truy cập **time series và operational metadata**, còn fields được đánh dấu secret trong config được masked. Vì thế **cấm dùng metric label làm nơi lưu bí mật**, và bảo vệ query endpoint dựa trên loại dữ liệu đang lưu; không coi TSDB là công khai nếu labels tiết lộ hạ tầng/danh tính người dùng.

## 28. Runbook rotation credentials không gây downtime

Ví dụ xoay **remote write token** cho một HA pair A/B:

### Trước thay đổi

1. Xác nhận identity `metrics-ingestor`, tenant/workspace, thời điểm hết hạn.
2. Xác nhận backend có thể tạo token mới **đồng thời** với token cũ.
3. Lưu baseline sender `samples_pending`, `samples_failed_total`, lag và receiver query freshness.
4. Kiểm tra Prometheus version, file-reading/reload semantics và Secret projection behavior.
5. Bảo đảm **không restart A/B đồng thời** nếu cần rollout.

### Thay đổi theo từng replica

1. Issuer tạo token mới với **cùng hoặc hẹp hơn** quyền write, chỉ tenant được cho phép.
2. Secret manager cập nhật projection của replica A (hoặc canary).
3. Xác minh file readable **không in content**.
4. Reload/rolling restart A nếu client version yêu cầu, xác minh new credential đang được dùng.
5. Đọc sender queue/HTTP errors; query sample canary từ receiver.
6. Khi A PASS, chuyển replica B, lặp lại các bước.
7. Sau khi cả hai healthy và token cũ không còn request, **revoke token cũ**.
8. Ghi change record: **credential ID**, thời gian, quyền, kết quả, không ghi value.

### Sau thay đổi

| Bằng chứng | Điều cần thấy |
|---|---|
| Sender auth errors | Không có 401/403 mới do rotation |
| Samples sent | Có gửi thành công |
| Queue pending | Không tăng kéo dài |
| Receiver query | Có canary series mới ở đúng tenant |
| Token cũ | Đã revoke, không còn request |
| Target/other paths | SD và remote_read không bị ảnh hưởng |

**Nếu sender token bị lộ đang hoạt động:** ưu tiên revoke nhanh theo incident process; lúc đó có thể phải chấp nhận gián đoạn ingest ngắn hơn quy trình rotation không downtime, và dùng queue/WAL để giảm rủi ro mất samples. Quyết định dựa trên mức độ rủi ro và SLA cụ thể.

## 29. Bài thực hành A — chọn credential đúng cho từng request

Một Prometheus có:

```text
1. List Pods từ Kubernetes API.
2. Scrape HTTPS /metrics của application.
3. POST samples tới central Remote Write.
4. Remote Read query lịch sử từ central storage.
```

Những identities được cấp:

| Credential | Quyền |
|---|---|
| `sa-prom-discovery` | Kubernetes `get/list/watch pods` trong namespace `shop` |
| `exporter-read` | GET `/metrics` của applications `shop` |
| `central-ingest` | Write tenant `shop-prod` |
| `central-query` | Read tenant `shop-prod` |

**Yêu cầu:** ghép credentials với đúng chặng, viết config blocks tối thiểu và giải thích vì sao không tái sử dụng:

**Đáp án:**

1. `kubernetes_sd_configs` dùng ServiceAccount `sa-prom-discovery` qua in-cluster config; **không** dùng exporter-read token để list Pods.
2. `scrape_configs.authorization.credentials_file` chứa exporter-read credential; **không** cấp quyền sửa Pods.
3. `remote_write.authorization.credentials_file` chứa central-ingest; **không** dùng để query data.
4. `remote_read.authorization.credentials_file` chứa central-query; **không** dùng để ghi series.

**Thử thách:** nếu chỉ có một username/password có quyền read/write toàn bộ tenant, hệ có thể hoạt động kỹ thuật nhưng **chưa đạt least privilege**. Đề xuất đổi IAM/proxy/backend policy để tách quyền, hoặc ghi nhận residual risk/compensating controls nếu product không hỗ trợ.

## 30. Bài thực hành B — RBAC 403 khi `role: endpointslice`

**Bối cảnh:** Prometheus dùng:

```yaml
kubernetes_sd_configs:
  - role: endpointslice
    namespaces:
      names: [shop]
```

Nhưng ServiceAccount chỉ có Role:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Kubernetes API trả `Forbidden: cannot list endpointslices.discovery.k8s.io`.

### 30.1. Xác định lỗi

SA token có thể **đúng và chưa hết hạn**, nhưng thiếu **RBAC resource + apiGroup**. Không thêm `cluster-admin` hoặc dùng token của human admin để “chữa nhanh”.

### 30.2. Cấp thêm quyền có mục tiêu

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prom-discover-endpointslices
  namespace: shop
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Role cần được **RoleBinding** đúng tới SA `prom-discovery` trong namespace `monitoring`, theo mẫu mục 8. Nếu Prometheus config còn discovery Pod/Service/Node ở job khác, hãy cấp quyền phù hợp từng resource, không mặc định Role mới đủ mọi chức năng.

### 30.3. Kiểm tra và hồi phục

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop
```

Sau khi RBAC đúng, xem SD refresh/targets, scrape health và expected inventory. **Không phải chỉ RBAC PASS là đã có metrics**: EndpointSlice selector, relabeling, scheme, port và exporter auth vẫn có thể sai.

## 31. Bài thực hành C — tách remote write và remote read

**Đề bài:** backend cấp hai token:

```text
WRITE_ONLY: scope metrics.ingest vào tenant=production
READ_ONLY:  scope metrics.query  vào tenant=production
```

Prometheus cấu hình:

```yaml
remote_write:
  - url: https://central.example.internal/api/v1/write
    authorization:
      credentials_file: /secrets/WRITE_ONLY

remote_read:
  - url: https://central.example.internal/api/v1/read
    authorization:
      credentials_file: /secrets/READ_ONLY
```

**Câu hỏi:**

1. Nếu đổi chéo hai file, chuyện gì xảy ra? **Backend có thể trả 403** cho cả read và write do thiếu scopes tương ứng, dù cả hai tokens hợp lệ.
2. Nếu backend trả 401? **Có thể** token format/expiry/signer sai, không mặc định là thiếu scope.
3. Nếu remote write 2xx nhưng remote read query trống? Kiểm tra **tenant/workspace, ingestion delay, matcher/time range, protocol read endpoint** và data visibility.
4. Nếu remote read hoạt động mà remote write backlog tăng? Chỉ write path có thể lỗi; read path không chứng minh write đã được cấp quyền.
5. `required_matchers` có thể thay READ_ONLY tenant scope không? **Không**; đó là routing/filter, không phải authorization backend.

**Đáp án an toàn:** các tests chủ động dùng token không đúng quyền chỉ thực hiện trong **lab hoặc staging được phép**, không gửi trái phép sang tenants thật.

## 32. Bài thực hành D — phân biệt TLS, 401 và 403

Một request tới HTTPS remote-write endpoint gặp các lỗi sau:

| Quan sát | Chẩn đoán đầu tiên | Không nên làm |
|---|---|---|
| `x509: unknown authority` | CA trust missing/sai | Tắt certificate verification |
| `certificate valid for storage.local, not storage.example.internal` | Hostname/SAN | Xóa TLS hẳn |
| `401 Unauthorized` | Token missing/expired/invalid audience | Tăng queue shards |
| `403 Forbidden` | Token hợp lệ nhưng scope/tenant/resource sai | Dùng token admin vĩnh viễn |
| `429 Too Many Requests` | Tenant quota/rate limit | Bật quyền cluster-admin |
| `503 Service Unavailable` | Backend/proxy unavailable | Copy token sang log để debug |

### 32.1. Kiểm tra thứ tự

1. DNS/route/port thông tới endpoint không?
2. TLS hostname/CA/server cert còn hợp lệ không?
3. Client auth method có đúng loại không?
4. Token audience/scope/expiry và server-side ACL ra sao?
5. Protocol path/content type đúng PRW/RemoteRead/SD không?
6. Có quota/backend lag không?
7. Samples/queries thực sự vào đúng tenant chưa?

**Không trộn tầng:** sửa CA trust không cấp quyền write; sửa token không giúp client biết đúng HTTP Remote Write endpoint.

## 33. Bài thực hành E — phân loại leak token qua discovery metadata

Một HTTP SD server gửi:

```json
[
  {
    "targets": ["untrusted.example.invalid:9443"],
    "labels": {
      "environment": "production",
      "api_token": "MY-SECRET-TOKEN"
    }
  }
]
```

Đây là **anti-example với chuỗi giả**, không có token thật.

**Câu hỏi:**

1. Có an toàn vì token nằm trong label metadata? **Không**; discovery metadata và metrics labels có thể hiện trên UI/API/logs.
2. Có an toàn nếu Prometheus dùng `authorization.credentials_file` nhưng attacker điều khiển target address? **Chưa**; có nguy cơ gửi token tới host không tin cậy khi scrape/redirect.
3. Cần sửa ở đâu? **Tại SD source** và permission model: không trả secrets, giới hạn quyền sửa targets, tách jobs/credentials và network egress allowlist.
4. Dùng `labeldrop` để xóa `api_token` có đủ không? **Không**; secret đã đi qua API, logs và có thể tồn tại trong response; cần rotate/revoke token đã lộ và audit.
5. Có nên bật `honor_labels: true` với mọi exporter không tin cậy không? **Không**; nó có thể giúp giả mạo labels.

### 33.1. Nguy cơ người dùng chỉnh ServiceMonitor/Pod labels

Nếu một tenant có quyền tạo Pod annotations hoặc ServiceMonitor objects và platform Prometheus tự động scrape, họ có thể hướng Prometheus tới exporter họ kiểm soát. Không nên gắn **một bearer token toàn cluster** vào mọi discovered target trong một job. Tách selectors/namespaces/NetworkPolicy/credentials theo trust group và giới hạn ai được sửa scrape definitions.

## 34. Runbook A — service discovery không cập nhật targets

**Triệu chứng:** một job không có targets, số targets đột ngột giảm, hoặc targets không phản ánh Pod/instance mới.

### 34.1. Phân loại nguồn SD

| Nguồn | Chẩn đoán đầu tiên |
|---|---|
| Kubernetes SD | ServiceAccount token, API server TLS, RBAC verbs/resources/namespace |
| HTTP SD | URL, Bearer/OAuth/Basic, TLS, response JSON schema |
| Cloud SD | IAM role/policy, region, metadata service, expired credentials |
| File SD | File tồn tại, content hợp lệ, permission, writer process |
| DNS SD | Resolver, nameserver, DNS records/TTL, network |

### 34.2. Quy trình chi tiết

1. Xem Prometheus `/service-discovery` và targets status (nếu có quyền).
2. Kiểm tra config của **đúng job** đang dùng loại SD nào; đừng dùng sample config từ Pod khác.
3. Kiểm tra request lỗi **401/403/TLS/timeout** mà không ghi raw credentials.
4. Xác minh ServiceAccount/cloud role, credentials file và quyền đối với tài nguyên cần read.
5. Nếu HTTP SD đã HTTP 200, kiểm JSON shape/Content-Type và target address/labels.
6. Kiểm relabeling có drop tất cả targets không; loại trừ target bị thiếu do filter.
7. Sau khi sửa, chờ ít nhất một kỳ refresh/list/watch và đo số target expected.
8. Kiểm riêng scrape `/metrics` và `up`: discovery PASS không đủ để kết luận exporter auth PASS.

### 34.3. Không chữa 403 bằng việc bật insecure

Nếu API trả 403 vì RBAC, tắt TLS verification **không** cấp quyền. Nếu HTTP SD trả 401 vì token hết hạn, đổi `relabel_configs` **không** sửa được. Cần xử lý ở đúng lớp.

## 35. Runbook B — remote write 401/403/backlog sau rotation

**Triệu chứng:** samples chưa lên central backend, queue tăng, sender logs báo HTTP 401 hoặc 403 sau khi thay token.

### 35.1. Điều tra theo chuỗi

```text
Local scrape/TSDB có samples?
  ↓ Có
remote_write endpoint đúng path/method/protobuf?
  ↓
DNS/TLS/mTLS OK?
  ↓
Authorization token/SigV4/OAuth client đúng loại?
  ↓
Credential còn hạn, IAM scopes/tenant phù hợp?
  ↓
Receiver chấp nhận batch?
  ↓
Backend query thấy canary series đúng tenant/timestamp?
```

1. Xác định `remote_write.name` và đúng destination lỗi, không suy từ một queue tổng.
2. Kiểm tra mount path/mode/file readability của write credential, **không in token**.
3. Kiểm tra Cloud/IAM principal hoặc OAuth scopes/audience qua audit/metadata được phép.
4. Xem remote write sender errors/pending/samples sent/lag và backend audit logs.
5. Nếu dùng HA replicas, quan sát cả A/B và bảo đảm receiver không drop samples do wrong HA identity.
6. Sau khắc phục, theo dõi backlog drain và data freshness cho đến bình thường.
7. Tổng kết bất kỳ dữ liệu nào đã quá WAL retention hoặc bị drop; không nói “không mất dữ liệu” nếu chưa xác minh.

### 35.2. Khi nào rollback?

Nếu token mới không được nhận và old token còn hợp lệ, có thể rollback theo quy trình change window/least privilege, **không** tắt receiver auth hoặc thay bằng administrator token rộng. Nếu old token đã bị revoke do incident, **không** phục hồi credential bị xâm phạm; fix bằng token mới và khôi phục pipeline an toàn.

### 35.3. Câu hỏi nhân quả

**Local `up=1` có bảo đảm remote write thành công không?** Không. Prometheus scrape/ghi local và gửi remote qua queue/WAL là hai chặng độc lập. Nếu receiver down, `up` vẫn có thể bằng 1 trong khi remote backend query rỗng.

## 36. Runbook C — remote read bị từ chối hoặc trả dữ liệu sai

**Triệu chứng:** Grafana query lịch sử trả HTTP lỗi, partial data hoặc no-data sau khi đổi remote_read credentials.

1. Xác nhận Grafana đang query **Prometheus query endpoint** nào; lỗi có phát sinh tại front proxy không?
2. Xác định query time range/selector có thực sự cần remote_read không.
3. Xem `remote_read.url` có trỏ đến **Remote Read protocol endpoint**, không phải PromQL REST API.
4. Kiểm tra TLS trust, token scope (read-only), tenant/workspace và backend ACL.
5. Kiểm tra `required_matchers` và `filter_external_labels` có làm query không được route như dự kiến không.
6. Kiểm remote query timeout, backend query quotas và query workload.
7. So data readback ở backend cùng tenant/timestamps; không giả định remote backend có mọi data local.
8. Nếu cần audit, log **request ID, status, tenant ID và principal ID** đã redacted, không log token/entire query nếu có nhãn nhạy cảm.

### 36.1. Query success gần hiện tại không phải remote-read proof

Vì local TSDB thường trả dữ liệu gần đây, query `up` hoặc một Counter hiện thời có thể PASS khi remote_read token bị revoke. Test hợp lệ cần **một series/time range được biết là remote-only** theo storage retention/topology, hoặc có backend request logs xác nhận. Đừng ép bật `read_recent: true` trong production chỉ để thử credential nếu không hiểu tác động lên tải.

### 36.2. Không mở rộng read permission theo người dùng Grafana

Nếu mọi Grafana user được phép query toàn bộ Prometheus datasource, và remote_read token có quyền full organization, scope mở rộng hơn mong muốn. Đặt authz/routing ở **Prometheus API gateway hoặc remote query backend**, không chỉ ẩn panel trên dashboard.

## 37. Bảo vệ endpoints nhận remote_write/remote_read

Phía receiving service phải tự bảo vệ:

| Đầu vào | Kiểm soát server-side |
|---|---|
| Remote Write ingest | Client auth, tenant binding, allowed write scope, rate/quota, validation |
| Remote Read | Client auth, tenant read permissions, query budgets/timeouts |
| HTTP SD | Authenticated GET, rate limiting, schema validation, trusted target lists |
| Kubernetes API | SA issuer/audience, RBAC, audit, admission control |
| Exporter `/metrics` | TLS/Basic/Bearer/mTLS, network allowlist nếu chứa nội dung nhạy cảm |

Nếu dùng Prometheus Server làm receiver Remote Write, **`--web.enable-remote-write-receiver`** mở endpoint ingest khi được bật; **`--web.enable-otlp-receiver`** mở OTLP HTTP metrics endpoint khác. Flags mở chức năng **không tạo một hệ authorization đa tenant**. Bảo vệ bằng TLS, network policy, proxy/auth hoặc mô hình receiver được thiết kế phù hợp.

### 37.1. Cảnh giác web config Basic Auth của Prometheus

`--web.config.file` dùng cho **kết nối đến Prometheus HTTP server**, có thể cấu hình TLS/`basic_auth_users`. Nó không phải nơi khai báo Bearer token cho remote write outbound:

```yaml
# Trích đoạn web-config.yml — bảo vệ incoming Prometheus UI/API (ví dụ).
tls_server_config:
  cert_file: /etc/prometheus/certs/prom-web.crt
  key_file: /etc/prometheus/secrets/prom-web.key
basic_auth_users:
  observability_viewer: "$2y$...bcrypt-hash-placeholder..."
```

**Dùng bcrypt hash thực được tạo an toàn**, không dùng chuỗi placeholder trên làm config production. Với nhiều users/tenants cần fine-grained authorization, xem reverse proxy/SSO và permission model ngoài Prometheus. **Cấu hình web Basic Auth không phân quyền chi tiết theo metric labels**.

### 37.2. Tách management network khỏi data ingest/read paths

Nếu Admin API hoặc lifecycle endpoints của Prometheus được bật không cần thiết, tăng attack surface. Không mở `--web.enable-admin-api` hoặc `--web.enable-lifecycle` chỉ vì remote write/read fail; hai vấn đề không liên quan. Phải kiểm soát API exposure, firewall, RBAC/SSO và TLS trước khi cho phép cấu hình mutable.

## 38. Những ngộ nhận phổ biến

| Ngộ nhận | Sự thật vận hành |
|---|---|
| “Một token đủ cho mọi Prometheus integration.” | SD, scrape, write, read là các trust boundaries riêng |
| “Kubernetes SD token cũng được exporter chấp nhận.” | Không tự động; exporter có auth độc lập |
| “Bearer token đặt trong label là tiện và được bảo vệ.” | Metrics/metadata không phải secret store |
| “Basic Auth mã hóa password bằng Base64.” | Base64 chỉ mã hóa biểu diễn; cần TLS |
| “TLS CA hợp lệ nghĩa là được phép query/write.” | TLS và authorization là hai kiểm tra khác nhau |
| “mTLS cert hợp lệ nghĩa là được đọc mọi tenant.” | Server vẫn phải thực thi ACL |
| “HTTP SD trả 200 là scrape exporters được.” | Phải kiểm JSON và scrape auth riêng |
| “401 là RBAC, 403 là mạng hỏng.” | 401 thường auth; 403 thường authz, nhưng server semantics có thể khác |
| “Không có `up=0` tức là discovery khỏe.” | Target có thể biến khỏi inventory |
| “`write_relabel_configs` thay thế IAM tenant isolation.” | Relabel là biến đổi dữ liệu, không phải ACL |
| “`required_matchers` giới hạn quyền remote read.” | Đó là routing selector, không phải backend authorization |
| “Remote Read chính là `/api/v1/query` của Prometheus khác.” | Giao thức khác, cần receiver Remote Read |
| “`read_recent: false` bảo vệ dữ liệu gần đây.” | Điều chỉnh routing, không phải quyền |
| “SigV4 có thể bật cùng Bearer để tăng bảo mật.” | Hai auth schemes thường loại trừ nhau ở cùng client config |
| “AWS EC2 discovery role tự có quyền RemoteWrite.” | IAM policies riêng; phải được cấp `aps:RemoteWrite` khi cần |
| “Prometheus 3.x tự đọc lại mọi secret file tức thì.” | Reload/reread phụ thuộc field/version/mount, phải test |
| “Kubernetes Secret là encrypted trong Pod vì dùng base64.” | Base64 không phải encryption, cần RBAC/etcd encryption |
| “Mount Secret qua `subPath` vẫn rotate tự động.” | Không nên giả định, thường không nhận cập nhật |
| “Tăng shards giải quyết 401 remote_write.” | Authentication lỗi không được sửa bằng throughput |
| “Remote write 2xx nghĩa là query tenant nào cũng thấy.” | Cần đúng tenant/query path và ingestion consistency |
| “PromQL `up=1` chứng minh remote read/write token hợp lệ.” | `up` kiểm scrape endpoint, không kiểm remote storage |
| “Grafana dashboard permission giới hạn mọi query data source.” | Không nhất thiết; bảo vệ query API và backend |
| “Có thể in token ra logs rồi xóa.” | Logs có thể được lưu/forward lâu; xem là secret incident |
| “`insecure_skip_verify: true` chỉ bỏ một cảnh báo vô hại.” | Bỏ identity verification, có nguy cơ credential leak |
| “HTTP redirect với token không ảnh hưởng bảo mật.” | Có thể đổi trust boundary/headers; cần kiểm đích |

## 39. Câu hỏi tự kiểm tra

1. **Service discovery cần quyền gì?** Quyền đọc/list/watch metadata đúng nguồn.
2. **Service discovery và scrape target có luôn cùng token không?** Không.
3. **Remote write dùng quyền read hay write?** Write/ingest.
4. **Remote read dùng quyền read hay write?** Query/read.
5. **`remote_read.url` có trỏ tới `/api/v1/query` không?** Không nếu backend dùng Remote Read protocol riêng.
6. **Basic Auth qua HTTP plaintext an toàn không?** Không, phải có TLS trên mạng không tin cậy.
7. **Bearer token nên lưu ở label?** Không.
8. **`authorization.credentials_file` thường chứa gì?** Token/credential thuần, không tự thêm tiền tố `Bearer`.
9. **`password_file` và `password` dùng cùng lúc được không?** Không.
10. **`basic_auth` với `oauth2` ở cùng HTTP client có cùng hợp lệ không?** Không theo schema loại trừ.
11. **mTLS client certificate có thay backend tenant ACL không?** Không.
12. **`tls_config.ca_file` dùng làm gì?** Verify server trust chain.
13. **`tls_config.cert_file`/`key_file` dùng khi nào?** Client authentication bằng mTLS.
14. **`insecure_skip_verify` có nên là cách chữa x509 production?** Không.
15. **Kubernetes SD in-cluster có thể dùng danh tính nào?** ServiceAccount Pod.
16. **SA cần `cluster-admin` để list Pods không?** Không, Role/RoleBinding read-only đủ khi scope phù hợp.
17. **RBAC role Pods có tự cho list EndpointSlices không?** Không.
18. **Kubernetes 401 và 403 khác nhau ở đâu?** Thường authentication vs authorization.
19. **HTTP SD URL có nên chứa `?api_key=...` không?** Không.
20. **HTTP SD response bắt buộc định dạng gì?** JSON target groups theo schema, HTTP 200 và content type phù hợp.
21. **`file_sd_configs` có HTTP bearer token riêng không?** Không; dùng quyền file local.
22. **EC2 SD IAM role có tự cấp quyền `aps:RemoteWrite` không?** Không.
23. **AWS SigV4 remote_write có cần viết access keys inline không?** Không, nên dùng role/credential chain.
24. **`required_matchers` có thay tenant isolation không?** Không.
25. **`filter_external_labels` có phải ACL không?** Không.
26. **`read_recent: false` có khiến remote_read token không cần test không?** Không.
27. **`write_relabel_configs` có phải security boundary không?** Không.
28. **Hai write endpoints khác tenant có nên chung credential không?** Không, nếu có thể tách identity.
29. **Token trong HTTP SD labels được Prometheus xem là secret không?** Không.
30. **Nếu `up=1` nhưng remote write 403, scrape có nhất thiết hỏng không?** Không.
31. **Remote write 401 có nên tăng shards để giải quyết không?** Không.
32. **Khi remote read query gần hiện tại PASS, token remote read chắc khỏe chưa?** Chưa; có thể query chỉ local data.
33. **HTTP 302 từ endpoint mang Bearer token có phải success ingest?** Không.
34. **Kubernetes Secret dùng base64 có phải encrypted không?** Không.
35. **Volume `subPath` có nhận Secret rotation tự động không?** Thường không.
36. **Có thể ghi token ra CI log rồi xóa log sau không?** Không an toàn; xem là incident.
37. **Backend tenant header do client tự ghi có phải auth không?** Không; cần server-side verification.
38. **Prometheus `--web.config.file` bảo vệ outbound remote_write không?** Không, dùng cho inbound UI/API.
39. **Một service discovery auth failure có luôn tạo `up=0` không?** Không; targets có thể biến mất.
40. **Sau rotation remote_write cần kiểm tra điều gì?** Queue, errors, sample freshness, receiver query readback, revoke old token.

## 40. Checklist nghiệm thu production cho credentials

| Hạng mục | Điều kiện đạt |
|---|---|
| Định danh integration | Tách `service discovery`, `scrape`, `remote_write`, `remote_read` |
| API contract | Đúng URL, HTTP method, protocol, tenant, header requirements |
| Identity owner | Mỗi token/role/SA có owner và expiry/rotation policy |
| Privilege | Discovery read-only, scrape metrics-read, write-only, read-only nếu backend hỗ trợ |
| K8s SA | SA chuyên dụng, projected token, không dùng admin token |
| K8s RBAC | Chỉ `get/list/watch` resources/namespaces đúng role |
| HTTP SD | GET 200, JSON đúng schema, HTTPS/auth và target provenance |
| Cloud SD | Workload identity/role, không hardcode access keys |
| Remote write | Đúng receiver API, write scope/tenant, sample queue/backlog monitored |
| Remote read | Đúng Remote Read protocol, read scope/tenant, query budgets |
| OAuth2 | `token_url`, audience/scope, client secret file, IdP accessibility |
| Cloud SigV4 | IAM role/region/service name và receiver workspace đúng |
| TLS | CA trust, hostname/SAN, expiry và mTLS nếu server yêu cầu |
| Plaintext | Không có token trong URLs, Pod args, labels, logs, repo |
| Secret storage | Encrypted secret manager/Secret RBAC, files read-only |
| File permissions | UID/GID process thật đọc được đúng những files cần |
| Rotation | Có overlap và test, `subPath` behavior được xác minh |
| Revocation | Token cũ đã revoke, audit còn lưu mà không lộ value |
| Proxy/redirect | Egress allowlist, trusted domains, follow_redirects policy |
| Relabeling | Không truyền secret qua metadata, không chuyển target tới host untrusted |
| Cross-tenant | Backend cưỡng chế tenant bằng identity, không chỉ client header |
| Inbound web API | `--web.config.file`/proxy/SSO giới hạn users/query access |
| Query access | Grafana datasource/query gateway có permission thực, không chỉ dashboard |
| Validation | `promtool check config` tương thích binary/version |
| SD readback | Target count và status đúng sau authentication |
| Scrape readback | `/metrics` targets thành công và labels đúng |
| Write readback | Backend có canary sample mới ở đúng tenant |
| Read readback | Remote-only historical query thực sự đi qua read service |
| Error monitoring | SD failures, RW failed/retried/pending, RR query failures |
| Incident | Có runbook 401/403/TLS, token leakage và rollback |
| HA rollout | Rotate từng replica, không gây đồng thời credential outage |
| Change record | Lưu credential ID, role/scope, thời điểm, kết quả, không lưu secret |

## 41. Mẫu biên bản kiểm chứng quyền và vận hành

Khi bàn giao từ đội bảo mật sang đội observability, ghi **bằng chứng**, không ghi token:

```text
Deployment: prometheus-prod-eu
Version: <binary/version đã đối chiếu>
Environment: production

SERVICE DISCOVERY
  Backend: Kubernetes API / HTTP SD
  Identity: <ServiceAccount hoặc OAuth client ID>
  Scope: <namespaces/resources hoặc SD endpoint>
  RBAC validation: PASS / FAIL / NOT_RUN
  Target readback: <count expected/observed>

SCRAPE
  Identity: <exporter read principal>
  Endpoint allowlist: <DNS/port nhóm tin cậy>
  TLS server validation: PASS / FAIL / NOT_RUN
  up/target coverage: <tổng targets/healthy count>

REMOTE WRITE
  Destination: <URL không chứa credentials>
  Identity: <write-only principal>
  Tenant: <approved tenant ID>
  Failed/retried/pending samples: <metrics được đo thực>
  Receiver readback: PASS / FAIL / NOT_RUN

REMOTE READ
  Destination: <remote read URL>
  Identity: <read-only principal>
  Tenant: <approved tenant ID>
  Remote-only query readback: PASS / FAIL / NOT_RUN

SECURITY & RECOVERY
  Secret storage: <secret manager hoặc Kubernetes Secret mount>
  Rotation/expiry: <cơ chế và lịch>
  Audit log owner: <team>
  Access review: PASS / FAIL / NOT_RUN
  Rollback contact: <team/on-call role>
  Blockers: <ghi cụ thể hoặc NONE>
```

**Không chấp nhận “PASS” vì chỉ thấy Pod Ready.** Mỗi chặng phải có phép test gắn **đúng principal và endpoint**. Nếu một backend không hỗ trợ write/read credentials tách biệt, ghi thành **rủi ro còn lại** và biện pháp bù đắp, không giả lập quyền không có.

### 41.1. Phần nào chỉ làm trong môi trường được phép?

Không thực hiện brute-force credentials, gửi token sang tenants không được phép, mô phỏng SSRF trên production hoặc tự khóa IAM roles của hệ đang chạy. Những **negative tests** 401/403/role denial nên tiến hành trong lab/staging với tài khoản thử đã được cấp quyền, không tác động dữ liệu thật.

### 41.2. Khi nào kết luận hoàn thành?

Một integration chỉ đạt khi **cả bốn** điều kiện:

1. **Config contract đúng:** schema, binary version, endpoint và protocol.
2. **Security contract đúng:** identity, secret handling, TLS và quyền/tenant.
3. **Functional proof đúng:** targets xuất hiện, samples đã ghi, remote historical query trả data thực.
4. **Operational proof đúng:** monitoring lỗi, rotation, backup/rollback và audit đã được kiểm.

## 42. Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `http_config`, `basic_auth`, `authorization`, `oauth2`, `tls_config`, `http_sd_configs`, `kubernetes_sd_configs`, `ec2_sd_configs`, `remote_write`, `remote_read` và SigV4.
- [Prometheus — Writing HTTP Service Discovery](https://prometheus.io/docs/prometheus/latest/http_sd/): HTTP SD GET, response JSON, refresh interval, TLS/Basic/Bearer/OAuth và lưu ý URL không phải secret.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): metadata/metrics không được xem là secret, quyền query, remote read risk, untrusted SD targets và `honor_labels`.
- [Prometheus — HTTPS and Authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): incoming web TLS/Basic Auth tách biệt với outgoing HTTP client credentials.
- [Prometheus — Securing Prometheus API and UI Endpoints](https://prometheus.io/docs/guides/basic-auth/): `--web.config.file`, bcrypt password và test incoming auth.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, query endpoints, cách đọc trạng thái API.
- [Prometheus — Remote Write Specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): HTTP POST, payload/content type/compression, phân biệt với PromQL REST API.
- [Prometheus — Remote Write 2.0 Specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): message types/headers và negotiation theo receiver version.
- [Prometheus — Remote Write Tuning](https://prometheus.io/docs/practices/remote_write/): WAL/queue/shards/backoff và khả năng đệm khi backend lỗi.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config` và các công cụ validation.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding/ClusterRole và nguyên tắc cấp quyền cho ServiceAccounts.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity Pod, projected short-lived tokens và token lifecycle.
- [Kubernetes — ServiceAccount Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): automount và quản lý credentials của SA.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret volumes, rotation, `subPath` caveat, security controls.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): lớp bảo vệ dữ liệu trong etcd.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): giới hạn egress/ingress của collector/Prometheus Pods.
- [AWS — Amazon Managed Service for Prometheus IAM permissions](https://docs.aws.amazon.com/prometheus/latest/userguide/AMP-and-IAM.html): IAM role/policy và action `aps:RemoteWrite` cho managed ingest.
- [AWS — Prometheus remote write to AMP](https://docs.aws.amazon.com/prometheus/latest/userguide/AMP-onboard-ingest-metrics-remote-write.html): signing SigV4, workspace endpoint và credential provider theo môi trường.

**Ghi nhớ:** Auth cho **service discovery** chỉ cho Prometheus khám phá targets; auth cho **scrape** bảo vệ truy cập exporters; **`remote_write`** cần danh tính được phép **ingest**, còn **`remote_read`** cần danh tính được phép **query** dữ liệu lịch sử. Cùng hostname, cùng CA hay cùng Prometheus process **không đồng nghĩa cùng quyền**. Ưu tiên ServiceAccount/IAM role hoặc short-lived credentials, secret files mounted read-only, TLS verify đầy đủ và **least privilege theo API/tenant**. Không dùng labels, URLs, logs hoặc discovery metadata để lưu tokens; không xem `required_matchers`/`write_relabel_configs` là ACL. Nghiệm thu phải đi qua **discovery targets → exporter scrape → remote-write receiver readback → remote-read query readback**, đồng thời kiểm rotation/revocation, lỗi auth và phương án phục hồi.
