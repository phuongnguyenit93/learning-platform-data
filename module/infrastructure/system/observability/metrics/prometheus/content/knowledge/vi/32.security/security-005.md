# Quản lý tệp bí mật, chứng chỉ và luân chuyển thông tin xác thực

## 1. Tình huống sản xuất: token đã đổi nhưng scrape vẫn 401

Một nhóm vận hành Prometheus thu thập số liệu từ các ứng dụng Java Spring Boot qua HTTPS, gửi `remote_write` đến kho metrics trung tâm và chuyển alert sang Alertmanager. Token của exporter có thời hạn 90 ngày. Nhóm bảo mật đã phát hành token mới trong Kubernetes Secret và thu hồi token cũ; không lâu sau đó dashboard Grafana xuất hiện khoảng trống, `up=0` với lỗi HTTP 401. Một số targets khác trả `x509: certificate signed by unknown authority` sau khi hệ thống đổi CA.

Những giả thuyết cần phân biệt:

1. Secret **đúng** nhưng mount sai namespace/key/path.
2. Secret đã đổi nhưng kubelet **chưa cập nhật volume** hoặc Pod dùng `subPath`.
3. File đã cập nhật nhưng Prometheus client/reloader **chưa sử dụng** nội dung mới.
4. Server đã bỏ credential cũ **trước** khi tất cả scrapers chuyển sang credential mới.
5. Chứng chỉ server đã đổi nhưng CA trust bundle chưa được phân phối.
6. Certificate SAN không khớp hostname được Prometheus truy cập.
7. Network/ingress/proxy hoặc backend thực ra trả 403/404/429, không phải credential.
8. Prometheus Operator chọn một ServiceMonitor khác, hoặc SecretKeySelector ở sai namespace.

Bài thuộc chương **Bảo mật** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó áp dụng cho chuỗi scrape, service discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana và hiệu năng/cardinality. Phạm vi tập trung vào **tệp bí mật, chứng chỉ TLS và luân chuyển thông tin xác thực** cho Prometheus server/Agent, exporters, remote storage, Alertmanager và Kubernetes Operator.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Liệt kê những nơi Prometheus **đọc** bí mật: scrape target, remote write/read, OAuth2, Alertmanager và giao diện Web.
2. Phân biệt **TLS cho client kết nối ra ngoài** với **TLS cho Prometheus Web server nhận kết nối**.
3. Dùng `password_file`, `authorization.credentials_file`, `client_secret_file`, `ca_file`, `cert_file`, `key_file` đúng ngữ cảnh.
4. Thiết kế quyền sở hữu file bí mật, permission, RBAC, Secret mount và chống rò rỉ qua Git/log/metrics.
5. Phân biệt Kubernetes Secret dạng volume (cập nhật eventual), env var (không tự đổi) và `subPath` (không tự đổi).
6. Cấu hình an toàn `ServiceMonitor/PodMonitor` bằng `SecretKeySelector` và `SafeTLSConfig`.
7. Đặt một quy trình **phát hành trước – chấp nhận song song – chuyển client – xác minh – thu hồi cũ**, có rollback.
8. Đổi CA, server leaf certificate, mTLS client cert và bearer token mà không vô tình cắt luồng scrape/remote.
9. Đo tỷ lệ lỗi xác thực, độ tuổi chứng chỉ, scrape/remote lag và hậu quả mất mẫu.
10. Thực hành kiểm tra TLS/secret bằng công cụ chỉ đọc, soạn runbook và checklist production.

## 2. Kiến trúc tin cậy: mỗi kết nối có bên trình chứng chỉ và bên xác minh

~~~mermaid
flowchart LR
    P["Prometheus server / Agent"] -->|"HTTPS scrape, token hoặc mTLS"| E["Exporter / App"]
    P -->|"remote_write HTTPS + auth"| R["Remote receiver"]
    P -->|"HTTP API HTTPS/mTLS"| A["Alertmanager"]
    G["Grafana / API clients"] -->|"HTTPS + auth"| P
    O["Operator / K8s Secrets"] -->|"references / mounted files"| P
    CA["Trust authority / cert manager"] -->|"CA + leaf/client certs"| E
    CA --> R
    CA --> P
    CA --> A
~~~

Trên từng đường HTTPS, phải trả lời:

- **Ai là TLS server?** Nơi nhận kết nối trình leaf certificate và private key tương ứng.
- **Ai là TLS client?** Nơi khởi tạo kết nối xác minh server certificate qua CA/SAN.
- **Có client authentication không?** Bearer token, Basic, OAuth2 hoặc mTLS có thể được dùng tùy endpoint.
- **Ai cấp và thu hồi?** PKI/CA hoặc identity provider quản lý vòng đời, owner có quyền audit.
- **Các bí mật nằm ở đâu?** File host, Secret volume, External Secrets/CSI/Vault hoặc hệ thống secrets khác.
- **Có thể chuyển tiếp an toàn không?** Cần khoảng overlap để client cũ và mới cùng hoạt động trong một lần rotation.

Ví dụ:

| Đường kết nối | Client | Server | Bí mật/niềm tin client cần | Bí mật server cần |
| --- | --- | --- | --- | --- |
| Prometheus scrape exporter | Prometheus | Spring Boot exporter/ingress | CA, có thể bearer/basic/client cert-key | TLS server cert-key; ACL |
| Remote write | Prometheus | Remote receiver | CA, auth token hoặc OAuth2; mTLS nếu dùng | TLS server cert-key; receiver auth |
| Remote read | Prometheus | Remote read endpoint | CA, token, client cert-key | TLS server cert-key |
| Prometheus gửi alert | Prometheus | Alertmanager | CA, basic/bearer/mTLS nếu cấu hình | Alertmanager HTTPS config |
| Grafana truy vấn Prometheus | Grafana | Prometheus Web/API | CA, credentials / client cert nếu dùng | Prometheus Web TLS + verifier |
| Alertmanager webhook | Alertmanager | Webhook receiver | HTTP client config / credentials | Server cert; receiver ACL |

**Bí mật phía client và bí mật phía server không được tráo vị trí.** Một CA certificate thường là dữ liệu tin cậy có thể phân phối; private key và bearer token là bí mật phải hạn chế đọc. Đừng đưa private key vào `ConfigMap` hoặc source control.

## 3. Phân loại các loại bí mật, đường dẫn và nguy cơ

| Vật liệu | Dạng thường gặp | Ai cần đọc? | Rủi ro nếu lộ |
| --- | --- | --- | --- |
| Bearer token API | String trong file | Prometheus HTTP client | Kẻ khác gọi API với quyền của scraper |
| Basic-auth password | File text | Client | Mạo danh tài khoản scrape/remote |
| OAuth2 client secret | File text | Client lấy token | Lấy access token theo client identity |
| TLS CA bundle | PEM cert(s) | Client verifier | Trust sai CA, tạo cơ hội MITM |
| TLS server leaf certificate | PEM cert | Server, công khai một phần | Không riêng tư, nhưng expiry/SAN quan trọng |
| TLS server private key | PEM private key | TLS server | Giả mạo máy chủ nếu còn trusted |
| mTLS client certificate | PEM cert | Prometheus client | ID trình cho server |
| mTLS client private key | PEM private key | Prometheus client | Giả mạo Prometheus client |
| Web Basic Auth bcrypt hash | Hash trong web.yml | Prometheus HTTP server | Password verifier có thể bị brute-force offline |
| Kubernetes Secret object | API object; dữ liệu mã hóa base64 khi xuất YAML | Controller/Pod được cấp quyền | Credential có thể lộ qua API/audit/backup |

### 3.1. Base64 không phải mã hóa bảo mật

Trường `data` trong Kubernetes Secret được biểu diễn bằng base64, **không phải ciphertext theo nghĩa tự bảo vệ**. Bất kỳ người nào có quyền đọc Secret data đều có thể decode. Hãy cấu hình RBAC tối thiểu, encryption at rest cho etcd, audit và chính sách backup. KMS/External Secrets/secret store chỉ là phần của giải pháp; mọi chặng phân phối/mount vẫn cần bảo vệ.

### 3.2. Tại sao file thường an toàn hơn đưa thẳng secrets vào Prometheus YAML?

So sánh:

~~~yaml
# KHÔNG khuyến nghị: giá trị thực có thể bị commit/log/lộ trong config.
authorization:
  type: Bearer
  credentials: "DO_NOT_PUT_REAL_TOKEN_HERE"
~~~

với:

~~~yaml
# Nên dùng khi workload và phiên bản hỗ trợ:
authorization:
  type: Bearer
  credentials_file: /etc/prometheus/credentials/exporter.token
~~~

File-based secrets giúp giảm việc lưu secrets ngay trong cấu hình, và hỗ trợ một số mô hình rotation không thay toàn bộ YAML. **Không có nghĩa file path tự bảo vệ dữ liệu**: tiến trình, container khác, host admin hoặc actor có mount/read permission vẫn truy cập được. Cần phân quyền đọc, mount chỉ những containers cần và giám sát thay đổi.

### 3.3. Các nơi có thể rò rỉ

- Git/Helm values hoặc rendered manifests chứa token hoặc key.
- Command-line flags và process arguments có credential literal.
- Environment variables xuất hiện trong debug dumps hoặc crash reports.
- CI/CD logs in lệnh `kubectl get secret -o yaml` hoặc `helm get values`.
- Kubernetes API logs, audit policies, backup volumes, etcd snapshots.
- Exporter metrics chứa token/username/hostname nhạy cảm trong labels.
- HTTP query string chứa credential trong URL được access logs ghi lại.
- Ticket, screenshot, clipboard, terminal scrollback và chat công cộng.
- Prometheus/Alertmanager configuration output nếu policy ẩn secrets hoặc redaction không đầy đủ.

Hãy luôn dùng **giá trị giả**, không chép nội dung secret thật vào bài tập, lệnh báo lỗi hoặc annotation. Giảm quyền namespace và hạn chế quyền truy vấn Secret qua API.

## 4. Những khai báo HTTP client trong Prometheus

Prometheus cấu hình các request scrape, remote write/read hoặc Alertmanager qua những cấu trúc HTTP client tương ứng. Theo [Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/), một số tùy chọn có thể **xung đột** và chỉ một authentication method được chọn trên cùng một endpoint.

### 4.1. Basic authentication

~~~yaml
scrape_configs:
  - job_name: app-basic
    scheme: https
    static_configs:
      - targets: [metrics.example.internal:9443]
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/credentials/metrics-reader.password
    tls_config:
      ca_file: /etc/prometheus/certs/metrics-ca.crt
      server_name: metrics.example.internal
      min_version: TLS12
~~~

Đây là cấu hình **Prometheus scrape**. Trong HTTP client, `basic_auth.username_file` cũng được tài liệu hiện hành hỗ trợ. `username/username_file` loại trừ nhau, tương tự `password/password_file`.

Không trộn `basic_auth` với `authorization` hoặc `oauth2` cho cùng một scrape request; kiểm tra hỗ trợ/loại trừ của phiên bản hiện hành.

### 4.2. Bearer token với `authorization.credentials_file`

~~~yaml
scrape_configs:
  - job_name: app-bearer
    scheme: https
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: [checkout.metrics.svc:8443]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/credentials/checkout.token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca-bundle.pem
      server_name: checkout.metrics.svc
~~~

Trường `credentials_file` phải chứa **giá trị token**, không gồm tiền tố `Bearer `; client thêm kiểu xác thực theo `type: Bearer`. Cơ chế file khác với nhập token literal vào YAML. Các trường `credentials` và `credentials_file` **loại trừ nhau**. Tham số kiểu cũ `bearer_token_file` trong một số cấu hình đã bị deprecated; ưu tiên `authorization` và xác minh phiên bản.

### 4.3. OAuth2 client credentials

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.internal/api/v1/push
    oauth2:
      client_id: prometheus-production
      client_secret_file: /etc/prometheus/credentials/remote-oauth-client-secret
      token_url: https://identity.example.internal/oauth2/token
      scopes:
        - metrics.write
    tls_config:
      ca_file: /etc/prometheus/certs/platform-ca.pem
      min_version: TLS12
~~~

Prometheus lấy access token từ identity provider theo cấu hình, không cần người vận hành lưu **access token ngắn hạn** dưới một file tĩnh tự chỉnh. Tuy nhiên client secret, trust tới token URL, egress, scopes và TTL đều cần vận hành.

`oauth2.client_secret_file` loại trừ `client_secret`; `oauth2` không dùng cùng `basic_auth`/`authorization` trên cùng HTTP endpoint. Lưu ý TLS cho **token endpoint** có thể có TLS configuration riêng trong khối oauth2 ở các phiên bản mới; không giả định CA cho remote receiver tự động tin cậy identity provider khác CA.

### 4.4. TLS client: xác minh server và mTLS

~~~yaml
remote_write:
  - name: primary-mtls
    url: https://metrics.example.internal/api/v1/push
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.pem
      cert_file: /etc/prometheus/credentials/prom-client.crt
      key_file: /etc/prometheus/credentials/prom-client.key
      server_name: metrics.example.internal
      insecure_skip_verify: false
      min_version: TLS12
~~~

- `ca_file` chứa trust anchors để xác minh **server certificate**.
- `server_name` xác minh danh tính DNS/SAN của server và thường được dùng trong handshake.
- `cert_file` + `key_file` tạo **client certificate identity** khi receiver yêu cầu mTLS.
- `insecure_skip_verify: false` giữ xác minh server. Không bật `true` để vượt lỗi chứng chỉ trong production.
- `cert_file` và `key_file` phải là cặp tương ứng; key private nên chỉ chủ sở hữu tiến trình đọc được.

Không dùng `tls_config.cert_file` chứa CA trust bundle; đó là **client certificate**. Ngược lại `ca_file` không phải private key.

### 4.5. So sánh các loại secret file

| Trường | File chứa | Dùng khi nào | Xung đột thường gặp |
| --- | --- | --- | --- |
| `basic_auth.password_file` | Mật khẩu Basic | Endpoint dùng Basic | Không dùng cùng `basic_auth.password` |
| `authorization.credentials_file` | Bearer/token string | Endpoint dùng Authorization header | Không dùng cùng `authorization.credentials` |
| `oauth2.client_secret_file` | OAuth client secret | Token endpoint client credentials | Không dùng cùng client_secret literal |
| `tls_config.ca_file` | PEM CA/bundle | Tin cậy server certificate | Không dùng cùng inline `ca` |
| `tls_config.cert_file` | PEM client certificate | mTLS | Không dùng cùng inline `cert` |
| `tls_config.key_file` | PEM client private key | mTLS | Không dùng cùng inline `key` |
| `http_headers.*.files` | Giá trị custom HTTP header | Chỉ khi endpoint thực yêu cầu | Không override headers Prometheus tự quản lý |

**Đúng file + đúng auth method + đúng endpoint** quan trọng hơn số lượng cơ chế xác thực bật lên. Một token đúng nhưng gắn vào host sai hoặc tenant sai vẫn trả 401/403.

### 4.6. Mỗi remote_write có thể có identity riêng

~~~yaml
remote_write:
  - name: primary
    url: https://metrics-primary.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/credentials/primary.token
  - name: disaster-recovery
    url: https://metrics-dr.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/credentials/dr.token
~~~

Mỗi receiver nên có credential tối thiểu với tenant và write permissions phù hợp. Không dùng một token có full admin rights cho mọi remote write destination. Nếu một receiver bị thu hồi token, tránh làm cả hai endpoint cùng mất khả năng nhận do shared identity không cần thiết.

## 5. Bảo vệ Prometheus Web/API

Prometheus có HTTP API và Web UI; không nên mở endpoints này ra Internet không có TLS, authentication và giới hạn mạng. Một số endpoints quản trị làm thay đổi trạng thái và cần kiểm soát riêng.

### 5.1. TLS và Basic Auth phía server

Một file `/etc/prometheus/web/web.yml` cho Prometheus Web server:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/web/tls.crt
  key_file: /etc/prometheus/web/tls.key
  min_version: TLS12

basic_auth_users:
  metrics_viewer: "$2b$12$REPLACE_WITH_REAL_BCRYPT_HASH"
~~~

Giá trị bcrypt chỉ là **placeholder**. `basic_auth_users` lưu **bcrypt hash**, không phải plaintext; đây không phải một cơ chế RBAC chi tiết cho từng PromQL query.

Một ví dụ khởi chạy khi files đã được mount:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web/web.yml \
  --web.listen-address=0.0.0.0:9090
~~~

Nếu có reverse proxy/Ingress/service mesh, xác minh chỗ kết thúc TLS và đường proxy → Prometheus. Không dùng Basic Auth qua HTTP plaintext trên mạng thiếu tin cậy.

### 5.2. Kiểm tra Web config và authenticated request

~~~bash
promtool check web-config /etc/prometheus/web/web.yml
~~~

`promtool check web-config` kiểm tra định dạng, không chứng minh trust chain hoặc client có thể đăng nhập. Kiểm tra HTTP status **không gửi credentials**:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out '%{http_code}\n' \
  --cacert /etc/monitoring/ca.crt \
  https://prometheus.example.internal/api/v1/status/buildinfo
~~~

HTTP 401 là kết quả hợp lý khi Web Basic Auth đã bật mà client không có credentials. Kiểm tra với password prompt trên máy được cấp quyền:

~~~bash
curl --cacert /etc/monitoring/ca.crt \
  --user metrics_viewer \
  https://prometheus.example.internal/api/v1/status/buildinfo
~~~

Không ghi mật khẩu trực tiếp sau `--user` trong command history. Không dùng `curl -k` để bỏ xác minh TLS. Nếu endpoint yêu cầu mTLS, cần `--cert`/`--key` và bảo vệ private key.

### 5.3. Web config khác scrape config

Tài liệu [HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) nêu file `--web.config.file` được đọc trên **mỗi HTTP request**, vì vậy cert/config thay đổi có thể được nhận mà không cần reload scrape config. Nhưng còn độ trễ projection, connection reuse, proxy và client caching; vẫn phải xác minh handshake mới.

**Không ngoại suy cơ chế Web config sang `scrape_configs`, `remote_write` hoặc `alerting`.** Đường reload từng loại khác nhau theo version/Operator.

### 5.4. Endpoints quản trị

- `--web.enable-lifecycle` cho phép reload/quit HTTP; giới hạn nghiêm ngặt người gọi.
- `--web.enable-admin-api` mở các API quản trị ảnh hưởng dữ liệu; không bật chỉ để tiện rotation.
- Bảo vệ query/metadata, `/metrics`, reload và UI theo threat model.
- Nếu cần nhiều vai trò, đặt SSO/OIDC/access proxy ở lớp phù hợp, không mặc định Web Basic Auth có row-level authorization.
- Không log Authorization headers, credentials hoặc bearer token trong URL query strings.

## 6. Quyền truy cập file secrets trên VM/container

### 6.1. Phân vùng thư mục

~~~text
/etc/prometheus/
  prometheus.yml                YAML không chứa secret literal
  credentials/
    checkout.token              chỉ tiến trình Prometheus đọc
    remote.token                chỉ tiến trình Prometheus đọc
    oauth-client-secret         chỉ tiến trình Prometheus đọc
    prometheus-client.key       client private key
  certs/
    platform-ca-bundle.pem      trust anchors
    prometheus-client.crt       public client cert
  web/
    web.yml                     bcrypt hash + TLS paths
    tls.crt                     public server cert
    tls.key                     server private key
~~~

File permissions phải khớp effective UID/GID, SELinux/AppArmor và volume ownership. Tránh chạy root hoặc chmod 777 để vượt lỗi permission.

Ví dụ admin tạo **thư mục rỗng** trên máy lab:

~~~bash
sudo install -d -m 0700 -o prometheus -g prometheus \
  /etc/prometheus/credentials
sudo install -d -m 0700 -o prometheus -g prometheus \
  /etc/prometheus/web
~~~

Không dùng `echo REAL_TOKEN > file`; bí mật có thể lưu trong shell history/log. Provision qua secret manager và ACL được phê duyệt.

### 6.2. Kiểm tra metadata, không in token

~~~bash
id prometheus
namei -l /etc/prometheus/credentials/checkout.token
stat -c '%a %U %G %n' \
  /etc/prometheus/credentials/checkout.token
stat -c '%a %U %G %n' \
  /etc/prometheus/credentials/prometheus-client.key
~~~

Kiểm tra quyền traverse thư mục cha, file owner, group, mode và symlink target. File 0400 do root sở hữu có thể không đọc được bằng user `prometheus`. Không giải quyết bằng quyền đọc cho tất cả users.

### 6.3. Cập nhật nhiều files cần đồng bộ revision

~~~text
Lấy credential revision mới -> ghi vùng staging an toàn
-> validate format và owner/mode
-> atomic replacement hoặc revision directory switch được hỗ trợ
-> trigger reload/refresh nếu cần
-> kiểm tra client dùng revision mới thành công
-> thu hồi credential cũ theo lịch
~~~

Đổi `cert_file` trước `key_file` có thể tạo khoảng mismatch. Atomic rename **một file** không bảo đảm cặp cert/key đồng bộ. Một ứng dụng giữ file descriptor cũ hoặc TLS connection cũ có thể tiếp tục dùng vật liệu cũ; phải kiểm chứng **kết nối mới**, không chỉ file timestamp.

## 7. Kubernetes Secrets: mount, projection, env và quyền đọc

### 7.1. Secret không phải mã hóa chỉ vì có base64

Ví dụ **chỉ dùng trong lab**:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-scrape-auth
  namespace: apps
type: Opaque
stringData:
  token: PLACEHOLDER_LAB_ONLY
~~~

Không commit token thật vào YAML. `stringData` sẽ được Kubernetes chuyển thành data trong Secret API; `data` được biểu diễn base64, **không phải ciphertext bảo mật**. Cần RBAC least privilege, etcd encryption at rest, audit/backup và secret manager/GitOps đúng chính sách.

### 7.2. Mount file qua Secret volume

Ví dụ một Pod **lab tự quản lý**, không patch StatefulSet Prometheus Operator:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-secret-consumer
  namespace: apps
spec:
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: credentials
          mountPath: /var/run/credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: checkout-scrape-auth
        defaultMode: 0400
~~~

Secret và Pod cùng namespace. `defaultMode: 0400` là ví dụ permission Unix; file ownership, UID/fsGroup và securityContext vẫn phải phù hợp để process đọc được.

### 7.3. Secret volume cập nhật theo cơ chế eventually consistent

Kubelet cập nhật Secret mounted volume sau một độ trễ phụ thuộc kubelet sync period, cache/watch và trạng thái node. Năm mốc khác nhau:

~~~text
T0  Secret API object đã đổi
T1  File mới có trong projected volume của Pod
T2  Controller/reloader/app nhận ra thay đổi
T3  Runtime thực sự dùng credential mới
T4  Kết nối/HTTP request mới xác thực thành công
~~~

**T0 không có nghĩa T4.** Phải xác minh được file projection/reloader/application behavior hoặc synthetic request không làm lộ secret.

### 7.4. `subPath` không hot-update

Kubernetes Secret volume mounted qua `subPath` **không nhận cập nhật tự động**:

~~~yaml
volumeMounts:
  - name: credentials
    mountPath: /etc/prometheus/checkout.token
    subPath: token
~~~

Nếu cần hot rotation, nên mount cả thư mục Secret/projected volume, tránh subPath; hoặc có kế hoạch rolling restart/recreate Pod theo quyền. Không chờ vô hạn một file subPath thay đổi.

### 7.5. Biến môi trường không hot-update

~~~yaml
env:
  - name: SCRAPE_TOKEN
    valueFrom:
      secretKeyRef:
        name: checkout-scrape-auth
        key: token
~~~

Giá trị đã inject trong container **không tự đổi** khi Secret thay data. Phải restart/recreate Pod hoặc dùng cơ chế dynamic refresh riêng. Không mặc định Prometheus YAML hỗ trợ expand biến môi trường cho mọi trường cấu hình.

### 7.6. Không xóa Secret đang được tham chiếu

Secret có `immutable: true` không thể thay dữ liệu tại chỗ; cần tạo tên revision mới và cập nhật refs. Với mutable Secret, việc xóa/tạo lại cùng tên có thể tạo khoảng không tồn tại hoặc lỗi mount. Giữ revision cũ trong thời gian overlap, không xóa trước khi xác minh các consumers đã chuyển.

## 8. Prometheus Operator: reference Secret và raw file mount khác nhau

### 8.1. ServiceMonitor dùng SecretKeySelector

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-secure
  namespace: apps
  labels:
    monitoring: enabled
spec:
  selector:
    matchLabels:
      app: checkout
  namespaceSelector:
    matchNames: [apps]
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      scheme: https
      authorization:
        type: Bearer
        credentials:
          name: checkout-scrape-auth
          key: token
      tlsConfig:
        ca:
          configMap:
            name: checkout-metrics-ca
            key: ca.crt
        serverName: checkout.apps.svc
        insecureSkipVerify: false
~~~

Lưu ý:

- `Prometheus.spec.serviceMonitorSelector` và `serviceMonitorNamespaceSelector` phải chọn ServiceMonitor CR này.
- `ServiceMonitor.spec.selector` chọn **Service labels**, không phải Pod labels.
- `endpoints.port` là tên **Service port**.
- Secret `checkout-scrape-auth` thuộc **cùng namespace `apps` với ServiceMonitor**, phải có key `token` và Operator đọc được.
- ConfigMap CA reference nằm ở namespace phù hợp theo API reference của CR.
- `authorization`, `basicAuth`, `bearerTokenSecret`, `oauth2` không dùng đồng thời trên một endpoint.
- Exporter thật phải phục vụ HTTPS với server certificate khớp `serverName` và trust CA.

Đây là manifest minh họa, không có Service, CA hay Secret thật đi kèm. Không triển khai production mà chưa kiểm chứng Operator/CRD version và chính sách tenancy.

### 8.2. ServiceMonitor dùng mTLS với Secret references

~~~yaml
spec:
  endpoints:
    - port: metrics
      scheme: https
      tlsConfig:
        ca:
          secret:
            name: metrics-ca
            key: ca.crt
        cert:
          secret:
            name: prometheus-client-tls
            key: tls.crt
        keySecret:
          name: prometheus-client-tls
          key: tls.key
        serverName: checkout.apps.svc
        insecureSkipVerify: false
~~~

`SafeTLSConfig` cho phép CA và client cert qua Secret/ConfigMap, còn private key qua `keySecret`. Cặp cert/key phải match. Server phải trust client CA và áp authorization tới đúng identity; mTLS thành công **không tự động chứng minh quyền scrape**.

### 8.3. `Prometheus.spec.secrets` mount files cho Prometheus

Nếu một cấu hình HTTP client có `credentials_file` hoặc `key_file` cụ thể, API Operator hỗ trợ danh sách Secrets **cùng namespace Prometheus CR**:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  secrets:
    - remote-write-credentials
    - scrape-client-certs
~~~

Operator gắn các Secrets này vào Prometheus Pod theo path được tài liệu mô tả:

~~~text
/etc/prometheus/secrets/remote-write-credentials/...
/etc/prometheus/secrets/scrape-client-certs/...
~~~

Ví dụ Secret `remote-write-credentials` có key `token`:

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-credentials/token
~~~

**Phân biệt hai cơ chế:**

| Cơ chế | Secret ở namespace nào? | Ai xử lý? |
| --- | --- | --- |
| `ServiceMonitor.authorization.credentials` | Namespace chứa ServiceMonitor | Operator giải reference trong quá trình tạo config |
| `ServiceMonitor.tlsConfig.keySecret` | Namespace chứa ServiceMonitor | Operator chuyển reference TLS |
| `Prometheus.spec.secrets` | Namespace của Prometheus CR | Operator mount Secret volume; Prometheus đọc theo path |
| Pod tự mount Secret thủ công | Namespace Pod | Workload/secret controller tự quản lý |

Không sửa tay StatefulSet/Secret do Operator tạo; thao tác đúng CR, Secret source hoặc Helm values dưới quyền owner.

### 8.4. Chẩn đoán Secret reference mà không in giá trị

~~~bash
kubectl -n apps get servicemonitor checkout-secure -o yaml
kubectl -n apps get secret checkout-scrape-auth \
  -o jsonpath='{.metadata.name} {.metadata.resourceVersion}'
kubectl -n apps get secret checkout-scrape-auth -o json \
  | jq -r '.data | keys[]'

kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n monitoring get secret remote-write-credentials \
  -o jsonpath='{.metadata.name} {.metadata.resourceVersion}'
~~~

Các lệnh này tập trung metadata/keys, không in values. Đừng chạy `kubectl get secret -o yaml` và chuyển toàn bộ nội dung vào ticket. ResourceVersion thay đổi mới xác minh T0, chưa chứng minh file projection, reload và HTTP 2xx.

### 8.5. Không giả định Secret change luôn tự reload

Một SecretKeySelector có thể cần Operator reconcile generated config khi data/references thay đổi; raw file mount có thể được kubelet projection tự cập nhật. Runtime Prometheus/HTTP client phải dùng credential mới theo semantics version/implementation.

Trình tự kiểm tra:

1. Secret ở đúng namespace/key, format và owner.
2. Operator watch/reconciliation Events/logs không báo lỗi.
3. Generated config có job/reference và mounted paths đúng.
4. Config-reloader/Prometheus reload thành công **nếu đường cấu hình cần reload**.
5. HTTP scrape hoặc remote write đã trả 2xx với credential mới.
6. Quan sát mỗi replica/shard, không chỉ một Pod.

**Không chỉnh tay Secret `prometheus-NAME`** do Operator sinh; có thể bị ghi đè và tạo config drift.

## 9. Rotation: thiết kế theo vòng đời thay vì thao tác thay một file

### 9.1. Vì sao một thao tác "đổi token" không đủ?

Hệ thống có nhiều bản Prometheus, ServiceMonitors, Alertmanager và remote write senders có thể dùng **cùng một secret revision** vào những thời điểm khác nhau. Khi source secret đổi, mỗi consumer có độ trễ reconcile, volume propagation, cache và reload khác nhau.

Một cách nghĩ an toàn:

~~~mermaid
flowchart LR
    A["Cấp revision mới"] --> B["Server chấp nhận cả old + new"]
    B --> C["Phân phối cho client / Pod / Operator"]
    C --> D["Xác minh file, reload, 2xx, throughput"]
    D --> E{"Đủ mọi consumers?"}
    E -->|"Không"| F["Giữ overlap / rollback"]
    F --> C
    E -->|"Có"| G["Thu hồi old"]
    G --> H["Audit + chứng minh old bị từ chối"]
~~~

Các bước:

1. **Inventory:** liệt kê mọi consumers, namespaces, tenants, paths và owner.
2. **Issue:** phát hành credential mới có scope tối thiểu, thời hạn phù hợp.
3. **Prepare acceptance:** server/identity provider/receiver **chấp nhận đồng thời old/new** nếu sản phẩm hỗ trợ.
4. **Distribute:** cập nhật Secrets/files qua secret manager, không paste vào chat/CI.
5. **Activate:** chạy reload hoặc rolling restart **chỉ khi cần** theo semantics config và Pod.
6. **Verify:** kiểm tra HTTP requests mới, target `up`, remote write, alerts, lags và query data.
7. **Revoke:** chỉ thu hồi old sau khi toàn bộ consumers chuyển, trừ rotation khẩn cấp do bị lộ.
8. **Post-check:** xác minh old bị từ chối trong kiểm thử được phép, không còn stale credentials hay unexpected gaps.

Nếu server chỉ cho **một credential duy nhất**, chuẩn bị chuyển đổi có phối hợp và một cửa sổ gián đoạn nhỏ/rollback; **không giả vờ có dual-token overlap khi backend không hỗ trợ**.

### 9.2. Ma trận thứ tự thay đổi

| Thứ cần rotate | Trước khi chuyển client | Chuyển bên nào trước? | Rủi ro khi làm ngược |
| --- | --- | --- | --- |
| Bearer/API token | Server/IdP chấp nhận token mới | Chuyển client, verify, rồi revoke old | 401, mất scrape/remote writes |
| Basic password | Backend hỗ trợ dual users/passwords hoặc staging route | Cấp user/pass mới, switch, revoke old | 401 trên target/receiver |
| OAuth client secret | IdP cho phép nhiều client secrets trong overlap | Cập nhật client secret file + token acquisition test | Không lấy được token mới sau khi cache hết hạn |
| Server leaf certificate | Client trust chain hiện tại đã hợp lệ với cert mới | Server thay cert/key cặp đồng bộ | x509 unknown CA/SAN mismatch |
| CA rotation | Client trust **old + new** trong overlap | Phân phối trust trước khi server đổi leaf | Toàn bộ scrapers từ chối TLS |
| mTLS client cert/key | Receiver trust/allow identity mới trước | Client đổi cert/key, verify mTLS, thu hồi old | TLS handshake rejected |
| Prometheus Web bcrypt password | Web server có cả old/new accounts hoặc cutover plan | Phân phối client credentials, đổi web.yml | Grafana/API queries 401 |
| Alertmanager webhook token | Webhook receiver chấp nhận new | Alertmanager đổi config, verify notification | Alerts firing nhưng không notify |

### 9.3. Token TTL và điểm bắt đầu rotation

Giả sử token hết hạn sau 90 ngày, secret propagation và change window tối đa 2 ngày. Không đợi ngày 89. Hãy quyết định **rotation lead time** từ:

~~~text
Lead time >=
  thời gian phát hành
+ thời gian phê duyệt/triển khai
+ thời gian quan sát mọi consumers
+ thời gian rollback
+ dự phòng cho ngày nghỉ/IdP outage
~~~

Không có một số ngày mặc định đúng cho mọi tổ chức; token TTL, quy định bảo mật, business criticality và release cadence quyết định.

### 9.4. Rotation khẩn cấp khác kế hoạch định kỳ

Khi credential nghi bị lộ, security team có thể phải thu hồi ngay và **không thể giữ overlap**, chấp nhận gián đoạn có kiểm soát. Runbook cần:

- Kiểm soát truy cập đã bị chiếm.
- Thu hồi/cô lập identity bị lộ.
- Phát hành và phân phối credential mới qua kênh an toàn.
- Giám sát khoảng thiếu dữ liệu và backlog.
- Điều tra logs/audit/scope của credential lộ.
- Thông báo owner, SLA/RPO và những hệ thống có thể bị ảnh hưởng.

Không sao chép token mới vào trang incident công khai; nếu cần bằng chứng, ghi **ID/version/fingerprint phi nhạy cảm**.

## 10. Runbook: luân chuyển Bearer token cho target HTTPS

Giả định exporter ở `https://checkout.apps.svc:8443/actuator/prometheus` được scrape bởi hai Prometheus replicas, đều dùng một Secret được ServiceMonitor tham chiếu. Không sử dụng các lệnh dưới đây với production nếu chưa có quyền/change plan.

### Bước 1 — Lập bản đồ scope

Ghi:

~~~text
Target ServiceMonitor: apps/checkout-secure
Secret: apps/checkout-scrape-auth, key token
Exporter authentication authority:
Prometheus CRs chọn monitor:
Prometheus Pods/replicas/shards:
Current token ID and expiry:
New token ID and expiry:
Acceptance overlap:
Rollback owner:
Last known successful scrape:
~~~

Không ghi **giá trị token** vào inventory.

### Bước 2 — Kiểm tra baseline

Tại Prometheus backend query:

~~~promql
up{job=~".*checkout.*"}
~~~

~~~promql
scrape_duration_seconds{job=~".*checkout.*"}
~~~

~~~promql
scrape_samples_scraped{job=~".*checkout.*"}
~~~

Nhãn `job` sinh từ ServiceMonitor có thể mang dạng khác; không copy regex vào alert production mà chưa xem actual target labels.

Kiểm tra Targets UI cho HTTP error và version của generated config, không mở public UI để debug.

### Bước 3 — Đảm bảo server chấp nhận token mới

IdP/exporter/gateway phải có cách chấp nhận new token (cùng lúc old nếu hỗ trợ). Test một request mới **từ môi trường được phép**, với credentials được cung cấp qua file secret manager, không in token:

~~~bash
curl --fail --silent --show-error \
  --cacert /secure/ca.pem \
  --config /secure/curl-credentials.conf \
  https://checkout.apps.svc:8443/actuator/prometheus \
  --output /dev/null
~~~

**Cảnh báo:** file `/secure/curl-credentials.conf` phải được secret manager chuẩn bị trên host lab/trusted client, với cú pháp curl config phù hợp cho bearer authentication (chẳng hạn `oauth2-bearer`), quyền đọc hạn chế và không có trong Git/log. Dùng `--config` để không đưa token vào đối số dòng lệnh. Kiểm thử end-to-end bằng Prometheus canary scraper đã tham chiếu Secret thường thích hợp hơn khi có nhiều người dùng trên host.

### Bước 4 — Chuyển một replica/canary trước

Trong Kubernetes, nếu A/B cùng ServiceMonitor CR và Operator cùng reconcile, cập nhật Secret có thể ảnh hưởng **cả hai đồng thời**. Muốn thật sự canary phải chuẩn bị **hai monitors, hai secret references hoặc phân đoạn replica ownership** theo kiến trúc, không giả định việc patch một Secret dùng chung sẽ chỉ thay một Pod.

- Chuẩn bị Secret mới qua controller/KMS/ExternalSecret.
- Nếu rollout theo revision name, đổi reference trong ServiceMonitor.
- Quan sát Operator reconcile và mounted/generated config.
- Quan sát target scrape và metrics từ mỗi replica.
- Tiếp tục các consumers còn lại sau khi canary khỏe.

### Bước 5 — Kiểm chứng end-to-end

Chỉ kết luận chuyển thành công khi:

- Có HTTP 2xx trên mỗi target cần thiết (hoặc `up=1` liên tục theo SLO).
- Không còn lỗi 401/403 sau chu kỳ scrape mới.
- `scrape_samples_scraped` và một metric nghiệp vụ vẫn được ingest.
- Nếu scrape qua HTTPS, TLS chain và SAN hợp lệ.
- Không bị relabel drop targets/labels ngoài ý muốn.
- Tất cả Prometheus replicas/shards đã cập nhật, không chỉ một.
- Token cũ chưa bị thu hồi trước khi xác minh toàn bộ.

### Bước 6 — Thu hồi old và theo dõi

Sau khi mọi consumers đã chuyển, revoke old trong IdP/exporter theo quyền. Kiểm tra old credential **không còn hoạt động** bằng bài test được kiểm soát và không in token. Theo dõi lỗi 401, scrape missing và downstream Grafana/alerts trong giai đoạn sau cutover. Ghi lại token ID, actor, timestamp và xác nhận không có mất mẫu.

## 11. Luân chuyển token remote_write và OAuth2

### 11.1. Tại sao remote write khó phát hiện hơn target scrape?

Một target `up=1` chỉ chứng minh Prometheus **scrape thành công**. Nó không chứng minh remote receiver đã ingest. Khi token remote_write hết hạn, Prometheus có thể tiếp tục local scrape/TSDB, trong khi receiver trả 401/403 và nhiều samples không được resend nếu lỗi được xem là nonrecoverable.

### 11.2. Những chỉ số cần xem

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_dropped_total[5m])
~~~

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Tên và labels có thể khác giữa Prometheus versions và sample types. Check `/metrics` của tiến trình thực. `samples_pending` là queue memory samples, **không phải toàn bộ WAL backlog**. Timestamp lag tăng cũng có thể do không có input samples mới; cần đặt cạnh append rate/receiver ingest.

### 11.3. Cutover remote token

1. Phát hành token mới đúng tenant, chỉ quyền **metrics write**.
2. Receiver chấp nhận cả old/new (nếu hỗ trợ), không tạm nâng token lên admin.
3. Đổi Secret/file ở sender, trigger reload/refresh theo runtime.
4. Kiểm tra **successful send throughput** và timestamps trên receiver.
5. Xác minh backlog giảm, không còn permanent failures.
6. Với hệ thống HA, theo dõi từng replica và remote name, HA tracker nếu có.
7. Revoke old khi dữ liệu đến đúng tenant và queries remote có samples mới.
8. Đối soát khoảng cutover nếu đã có failure/drop.

**Quan trọng:** HTTP 401/403 thường không tự retry như 5xx. Sửa credentials không tự khôi phục mẫu **đã bị drop**; cần phân tích WAL window và backfill riêng nếu backend hỗ trợ.

### 11.4. OAuth2: access token cache và client-secret rotation

Với `oauth2.client_secret_file`, client lấy access token từ `token_url`. Khi đổi client secret:

- Đảm bảo IdP vẫn chấp nhận client cũ tới khi consumers chuyển (nếu chính sách cho phép).
- Kiểm tra client có lấy **token mới** bằng secret mới, không chỉ tiếp tục dùng access token cache còn hạn.
- Quan sát lỗi ở token endpoint riêng với lỗi receiver HTTP auth.
- Kiểm tra CA và TLS tới token endpoint, proxy và DNS.
- Xem scopes/tenant identity; 2xx từ token endpoint không bảo đảm receiver cho phép ghi đúng tenant.
- Không nhầm OAuth client secret với access token; chúng có TTL/rotation khác nhau.

Nếu client chưa reread file mới, một token cũ còn cache có thể che lỗi rotation tới lúc access token hết hạn. Duy trì overlap/monitor lâu hơn ít nhất một chu kỳ token refresh có ý nghĩa theo policy.

### 11.5. Remote write có thể có nhiều đích

Nếu có primary và DR endpoints, không dùng một aggregate `sum(samples_failed_total)` rồi bỏ nhãn `remote_name` khi điều tra. Một receiver healthy có thể che receiver còn lại bị 401.

Mỗi endpoint phải có identity, Secret path, expiry alert và receiver-side validation riêng; không thu hồi chung credential trên hai destinations nếu có thể dùng hai identity được phân quyền.

## 12. Luân chuyển chứng chỉ TLS: server leaf, CA bundle và client mTLS

### 12.1. Bộ ba phải hiểu rõ

| Thành phần | Được dùng để | Nơi phân phối |
| --- | --- | --- |
| Server leaf cert + server private key | Server chứng minh hostname và quyền sở hữu key | Exporter, ingress, receiver, Prometheus Web, Alertmanager server |
| Trust CA bundle | Client quyết định cert server có đáng tin | Prometheus/Grafana/Alertmanager/các clients |
| Client leaf cert + client private key | Client chứng minh danh tính cho server yêu cầu mTLS | Prometheus outbound hoặc Grafana/other client |
| Client CA/trust + authorization policy | Server xác minh và **cho phép** client identity | Exporter/receiver/Prometheus Web nếu mTLS |

Một chain có thể gồm leaf + intermediate CA; không nhầm intermediate chain với root trust. SAN (Subject Alternative Name) của leaf server phải khớp DNS/IP mà client kết nối hoặc server_name được cấu hình. Common Name không phải thay thế đáng tin cho SAN trong TLS hiện đại.

### 12.2. Thay server leaf cert khi CA giữ nguyên

Khi cert mới do **cùng CA hiện được clients trust** cấp và SAN/identity không đổi:

1. Cấp chứng chỉ mới có SAN, EKU serverAuth và validity hợp lệ.
2. Phân phối cert + private key **đúng cặp**, cùng revision.
3. Đảm bảo server TLS handler load revision mới (hot-read, reload hoặc rolling restart).
4. Test TLS handshake **mới** từ client vantage tương tự Prometheus.
5. Kiểm tra `up=1`/remote write 2xx không gián đoạn.
6. Thu hồi/xóa key cũ theo PKI policy sau khi xác minh; nếu key cũ bị lộ, security incident procedure ưu tiên.

Nếu server dùng reverse proxy/service mesh termination, thay cert ở **điểm kết thúc TLS thật** chứ không chỉ sửa Secret trong Pod ứng dụng.

### 12.3. Thay CA phải trust trước rồi mới đổi leaf

Đây là tình huống dễ gây outage diện rộng:

~~~mermaid
flowchart TD
    C1["Client trust old CA"] --> C2["Distribute CA bundle: old + new"]
    C2 --> C3["Verify all Prometheus replicas trust both"]
    C3 --> S1["Server switches to cert signed by new CA"]
    S1 --> V["Check TLS/SAN/mTLS + 2xx"]
    V --> R["Remove old CA from client trust after overlap"]
~~~

**Thứ tự an toàn:** trust mới được triển khai tới clients **trước** khi server dùng leaf ký bởi CA mới. Nếu server đổi CA trước, Prometheus có thể lập tức báo `x509: certificate signed by unknown authority` trên toàn bộ targets hoặc remote endpoints.

Khi dùng CA bundle kết hợp, phải theo dõi size, đường dẫn `ca_file`, quyền đọc và liệu ứng dụng đã reload bundle mới chưa. Không để old CA còn trusted vô hạn nếu nó cần được ngừng tin cậy.

### 12.4. Thay mTLS client cert/key

Thứ tự khác với server CA:

1. Receiver/exporter bổ sung khả năng **trust client CA mới** và authorization policy chấp nhận client identity mới.
2. Client phát hành/cài cặp `cert_file/key_file` mới đồng bộ.
3. Xác minh TLS handshake + tầng authorization/business endpoint trả 2xx.
4. Sau khi tất cả scrapers/replicas hoàn tất, ngừng chấp nhận cert/identity cũ.
5. Cập nhật CA trust/CRL/OCSP nếu PKI policy hỗ trợ và xác minh revocation.

mTLS handshake thành công **không tự chứng minh** client được phép truy cập metrics. Server có thể yêu cầu SAN/SPIFFE identity, service account mapping hoặc ACL riêng.

### 12.5. Lệnh kiểm tra PEM và hạn dùng không in private key

Đọc public certificate file trong môi trường được cấp quyền:

~~~bash
openssl x509 -in /secure/certs/metrics-server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Kiểm tra certificate còn hiệu lực đủ lâu, ví dụ còn hơn 30 ngày:

~~~bash
openssl x509 -in /secure/certs/metrics-server.crt \
  -checkend 2592000 -noout
~~~

`2592000` giây = 30 ngày. Exit status khác 0 nghĩa cert sẽ hết hạn trước ngưỡng hoặc file/format lỗi; cần phân biệt qua stderr. Chỉ xem certificate file (không phải private key). Không paste PEM key và không in `openssl pkey -text` vào logs.

Kiểm tra chain/hostname với CA được cấp phép:

~~~bash
openssl verify \
  -CAfile /secure/certs/platform-ca.pem \
  -verify_hostname metrics.example.internal \
  /secure/certs/metrics-server.crt
~~~

Đây là kiểm tra trên file: nếu server cần gửi intermediate certs mà file chỉ có leaf, phải có chain đúng theo OpenSSL/PKI environment. Test handshake thực còn cần network.

### 12.6. Kiểm tra handshake từ client vantage

~~~bash
openssl s_client \
  -connect metrics.example.internal:443 \
  -servername metrics.example.internal \
  -CAfile /secure/certs/platform-ca.pem \
  -verify_return_error </dev/null
~~~

Lệnh hiển thị chain/public certificates và trạng thái verify, **không cần private key** khi server không yêu cầu mTLS. Nếu mTLS bắt buộc, kiểm tra bằng test client được cấp cert/key trong môi trường lab và bảo vệ quyền file. Không dùng `-verify 0` hoặc `insecure_skip_verify: true` làm giải pháp production.

Lưu ý lệnh s_client có thể kết nối thành công TCP/TLS nhưng HTTP API vẫn trả 401/403 do application-level authorization. Cần kiểm tra cả hai tầng.

### 12.7. Những lỗi cert điển hình

| Lỗi | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `certificate signed by unknown authority` | Client chưa trust issuing CA/intermediate | Phân phối CA bundle đúng, reload |
| `certificate is valid for X, not Y` | SAN/host/server_name sai | Cấp cert đúng SAN; sửa endpoint identity |
| `certificate has expired or is not yet valid` | Cert quá hạn hoặc clock skew | Cấp cert mới; kiểm tra NTP |
| `tls: bad certificate` | Cert/key mismatch hoặc client cert không được server trust | Kiểm tra cả hai sides, CA và EKU |
| `remote error: tls: handshake failure` | TLS version/cipher/mTLS policy không tương thích | So min/max versions và policy |
| TLS handshake OK, HTTP 403 | Identity được xác minh nhưng thiếu quyền | Sửa ACL/tenant/token/role, không tắt TLS verify |
| Một replica OK, một replica FAIL | Secret projection/reload/config khác revision | Kiểm tra từng Pod, mounted paths và cert fingerprint |

## 13. Alertmanager và notification secrets

### 13.1. Hai đường kết nối cần bảo vệ riêng

~~~text
Prometheus -> Alertmanager HTTPS API
Alertmanager -> Email/Slack/PagerDuty/Webhook endpoint
~~~

Prometheus có cấu hình authentication/TLS khi gửi alerts tới Alertmanager. Alertmanager lại có credentials riêng khi gửi notification. Một hệ thống có thể đánh giá alert **Firing** bình thường nhưng không gửi notification do webhook token hết hạn.

### 13.2. Prometheus gửi alerts qua HTTPS tới Alertmanager

Ví dụ Prometheus:

~~~yaml
alerting:
  alertmanagers:
    - scheme: https
      static_configs:
        - targets:
            - alertmanager-1.internal:9093
            - alertmanager-2.internal:9093
      tls_config:
        ca_file: /etc/prometheus/certs/alertmanager-ca.pem
        server_name: alertmanager.internal
      basic_auth:
        username: prometheus-alert-sender
        password_file: /etc/prometheus/credentials/alertmanager.password
~~~

Đây là một ví dụ, cần xác minh server cert SAN trùng `server_name` và port/paths thật. Nếu Alertmanager HA có nhiều peers, Prometheus nên gửi tới **tất cả instances** theo hướng dẫn HA thay vì một LB chọn một peer ngẫu nhiên.

### 13.3. Notification receiver credentials khác Prometheus scrape credentials

Alertmanager configuration cho phép HTTP client auth và TLS trên nhiều notification integrations (ví dụ webhook). Các trường như `basic_auth.password_file` và `authorization.credentials_file` có thể áp dụng tùy integration/version, không phải tất cả receivers đều nhận cùng cấu trúc.

Ví dụ cấu hình một webhook receiver **chỉ trong lab**:

~~~yaml
route:
  receiver: lab-webhook

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: https://alerts.example.internal/receive
        http_config:
          authorization:
            type: Bearer
            credentials_file: /etc/alertmanager/secrets/webhook.token
          tls_config:
            ca_file: /etc/alertmanager/certs/platform-ca.pem
~~~

Tránh lưu webhook URL chứa token trong path/query string, vì URL có thể xuất hiện trong logs hoặc screenshots. Dùng Secret file có vòng đời/ownership rõ ràng và xác minh Alertmanager sẽ đọc file mới sau rotation theo version/manager.

### 13.4. Alertmanager HA: rotation phải đến đủ peers

Nếu có ba Alertmanager replicas:

- Mỗi peer có TLS/server identity riêng hoặc cert hợp lệ với hostname.
- Credentials route/receiver phải đúng trên **tất cả peers**.
- Rotation phải đảm bảo không có peer giữ token cũ sau khi receiver thu hồi.
- Network partition có thể gây duplicate notifications; không nhầm với lỗi credential.
- Tách failures ở Prometheus → Alertmanager và Alertmanager → downstream; kiểm tra logs và metrics cả hai đường.

### 13.5. Validate và reload

~~~bash
amtool check-config /etc/alertmanager/alertmanager.yml
~~~

Cần dùng `amtool` tương thích Alertmanager version. Lệnh này kiểm tra cấu hình, không chắc nội dung Secret file mới đã được mọi peer load hoặc webhook sẽ 2xx. Alertmanager có reload semantics riêng (SIGHUP/lifecycle theo cấu hình) và Web TLS config cũng có cơ chế reload; không tự áp quy tắc của Prometheus scrape.

## 14. Giám sát vòng đời secret, chứng chỉ và failure rate

### 14.1. Giám sát kết quả thay vì chỉ xem file được sửa

Các tín hiệu end-to-end:

| Trục | Metrics/nguồn | Dấu hiệu sau rotation |
| --- | --- | --- |
| HTTP scrape | `up`, Targets Last Error, `scrape_samples_scraped` | 401/403/x509/timeout; missing data |
| Remote write | pending/retried/failed/dropped, highest sent timestamp | Failed hoặc lag tăng |
| Rule evaluation | rule evaluation failures và active rules | Rules không load hoặc data source vắng |
| Alert delivery | Alertmanager notifications failed counters/logs | Alerts firing nhưng không notify |
| TLS certificate expiry | Probe/cert-exporter metric do team triển khai | Cert gần hết hạn, SAN/chain sai |
| Secret propagation | Kubernetes Secret resourceVersion, mount/rollout state | API updated nhưng Pod chưa dùng |
| Prometheus reload | `prometheus_config_last_reload_successful` | Reload failure, config vẫn cũ |
| Operator reconcile | Operator Events/logs/reconcile metrics | SecretKeySelector thiếu key hoặc quyền |

Một số tên metrics phụ thuộc phiên bản. Phải kiểm tra `/metrics` thực tế trước khi viết alert production.

### 14.2. PromQL phát hiện scrape lỗi và thiếu target

~~~promql
up{job="checkout"} == 0
~~~

~~~promql
absent_over_time(up{job="checkout",instance="checkout-a:8443"}[5m])
~~~

`up=0` chỉ cho biết **active target scrape thất bại**; nếu monitor bị drop khỏi discovery hoặc tất cả target labels thay đổi, expression có thể **không có series**. `absent_over_time` kiểm tra selector cụ thể vắng cả cửa sổ, không thay thế expected-target inventory toàn hệ thống.

### 14.3. PromQL remote write lag và permanent errors

~~~promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

~~~promql
sum by(remote_name) (
  increase(prometheus_remote_storage_samples_failed_total[10m])
)
~~~

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
~~~

Nếu `remote_name` không tồn tại ở version đang chạy, nhóm theo nhãn thật; đừng tạo output rỗng rồi hiểu nhầm không có errors. Lag có thể tăng khi nguồn không tạo samples mới, cần ghép với append rate/incoming samples.

### 14.4. Expiry alert dùng metric có nguồn đáng tin

Một cert-monitor/exporter được nhóm vận hành triển khai có thể cung cấp:

~~~text
monitoring_tls_certificate_not_after_timestamp_seconds{
  endpoint="metrics.example.internal:443"
} 1790000000
~~~

Đây là **metric tự đặt tên minh họa, không phải Prometheus builtin**, timestamp cũng chỉ minh họa.

Alert khi còn dưới 14 ngày:

~~~promql
monitoring_tls_certificate_not_after_timestamp_seconds - time()
  < 14 * 24 * 3600
~~~

Nếu exporter/metric biến mất, expression cũng có thể không báo; cần alert cho missing inventory và probe health. Nếu có chứng chỉ cho nhiều endpoints, labels phải khớp expected services/tenants và không đưa token/cert private key vào labels.

### 14.5. SLO cho rotation

Một chương trình rotation nên đo:

- % credentials đổi trước hạn với buffer đủ.
- % endpoints/replicas dùng revision mới trước khi revoke old.
- Số scrape failures và failed remote write samples do rotation.
- Thời gian từ Secret API update tới validated HTTP 2xx ở consumer cuối.
- Số cert còn hạn dưới ngưỡng và số lần x509 failure.
- Notification delivery success trong khoảng Alertmanager credential cutover.
- Có audit/rollback plan và bằng chứng revocation cho mỗi credential.

Rotation thành công khi **chức năng được bảo vệ còn hoạt động**, không chỉ khi Secret API resourceVersion thay đổi.

## 15. Runbook: sau đổi Secret/cert, targets DOWN hoặc remote write lỗi

### 15.1. Ghi phạm vi và tránh lộ bí mật khi điều tra

Lập một bảng incident:

~~~text
Incident start:
Affected Prometheus replica/shard:
Scrape job / remote endpoint / Alertmanager route:
Kubernetes cluster, namespace, Secret name + key (KHÔNG có value):
Secret revision / non-sensitive credential ID:
Certificate serial / issuer / notAfter (không có private key):
Change/rotation timestamp:
Observed HTTP status or TLS error:
Last successful scrape / remote send / alert delivery:
Expected overlap old/new:
Rollback owner and procedure:
~~~

Tuyệt đối không gửi nguyên `kubectl get secret -o yaml`, bearer token, password, private key hoặc full env dump vào incident channel. Ghi correlation ID, fingerprint/serial phi nhạy cảm và metadata thay thế.

### 15.2. Bước 1 — Xác định lỗi ở scrape, remote, Web hay notification

| Bằng chứng | Nghi ngờ ưu tiên | Không nên làm |
| --- | --- | --- |
| Target `up=0` và HTTP 401 | Bearer/basic credential hoặc auth realm sai | Bật `insecure_skip_verify` |
| Target `up=0` và HTTP 403 | Identity đúng nhưng thiếu quyền/tenant, hoặc server từ chối | Tự cấp quyền admin rộng hơn |
| `x509 unknown authority` | CA/intermediate bundle sai hoặc chưa reload | Bỏ TLS verification |
| `x509 valid for X not Y` | Server SAN/hostname mismatch | Đặt `server_name` tùy tiện cho qua |
| TLS bad certificate | mTLS cert/key, server trust hoặc EKU | Tạo key không quản trị |
| `up=1` nhưng remote write failed tăng | Remote receiver credentials/tenant | Chỉ sửa ServiceMonitor token |
| Prometheus Web/UI trả 401 | Web Basic Auth/proxy credentials | Mở public port không auth |
| Alert firing nhưng không notify | Alertmanager → webhook token/network | Sửa PromQL không liên quan |
| Một Pod OK, một Pod fail | Secret projection/reloader/rollout không đồng đều | Revoke old trước khi hai Pods cập nhật |
| Sau đổi Secret không thay gì | Env var, subPath, mounted path hoặc consumer không reload | Chờ vô hạn, không đo T0–T4 |

HTTP 429/5xx là nhóm khác: receiver quota hoặc outage tạm, không mặc định là token sai. Xem actual response/headers/logs có redaction.

### 15.3. Bước 2 — Secret object và nơi consumer đang trỏ

Ở Kubernetes, read-only:

~~~bash
kubectl -n apps get secret checkout-scrape-auth \
  -o jsonpath='{.metadata.name} {.metadata.resourceVersion}'
kubectl -n apps get secret checkout-scrape-auth -o json \
  | jq -r '.data | keys[]'
kubectl -n apps get servicemonitor checkout-secure -o yaml
kubectl -n monitoring get prometheus k8s -o yaml
~~~

Xác định:

- Namespace của SecretKeySelector có đúng không?
- Secret có key `token`, `tls.crt`, `tls.key` hoặc `ca.crt` theo reference không?
- CR monitor có được Prometheus chọn không?
- Nếu dùng `spec.secrets`, mount path có đúng không?
- Có `subPath`, env var hoặc Secret immutable ngăn cập nhật không?
- Operator có quyền đọc Secret và reconcile không?

Đọc Secret names/keys không chứng minh payload đúng; để xác minh nội dung có thể dùng một tool checker trong **container/trusted environment** mà không in secret, hoặc so fingerprint/serial được phê duyệt. Không dựng debug endpoint trả lại token.

### 15.4. Bước 3 — Đối chiếu generated config và runtime

Với Prometheus Operator, Secret `prometheus-NAME` thường chứa generated config dưới key `prometheus.yaml.gz`. Có thể so **job name và file paths** mà không trích các giá trị bí mật ra ticket. Thực tế cần kiểm tra Operator Events/logs nếu Secret reference invalid, sau đó config-reloader/reload metrics.

Ở Prometheus:

~~~promql
prometheus_config_last_reload_successful
~~~

Và trên Web API được bảo vệ:

~~~text
GET /api/v1/status/config
GET /api/v1/targets
GET /api/v1/rules
~~~

API status/config có thể che secrets, nhưng người vận hành vẫn phải **coi output cấu hình là thông tin có kiểm soát**, không gửi công khai. Reload successful không chứng minh target xác thực được; vẫn cần kiểm tra HTTP 2xx và dữ liệu metrics thực.

### 15.5. Bước 4 — Kiểm tra TLS mà không tắt xác minh

Từ đúng client network vantage:

~~~bash
openssl s_client \
  -connect metrics.example.internal:443 \
  -servername metrics.example.internal \
  -CAfile /secure/ca/receiver-bundle.pem \
  -verify_return_error </dev/null
~~~

Nếu verify thất bại, xem cert chain, SAN, issuer, validity/NTP và trust path. Khi có ingress/service mesh, kiểm tra hostname/port server **thực sự** được Prometheus dùng, không chỉ cert ở application Pod.

Nếu TLS thành công nhưng HTTP 401/403, chuyển sang auth/tenant/RBAC. Chưa cần đổi CA nữa.

### 15.6. Bước 5 — Xử lý theo loại lỗi

| Trường hợp | Hành động khuyến nghị |
| --- | --- |
| Old token revoked quá sớm | Giữ receiver chấp nhận old tạm thời nếu security policy cho phép; hoặc chuyển nhanh new trên tất cả consumers |
| New token có sai scope | Cấp identity/scope đúng quyền tối thiểu; kiểm tra tenant |
| Kubelet chưa update volume | Xác minh T1, kubelet health; kiểm tra mount không phải subPath |
| Env var chứa old token | Rolling restart/recreate đúng workloads theo change procedure |
| Config-reloader không hoạt động | Xem log/volume/reload status, sửa controller thay vì patch generated config |
| OAuth2 lấy token thất bại | Kiểm tra IdP availability, client secret, scopes, token URL TLS |
| Server leaf đổi CA trước client | Khôi phục trust old+new rồi đổi leaf theo trình tự |
| mTLS cert/key mismatch | Cấp lại cặp đúng revision, thay đồng bộ |
| Remote 401 đã drop samples | Đối soát WAL/failed/drop, xét backfill được hỗ trợ nếu cần |
| Web/API lost access | Dùng break-glass channel đã phê duyệt; không mở unauthenticated public endpoint |
| Alertmanager webhook 403 | Sửa notification credential/receiver ACL; kiểm tra cả Alertmanager peers |

### 15.7. Bước 6 — Đối soát data loss và RPO

Sau khi service 2xx:

1. Xem scrape targets có `up=1` trong ít nhất nhiều chu kỳ liên tiếp.
2. Xem metrics nghiệp vụ vẫn được ingest, không chỉ internal `up`.
3. Với remote write, xem successful send timestamps, failed/dropped samples và backlog.
4. Truy vấn receiver trong khoảng trước/during/sau rotation, cùng tenant/labels.
5. Ghi rõ đâu là **scrape gap** (sample chưa bao giờ tạo) và **transport gap** (sample đã scrape nhưng chưa tới remote).
6. Nếu WAL đã hết hạn hoặc sample bị nonrecoverable drop, không tuyên bố tự backfill.
7. Với alerting, xác minh end-to-end notification test theo route đã phê duyệt.

Một credential mới hoạt động không thể tự khôi phục samples **không được scrape** trong thời gian auth lỗi. Đó là lý do rotation cần canary và overlap.

### 15.8. Bước 7 — Đóng change/incident

Chỉ đóng khi:

- Mọi replica/shard/receiver/alert peer cần thiết đã dùng credential revision đúng.
- HTTP 2xx/TLS trust và SAN được chứng minh trên **kết nối mới**.
- Không còn 401/403/x509 phát sinh mới ngoài dự kiến.
- Remote write/alerting workflows được xác minh.
- Secret cũ đã revoke theo policy và lưu bằng chứng ID/timestamp.
- Không có credentials thật trong Git, logs, tickets hoặc metrics labels.
- Dữ liệu thiếu/gián đoạn đã được định lượng so với SLO.
- Rollback plan, owner và audit trail được lưu.

## 16. Thực hành lab có kiểm soát

Các bài lab chỉ dùng **credential giả hoặc do lab IdP cấp**, không dùng secret/PKI production. Không cố ý gây hỏng receiver, Alertmanager hoặc CA production.

### Lab A — Basic và Bearer với file

1. Dựng exporter test có HTTPS và Basic Auth trong lab.
2. Dùng Prometheus `basic_auth.password_file`, không đưa plaintext vào scrape YAML.
3. Xác minh trước/sau thay test password: HTTP 2xx, `up`, Last Error.
4. Lặp với bearer token bằng `authorization.credentials_file`.
5. Kiểm tra file permission không cho Pod/container ngoài scope đọc.
6. Ghi lại thời điểm Secret update, projection, reload và thành công scrape.

**Tiêu chí đạt:** học viên biết vì sao file update chưa chắc runtime đã dùng credential mới và có chứng cứ bằng metrics/Last Error.

### Lab B — Kubernetes Secret volume và subPath

1. Tạo hai Pods thử nghiệm: một mount cả Secret directory, một mount key bằng `subPath`.
2. Cập nhật Secret **test** (không có token thật).
3. Theo dõi thời gian mounted volume directory đổi.
4. Xác minh file `subPath` không tự cập nhật.
5. So Pod dùng env var từ Secret, xác nhận env cũ cho tới restart.
6. Xóa Pods và Secrets lab theo ownership.

**Tiêu chí đạt:** phân biệt cơ chế projection của Kubernetes với ứng dụng reread file; biết khi nào cần rolling restart.

### Lab C — CA overlap và server certificate

1. Tạo CA cũ và CA mới trong PKI test.
2. Server lab ban đầu dùng cert ký bởi CA cũ.
3. Client Prometheus trust old CA, verify HTTPS scrape.
4. Phân phối CA bundle old+new cho client, xác minh reload/refresh.
5. Đổi server leaf sang cert ký bởi CA mới có SAN phù hợp.
6. Kiểm tra new TLS handshakes, `up` và app samples.
7. Rút old CA khỏi trust sau thời gian overlap.
8. Thử đảo thứ tự trong **lab riêng** để thấy `x509 unknown authority`.

**Tiêu chí đạt:** học viên giải thích vì sao phải phân phối trust mới trước khi đổi server cert, không tắt verify.

### Lab D — mTLS client identity

1. Dựng receiver lab yêu cầu client cert trusted CA.
2. Cho Prometheus dùng `ca_file/cert_file/key_file`.
3. Xác minh TLS handshake và HTTP 2xx.
4. Cấp client cert mới cùng hoặc khác CA theo migration policy.
5. Cho receiver trust/allow identity mới rồi chuyển Prometheus.
6. Thu hồi old identity sau khi mọi consumers chuyển.
7. Kiểm tra lỗi khi cert/key mismatch **chỉ trong lab**.

**Tiêu chí đạt:** phân biệt server CA verification với server-side authorization của mTLS client.

### Lab E — Remote write token

1. Dùng remote write receiver test có token và tenant giả.
2. Ghi baseline ingest và remote write counters.
3. Thay token trên server theo dual-acceptance (nếu hỗ trợ).
4. Phân phối Secret mới tới sender và xác nhận send throughput, timestamps.
5. Thu hồi old token.
6. Cố tình dùng một token invalid trong lab để thấy 401, failed samples/gaps.
7. Xác định dữ liệu đã drop có tự resend hay không theo phiên bản/receiver.

**Tiêu chí đạt:** học viên không nhầm `up=1` với remote write đã được receiver chấp nhận.

### Lab F — Web TLS và Alertmanager webhook

1. Chạy Prometheus lab với `--web.config.file` và bcrypt hash test.
2. Kiểm tra unauthenticated request bị 401, authenticated request được chấp nhận qua HTTPS.
3. Thay cert Web test và xác minh new handshake.
4. Cấu hình Alertmanager lab webhook nhận bearer test token từ file.
5. Đổi token và xác minh notification delivery sau reload.
6. Không bật admin API/lifecycle ra mạng ngoài chỉ để đơn giản hóa bài lab.

**Tiêu chí đạt:** chứng minh Web server TLS rotation **khác** scrape/remote write client credential rotation và Alertmanager có đường gửi riêng.

## 17. Câu hỏi tự đánh giá có đáp án

### Câu 1 — File hay literal?

Prometheus scrape config chứa `authorization.credentials: "secret123"`. Có cách nào giảm nguy cơ token bị lưu trong Git/config không?

**Đáp án:** Dùng `authorization.credentials_file` với path file an toàn, hoặc SecretKeySelector của Prometheus Operator. Nhưng file/Secret vẫn cần RBAC, quyền đọc và quy trình rotation.

### Câu 2 — Token trong Secret

Giá trị của `Secret.data.token` xuất YAML dạng base64. Đã được mã hóa để người có quyền đọc Secret không lấy được token chưa?

**Đáp án:** Chưa. Base64 chỉ là encoding; cần encryption at rest, RBAC và secret management.

### Câu 3 — Authorization credentials_file

Một file chứa chuỗi `Bearer abcdef` và `authorization.type=Bearer`. Có nên để tiền tố Bearer trong file không?

**Đáp án:** Không. Trường credentials_file nên cung cấp **giá trị token**; client đặt Authorization type theo cấu hình. Kiểm tra behavior cụ thể của version và receiver.

### Câu 4 — Basic Auth password

Password của Basic Auth trong Prometheus HTTP client đặt bằng field nào để không inline?

**Đáp án:** `basic_auth.password_file`, có `username` hoặc `username_file` tương ứng theo version.

### Câu 5 — OAuth2 client secret

OAuth2 remote_write có thể dùng `client_secret_file` cùng `client_secret` không?

**Đáp án:** Không. Hai trường loại trừ nhau; cấu hình file giúp tách client secret khỏi main config.

### Câu 6 — OAuth2 cache

Sau đổi client_secret_file, remote write vẫn 2xx nhờ access token cache. Có thể thu hồi old secret ngay chưa?

**Đáp án:** Chưa đủ bằng chứng. Cần xác minh một lần lấy **access token mới** bằng client secret mới và giai đoạn overlap phù hợp.

### Câu 7 — TLS ca_file

`ca_file` ở Prometheus client dùng để xuất trình danh tính Prometheus cho server đúng không?

**Đáp án:** Không. Nó chứa CA trust để Prometheus **xác minh server**. Client identity cho mTLS cần `cert_file` + `key_file`.

### Câu 8 — TLS cert_file/key_file

Một Prometheus scraper được yêu cầu mTLS. Cần file nào để trình client identity?

**Đáp án:** `tls_config.cert_file` và `tls_config.key_file`; server phải trust và authorize client identity. `ca_file` còn dùng để xác minh server.

### Câu 9 — SAN mismatch

CA đã đúng nhưng lỗi `certificate is valid for X, not Y`. Có nên đặt `insecure_skip_verify: true`?

**Đáp án:** Không. Kiểm tra DNS/SAN, hostname của endpoint, `server_name` và cấp certificate đúng identity.

### Câu 10 — Thay CA

Server đang dùng old CA; muốn đổi sang new CA. Thứ tự nào giảm outage?

**Đáp án:** Phân phối client trust bundle **old + new** trước, xác minh clients đã sử dụng; đổi server leaf sang new CA; kiểm tra 2xx/TLS; cuối cùng loại old CA.

### Câu 11 — Cert/key mismatch

Bạn thay `tls.crt` trước rồi sau vài phút mới thay `tls.key`. Có rủi ro nào?

**Đáp án:** Server/client có thể dùng cert-key không cùng cặp, gây TLS handshake failures. Cần revision đồng bộ và cơ chế chuyển nguyên tử hoặc reload có kế hoạch.

### Câu 12 — TLS server và client

Prometheus Web/API nhận kết nối TLS. Nó dùng `scrape_configs[].tls_config.cert_file` để trình server certificate được không?

**Đáp án:** Không. Web server TLS cấu hình qua `--web.config.file`, `tls_server_config.cert_file/key_file`. Scrape TLS config thuộc **client outbound**.

### Câu 13 — Web Basic Auth

Có thể để plaintext password trong `web.yml/basic_auth_users` không?

**Đáp án:** Không. Cần bcrypt hash; dù là hash, vẫn phải bảo vệ file. User trong Web basic auth không có Prometheus query-level RBAC chi tiết.

### Câu 14 — Web hot reload

Prometheus Web config có được tài liệu nói là đọc lại trên mỗi HTTP request không?

**Đáp án:** Có. Nhưng file update phải thực sự tới Pod/container; client connections/proxy có thể gây trễ nên vẫn phải kiểm chứng request/handshake mới.

### Câu 15 — Cấu hình scrape được hot reload giống Web config?

Web config đọc lại thường xuyên có nghĩa tất cả credentials_file trong scrape/remote sẽ tự hiệu lực ngay không?

**Đáp án:** Không thể suy như vậy. Cần kiểm tra behavior implementation/version, mount propagation, reloader và endpoint 2xx.

### Câu 16 — subPath

Kubernetes Secret được mount bằng `subPath` vào một file và Secret API data đổi. Container có tự nhận nội dung mới không?

**Đáp án:** Không. Kubernetes không tự cập nhật Secret mounted qua subPath; cần cơ chế thay đổi mount hoặc Pod recreation.

### Câu 17 — Env var

Secret được inject thành environment variable. Sau khi Secret object đổi, env trong container hiện tại tự đổi không?

**Đáp án:** Không. Phải recreate/restart container hoặc có dynamic secret load mechanism khác.

### Câu 18 — Secret volume

Secret volume đã được kubelet projection cập nhật. Có chắc Prometheus đang dùng token mới không?

**Đáp án:** Chưa chắc. Runtime có thể cache/không reread file, hoặc reloader chưa áp dụng. Cần kiểm tra 2xx và metrics thực.

### Câu 19 — Operator SecretKeySelector namespace

ServiceMonitor ở `apps` trỏ Secret tên `checkout-auth` ở namespace `monitoring` bằng key-only selector. Có hợp lệ theo semantics thông thường không?

**Đáp án:** Không. SecretKeySelector của ServiceMonitor tham chiếu Secret **trong namespace chứa chính monitor**; phải đặt/đồng bộ Secret hợp lệ ở đó, có RBAC của Operator.

### Câu 20 — Prometheus.spec.secrets

Prometheus CR ở `monitoring` khai báo `spec.secrets: [remote-write-credentials]`. Secret cần ở đâu và thường được mount dưới đường dẫn nào?

**Đáp án:** Secret ở namespace `monitoring`, được Operator mount dưới `/etc/prometheus/secrets/remote-write-credentials/` trong Prometheus container theo API reference.

### Câu 21 — SecretKeySelector khác file path

Một ServiceMonitor dùng `authorization.credentials.name/key` nhưng bạn sửa trực tiếp file trong generated Prometheus Secret. Đây có phải cách quản lý chuẩn không?

**Đáp án:** Không. Phải sửa Secret/source reference do Operator quản lý; generated config có thể bị reconcile ghi đè.

### Câu 22 — Mất token remote write

Prometheus `up=1` trên targets nhưng receiver trả 401 và `samples_failed_total` tăng. Dữ liệu đã đến remote chưa?

**Đáp án:** Không chắc; scrape local vẫn khỏe nhưng remote write có permanent failures. Cần kiểm tra receiver ingestion và đối soát gaps.

### Câu 23 — Retries

Sau sửa token remote write, samples đã bị drop do 401 có tự gửi lại hết từ TSDB 15 ngày không?

**Đáp án:** Không mặc định. WAL-based remote write có giới hạn; backfill phải theo quy trình backend hỗ trợ.

### Câu 24 — Một replica lỗi

A đã dùng token mới, B còn token cũ và server sắp thu hồi cũ. Có nên kết luận rotation PASS chưa?

**Đáp án:** Không. Phải xác minh tất cả HA replicas/shards/receivers; nếu không B sẽ bị 401 sau revoke.

### Câu 25 — Alert firing nhưng không notify

Prometheus alert đã Firing, Alertmanager route tới webhook 401. Có nên sửa Prometheus scrape selector không?

**Đáp án:** Không. Lỗi nằm ở Alertmanager → webhook credentials/authorization, cần kiểm tra receiver route và token riêng.

### Câu 26 — HTTP 401 vs 403

401 và 403 có luôn cùng nguyên nhân hết token không?

**Đáp án:** Không. 401 thường thiếu/sai authentication, 403 thường identity bị từ chối quyền hoặc tenant policy; semantics cuối do endpoint quyết định. Đọc response/logs có redaction.

### Câu 27 — HTTP 429

Remote write trả 429 sau rotation. Có phải TLS chứng chỉ hết hạn?

**Đáp án:** Không mặc định. 429 thường là rate limit/quota/backpressure; không nên đổi CA/token khi chưa xem receiver behavior.

### Câu 28 — Certificate expiry

Cần alert chứng chỉ còn dưới 14 ngày. Dùng một metric không tồn tại trong Prometheus builtin có được không?

**Đáp án:** Phải triển khai cert exporter/probe hoặc metric do tổ chức định nghĩa. Ví dụ `monitoring_tls_certificate_not_after_timestamp_seconds` trong bài là **metric giả định**, không phải Prometheus builtin.

### Câu 29 — Alert expiry khi metric biến mất

Alert chỉ có `cert_not_after - time() < 14d` nhưng cert exporter chết. Alert có tự firing không?

**Đáp án:** Không nếu không còn series; cần thêm `up`/inventory/absent guard để phát hiện mất giám sát.

### Câu 30 — Lệnh kiểm tra Secret

Lệnh `kubectl get secret checkout-auth -o yaml` có an toàn để paste nguyên output lên ticket không?

**Đáp án:** Không. Nội dung có thể chứa base64 credentials; nên chỉ xem metadata/key names, có redaction và quyền truy cập thích hợp.

### Câu 31 — RPO khi rotation

Sau một giờ scrape lỗi 401, token mới làm `up=1`. Có thể khôi phục metrics chưa từng được scrape trong giờ lỗi không?

**Đáp án:** Không. Những samples không được Prometheus scrape không có trong local WAL/TSDB; rotation thành công không tự tạo quá khứ.

### Câu 32 — Credential bị lộ

Token nghi đã bị đánh cắp nhưng chính sách thường yêu cầu 24h overlap. Có nên giữ overlap cũ/new vì “zero downtime” không?

**Đáp án:** Không cứng nhắc. Incident response có thể yêu cầu revoke ngay để ngăn lạm dụng; phối hợp khẩn cấp với owner và ghi nhận tradeoff availability/RPO.

### Câu 33 — Audit sau rotation

Secret có resourceVersion mới, bạn đã thấy một Prometheus trả 2xx. Có đủ chứng cứ đóng change không?

**Đáp án:** Chưa. Cần kiểm tra các consumers, replicas/shards, downstream data/alerts, revoke old và audit không rò rỉ secrets.

### Câu 34 — PKI trust

Server chuyển sang chứng chỉ ký bởi new CA, nhưng chỉ một trong ba Prometheus replicas đã có CA mới. Điều gì xảy ra?

**Đáp án:** Hai replicas còn lại có thể báo x509 error, làm mất dữ liệu. Phải phân phối trust tới **toàn bộ clients trước** khi đổi leaf.

### Câu 35 — HTTP 200 không đủ

Một test Basic Auth Web trả 200 nhưng remote_write 401. Có phải toàn bộ hệ thống authentication đã khỏe?

**Đáp án:** Không. Web server, scrape target, remote receiver và Alertmanager có các credentials/paths riêng. Kiểm thử end-to-end từng đường.

## 18. Checklist đưa quy trình secrets/cert rotation vào production

### Kiến trúc và quyền sở hữu

- [ ] Xác định các luồng scrape, remote_write/read, Prometheus Web/API, Alertmanager và downstream webhook.
- [ ] Có inventory Secret name/namespace/key, file path, credential ID, owner, expiry, tenant và danh sách consumers.
- [ ] Không lưu token, Basic password, OAuth client secret hoặc TLS private key dưới dạng plaintext trong Git/Helm values.
- [ ] Biết Kubernetes Secret base64 **không phải encryption**; bật encryption at rest và RBAC thích hợp.
- [ ] Có cách cấp/thu hồi secrets từ IdP, KMS, PKI, ExternalSecret/Vault/CSI hoặc hệ thống được tổ chức phê duyệt.
- [ ] Tách credentials của mỗi remote receiver, môi trường và tenant theo least privilege.
- [ ] Không đưa credential vào URL, logs, metrics labels, annotations hoặc ticket công khai.
- [ ] Kiểm tra quyền đọc trên host/volume và UID/GID của Prometheus process.
- [ ] Không cấp cluster-admin để phục vụ một scrape job hay remote writer.
- [ ] Mọi break-glass access và secrets exposure đều có audit trail.

### Cấu hình Prometheus/Operator

- [ ] Dùng `basic_auth.password_file` hoặc cơ chế SecretKeySelector đúng schema khi dùng Basic.
- [ ] Dùng `authorization.credentials_file`/Secret reference đúng schema khi dùng Bearer.
- [ ] Dùng `oauth2.client_secret_file` khi OAuth2 client credentials phù hợp.
- [ ] Không khai báo các auth methods loại trừ nhau trên cùng HTTP endpoint.
- [ ] File chứa token đúng format, không vô tình chép tiền tố `Bearer`.
- [ ] `tls_config.ca_file` chứa trust bundle đúng; `cert_file/key_file` là client identity phù hợp.
- [ ] Bật TLS verification, không dùng `insecure_skip_verify: true` làm lối tắt production.
- [ ] Kiểm tra hostname/SAN, root/intermediate, EKU và min TLS version.
- [ ] Web TLS/Basic Auth dùng `--web.config.file`, không nhầm với outbound scrape config.
- [ ] Web users dùng bcrypt hash, không lưu plaintext passwords.
- [ ] Admin/lifecycle endpoints được giới hạn network và quyền người gọi.
- [ ] ServiceMonitor SecretKeySelectors tham chiếu đúng namespace chứa CR và có key tồn tại.
- [ ] Operator có RBAC đọc Secret, Prometheus CR được chọn và generated config reconcile đúng.
- [ ] `Prometheus.spec.secrets` chỉ chứa Secrets cùng namespace Prometheus CR.
- [ ] File paths trong config trùng mounted paths thực trong Prometheus Pod.
- [ ] Không sửa trực tiếp generated `prometheus-NAME` Secret hoặc Operator-owned StatefulSet.

### Cập nhật và kiểm chứng

- [ ] Biết volume Secret cập nhật eventual, không coi API update là runtime hot reload.
- [ ] Không mount Secret file bằng `subPath` nếu cần hot rotation.
- [ ] Không dùng env var cho credential cần refresh ngay nếu không có restart plan.
- [ ] Với Secret immutable, có revision name mới và migration plan.
- [ ] Có cơ chế cập nhật cert/key đồng bộ revision; không thay rời rạc gây mismatch.
- [ ] Biết Web config, main config, remote HTTP clients và Alertmanager có cơ chế refresh riêng.
- [ ] Dùng `promtool check config` cho Prometheus YAML khi phù hợp.
- [ ] Dùng `promtool check web-config` cho Web TLS/Basic Auth.
- [ ] Dùng `amtool check-config` cho Alertmanager config.
- [ ] Xác minh config-reloader/reload metrics và Operator Events khi dùng CRDs.
- [ ] Dùng synthetic request/target `up=1`/remote send success để chứng minh credential mới có hiệu lực.
- [ ] Kiểm tra **mọi replicas/shards/tenants**, không chỉ một Pod.
- [ ] Kiểm tra data ở receiver và notification ở endpoint cuối.
- [ ] Không coi HTTP 200 từ Prometheus Web chứng minh remote write hoặc alerting an toàn.

### Rotation, PKI và tránh downtime

- [ ] Có lịch rotation trước expiry đủ buffer thời gian deploy, canary, rollback.
- [ ] Phát hành new credential **trước** khi thu hồi old trong rotation định kỳ nếu backend hỗ trợ overlap.
- [ ] Server/IdP biết chấp nhận new credential khi client được chuyển.
- [ ] Có strategy cho backend chỉ chấp nhận một credential (cutover có kiểm soát).
- [ ] Có đường khẩn cấp revoke ngay nếu credential bị lộ.
- [ ] Với OAuth2, kiểm chứng token acquisition mới sau client secret rotation.
- [ ] Với CA rotation, phân phối trust old+new **trước** khi đổi server leaf.
- [ ] Với server leaf rotation, cert/key cùng revision và SAN hợp lệ.
- [ ] Với mTLS client rotation, receiver trust và authorize identity mới trước client cutover.
- [ ] Không để old CA/identity được trust vô thời hạn sau overlap.
- [ ] Theo dõi expiry, trust chain và chứng chỉ của mỗi endpoint/peer quan trọng.
- [ ] Không lưu private key trong ConfigMap hoặc paste PEM key lên terminal/ticket.
- [ ] Định nghĩa thời hạn revoke, người phê duyệt và điều kiện rollback.

### Giám sát, incident và hậu kiểm

- [ ] Có alert cho scrape failures, đặc biệt lỗi 401/403/x509 trên targets quan trọng.
- [ ] Có inventory guard cho target biến mất khỏi discovery (không chỉ `up==0`).
- [ ] Theo dõi remote write permanent failures, dropped samples, backlog và last sent timestamp.
- [ ] Biết remote_write lỗi auth khác lỗi receiver 429/5xx và xử lý khác.
- [ ] Theo dõi cả Prometheus→Alertmanager và Alertmanager→notification receiver.
- [ ] Có independent monitor nếu đường remote observability cũng có thể lỗi.
- [ ] Định lượng RPO/scrape gaps/transport gaps khi xảy ra cutover lỗi.
- [ ] Không tuyên bố tự backfill mẫu chưa scrape hoặc mẫu đã bị WAL truncate.
- [ ] Đã diễn tập token rotation, CA overlap, mTLS, Secret subPath/env var và Alertmanager webhook trong lab.
- [ ] Đóng change khi mọi consumers dùng revision mới, endpoint 2xx, data/alerts đủ và old bị revoke.
- [ ] Có evidence không chứa secrets và audit trail về thời điểm, actor, credential ID, business impact.

**Kết luận:** Quản lý tệp bí mật và chứng chỉ trong Prometheus không chỉ là lưu token trong Kubernetes Secret hay thay một file PEM. Hệ thống còn có nhiều **consumers, caches, reloader, TLS handshakes, target selectors, remote receivers và notification endpoints**. Luân chuyển an toàn phải chuẩn bị trust/credential mới, bảo đảm giai đoạn chấp nhận đồng thời khi có thể, chuyển từng nhóm consumers, kiểm chứng **kết nối và dữ liệu thực**, rồi thu hồi vật liệu cũ. File được cập nhật không đồng nghĩa Prometheus đã dùng file mới; `up=1` không đồng nghĩa `remote_write` thành công; một alert Firing không đồng nghĩa notification đã đến. Hãy dùng runbook theo từng đường dữ liệu và không hy sinh TLS verification hoặc least privilege để che vấn đề rotation.

## Tài liệu tham khảo

- [Prometheus — Configuration: HTTP basic_auth, authorization, oauth2, tls_config, remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — HTTPS and authentication: web.yml, TLS server và bcrypt users](https://prometheus.io/docs/prometheus/latest/configuration/https/)
- [Prometheus — Guide: Securing Prometheus API and UI with Basic Auth](https://prometheus.io/docs/guides/basic-auth/)
- [Prometheus — promtool check config / web-config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — HTTP config for promtool (TLS/auth tới Prometheus)](https://prometheus.io/docs/prometheus/latest/configuration/promtool/)
- [Prometheus — Remote write tuning và WAL/backpressure](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus Operator — API Reference: SafeAuthorization, BasicAuth, SafeTLSConfig, Prometheus.spec.secrets](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Troubleshooting: generated Secret, ServiceMonitor, Operator events](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Prometheus Operator — RBAC requirements](https://prometheus-operator.dev/docs/platform/rbac/)
- [kube-prometheus-stack — Upgrade guide: authorization/tlsConfig và chart defaults](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/UPGRADE.md)
- [Alertmanager — Configuration: http_config, webhook_configs, auth và TLS](https://prometheus.io/docs/alerting/latest/configuration/)
- [Alertmanager — HTTPS and authentication](https://prometheus.io/docs/alerting/latest/https/)
- [Alertmanager — amtool reference](https://prometheus.io/docs/alerting/latest/management_api/)
- [Kubernetes — Secrets: volumes, eventual updates, subPath caveat và RBAC](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Distribute credentials securely with Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/)
- [Kubernetes — Encryption at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/)
- [Kubernetes — Role-Based Access Control](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [OpenSSL — Verification and X.509 command documentation](https://docs.openssl.org/master/man1/openssl-verify/)
