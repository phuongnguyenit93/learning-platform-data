# TLS và xác thực phía máy khách khi scrape đích

Một nhóm SRE muốn Prometheus scrape endpoint <code>https://payments-metrics.monitoring.svc:9443/metrics</code> trong mạng Kubernetes nội bộ. Endpoint yêu cầu TLS do CA riêng ký, chỉ cho phép Prometheus có client certificate hợp lệ, và còn kiểm một Bearer token cho chính sách truy cập metric. Từ máy quản trị, <code>curl -k</code> trả HTTP 200, nhưng trên Prometheus target lại có <code>up=0</code> và thông báo <code>x509: certificate signed by unknown authority</code>. Nhóm định đặt <code>insecure_skip_verify: true</code> để nhanh có metrics.

Đó là cách xử lý **sai ranh giới tin cậy**. TLS không phải một cờ cấu hình duy nhất; hệ thống phải biết **ai xác thực ai**, **chứng chỉ được ký bởi CA nào**, **tên DNS nào được chứng nhận**, **credential của client nằm ở đâu**, **TLS kết thúc ở ứng dụng hay proxy**, và **kiểm tra thế nào để không lộ bí mật**. Việc endpoint trả HTTP 200 không tự chứng minh mọi bước xác thực đã được cấu hình an toàn.

Bài thuộc chương **Bảo mật** của module **OBSERVABILITY_METRICS_PROMETHEUS**, có phạm vi vận hành Prometheus từ scrape/discovery/relabeling, truy vấn PromQL, recording/alerting rules, TSDB đến Grafana và vấn đề hiệu năng/cardinality. Trọng tâm là **TLS và xác thực ở phía Prometheus, với vai trò HTTP client đi scrape target** — khác cấu hình HTTPS cho giao diện web của Prometheus và khác xác thực khi Remote Write.

> **Quy tắc an toàn xuyên suốt:** mọi tên miền, secret path và endpoint trong bài là fixtures minh họa; không có private key, Bearer token hay password thực. Các lệnh kiểm tra dùng tài nguyên được cấp quyền, không gửi credential đến host không tin cậy. Không vô hiệu hóa TLS validation để biến lỗi xác thực thành target UP trong production.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt TLS encryption, **server authentication**, **mTLS client-certificate authentication**, HTTP Basic, Bearer và OAuth2.
2. Nắm vai trò Prometheus **HTTP client** và exporter/proxy **HTTPS server** trong một lần scrape.
3. Giải thích CA trust, certificate chain, SAN, DNS/SNI, hạn dùng, EKU và lý do <code>insecure_skip_verify</code> nguy hiểm.
4. Cấu hình <code>scheme: https</code>, <code>tls_config.ca_file</code>, <code>server_name</code>, <code>cert_file</code>, <code>key_file</code> trong một job scrape.
5. Biết khi nào chỉ cần server TLS, khi nào cần mTLS, và khi nào còn cần tầng HTTP authorization.
6. Dùng <code>basic_auth.password_file</code>, <code>authorization.credentials_file</code> hoặc <code>oauth2.client_secret_file</code> đúng vị trí.
7. Phân biệt credential để scrape target với credential cho Kubernetes service discovery, proxy, Alertmanager, Remote Write hoặc giao diện Prometheus.
8. Đọc đường đi của TLS qua Service, Ingress, sidecar, reverse proxy, service mesh và xác định điểm kết thúc TLS.
9. Kiểm định quyền đọc file, chứng chỉ có đủ chain, key khớp cert, hostname SAN đúng, và certificate rotation.
10. Chẩn đoán handshake failures, x509 errors, HTTP 401/403/404/5xx, timeout và target stale.
11. Biết <code>promtool check config</code> kiểm được điều gì và **không** kiểm được điều gì.
12. Giám sát <code>up</code>, <code>scrape_duration_seconds</code>, <code>scrape_samples_scraped</code>, <code>lastError</code>, certificate expiry và security incidents.
13. Viết một quy trình read-only lab, canary, rollback và quản lý secrets theo nguyên tắc quyền tối thiểu.

## 2. Ba lớp cần tách khi nói “Prometheus scrape an toàn”

~~~mermaid
flowchart LR
    P["Prometheus<br/>HTTP client"] -->|"1. TLS handshake<br/>xác minh server CA + SAN"| S["Target HTTPS endpoint"]
    P -->|"2. Client cert (nếu mTLS)<br/>server xác minh client CA"| S
    P -->|"3. HTTP GET /metrics<br/>Bearer/Basic (nếu yêu cầu)"| S
    S -->|"4. HTTP 200<br/>metrics exposition"| P
    P --> TSDB["Prometheus TSDB / PromQL"]
~~~

Ba lớp bảo vệ thường bị lẫn:

| Lớp | Bên chứng minh điều gì? | Công cụ/cấu hình |
|---|---|---|
| **Server TLS** | Endpoint thực sự sở hữu danh tính DNS trong certificate được CA tin cậy ký; kết nối được mã hóa | <code>scheme: https</code>, <code>tls_config.ca_file</code>, hostname/SAN |
| **mTLS** | Prometheus trình chứng chỉ khách và target chấp nhận danh tính client đó | <code>tls_config.cert_file</code> và <code>key_file</code>, target trust store/policy |
| **HTTP authentication/authorization** | Yêu cầu scrape có Basic/Bearer/OAuth2 token phù hợp quyền đọc metrics | <code>basic_auth</code>, <code>authorization</code>, <code>oauth2</code> |

**TLS encryption không tự chứng minh client được phép scrape.** Một endpoint có chứng chỉ server hợp lệ nhưng không yêu cầu client identity có thể vẫn cho bất cứ người nào trong mạng truy cập <code>/metrics</code>. Ngược lại, một client cert hợp lệ có thể chỉ xác thực Prometheus nhưng không có quyền đọc tenant/namespace nếu policy còn một lớp ủy quyền riêng.

## 3. Dòng dữ liệu scrape và các nơi dễ đặt sai cấu hình

~~~text
Prometheus scraper
  ├── Service discovery: tìm ra target address/labels
  ├── Target relabeling: sửa __address__, __scheme__, __metrics_path__
  ├── HTTP client: TLS trust, client cert, HTTP credentials
  ├── HTTPS/TCP to target hoặc reverse proxy/mesh gateway
  ├── Server: TLS handshake + xác thực + kiểm quyền
  ├── GET /metrics (HTTP 2xx + exposition)
  ├── Metric relabeling, append samples to TSDB
  └── Scrape health: up, lastError, duration, sample counts
~~~

Chỉ một sai khác trong <code>__address__</code>, <code>server_name</code>, Service port, CA bundle hoặc Authorization header có thể làm scrape thất bại. Mặc dù Prometheus có thể query lại các samples cũ trong TSDB, job hiện tại sẽ có <code>up=0</code> và các series có thể trở thành stale.

**Không nhầm ba hướng TLS:**

- **Scrape outbound:** Prometheus là client; cấu hình trong <code>scrape_configs[].tls_config</code>.
- **Prometheus web/API inbound:** Prometheus là server; dùng <code>--web.config.file</code> và <code>tls_server_config</code>/<code>basic_auth_users</code> nếu được triển khai.
- **Remote Write outbound:** Prometheus là client gửi dữ liệu tới remote backend; cấu hình bảo mật nằm trong <code>remote_write[].tls_config</code> và cơ chế auth riêng.

Một CA file ở web inbound không được tự động dùng làm trust store cho scrape jobs, và client certificate cho scrape target không tự xác thực được người xem Grafana.

## 4. HTTPS đơn hướng: Prometheus phải xác minh server

Với scrape target <code>metrics.example.internal:9443</code>, exporter hoặc reverse proxy trình certificate server. Prometheus cần xác minh:

1. Certificate còn trong thời hạn hiệu lực và không bị từ chối bởi chính sách có áp dụng.
2. Certificate chain dẫn đến một CA trong trust store được tin cậy.
3. DNS hostname truy cập phù hợp **Subject Alternative Name (SAN)** trong certificate.
4. TLS version và thuật toán được cả hai bên hỗ trợ.
5. Nếu server chọn certificate bằng SNI, client gửi **server name** đúng.

**Một CA đúng nhưng SAN sai vẫn phải bị từ chối**. TLS trust không nên dựa vào Common Name (CN) như một cơ chế thay thế SAN trên các client hiện đại.

~~~yaml
# prometheus.yml, ví dụ một scrape job qua HTTPS.
scrape_configs:
  - job_name: "payments-metrics-tls"
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "payments-metrics.monitoring.svc:9443"
    tls_config:
      ca_file: /etc/prometheus/certs/payments-root-ca.pem
      min_version: TLS12
~~~

<code>ca_file</code> là đường dẫn **nhìn thấy từ tiến trình Prometheus**, không phải từ laptop của người vận hành. Trong Docker/Kubernetes cần mount file vào container, cho process có quyền đọc và bảo đảm CA đúng cho server chain.

## 5. <code>scheme: https</code> không giống <code>server_name</code>

| Cấu hình | Ý nghĩa |
|---|---|
| <code>scheme: https</code> | Sử dụng HTTPS khi kết nối; không thay DNS/SAN/trust CA |
| <code>static_configs.targets</code> | Hostname:port thực tế để kết nối sau relabeling |
| <code>tls_config.ca_file</code> | Trust bundle để kiểm certificate server |
| <code>tls_config.server_name</code> | Tên server dùng cho TLS verification/SNI khi cần override |
| <code>metrics_path</code> | Đường HTTP GET, không ảnh hưởng certificate SAN |
| <code>relabel_configs</code> đặt <code>__scheme__</code> | Có thể thay HTTPS/HTTP theo target trong cùng job; cần kiểm để không hạ cấp |

Ví dụ scrape kết nối địa chỉ IP (được phép) nhưng certificate phát hành cho DNS:

~~~yaml
scrape_configs:
  - job_name: "metrics-ip-with-dns-cert"
    scheme: https
    static_configs:
      - targets: ["10.30.40.50:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: "metrics-node-01.example.internal"
~~~

Điều kiện: <code>metrics-node-01.example.internal</code> phải nằm trong **SAN** của cert máy chủ đang trình; IP được kết nối phải là endpoint do bạn quản trị. Không đặt một <code>server_name</code> tùy ý chỉ để “làm cho TLS qua”. Nếu cần mỗi target có SNI khác nhau, lưu ý <code>tls_config.server_name</code> là **cấu hình ở cấp scrape job**, không phải một target label tự động thay đổi theo từng series; có thể phải tách jobs, đổi address thành DNS phù hợp hoặc sử dụng gateway được thiết kế đúng.

## 6. Các lựa chọn <code>tls_config</code> phía client

Tài liệu Prometheus config định nghĩa các trường phổ biến:

~~~yaml
tls_config:
  ca_file: /etc/prometheus/certs/trust-bundle.pem
  cert_file: /etc/prometheus/certs/prometheus-client.crt
  key_file: /etc/prometheus/secrets/prometheus-client.key
  server_name: payments-metrics.example.internal
  min_version: TLS12
  # max_version: TLS13   # chỉ cần khi có lý do tương thích rõ ràng
  insecure_skip_verify: false
~~~

| Thuộc tính | Đặt khi nào? |
|---|---|
| <code>ca_file</code> | Target dùng CA nội bộ hoặc cần trust bundle xác định |
| <code>cert_file</code> | Server yêu cầu xác thực **chứng chỉ khách (mTLS)** |
| <code>key_file</code> | Private key khớp client certificate; quản lý như secret |
| <code>server_name</code> | Cần override tên TLS để khớp SAN/SNI một cách có lý do |
| <code>min_version</code> | Áp TLS policy, ưu tiên TLS12/TLS13 tùy endpoint |
| <code>max_version</code> | Chủ yếu cho compatibility đặc biệt; tránh hạ cấp không cần |
| <code>insecure_skip_verify</code> | **Giữ false**: bỏ qua xác thực server là rủi ro MITM |

Một số release còn cho dùng trường inline <code>ca</code>, <code>cert</code>, <code>key</code> thay file tương ứng; **không kết hợp cùng lúc với các cặp <code>ca_file</code>/<code>cert_file</code>/<code>key_file</code>**. Với tổ chức có secret store, thường ưu tiên mount file hoặc cấu hình được quản lý hơn là chèn PEM private key vào Git.

## 7. TLS đơn hướng và mTLS khác nhau như thế nào?

### TLS đơn hướng

~~~text
Prometheus -- ClientHello --> HTTPS exporter
Prometheus <-- ServerCertificate -- HTTPS exporter
Prometheus validates server CA/SAN; HTTP GET /metrics
~~~

Chỉ server chứng minh danh tính bằng certificate. Client có thể vẫn được xác thực qua Bearer/Basic hoặc không cần identity riêng, tùy policy.

### Mutual TLS (mTLS)

~~~text
Prometheus -- ClientHello --> HTTPS exporter
Exporter <-- ServerCertificate -- chứng minh server identity
Exporter -- CertificateRequest --> Prometheus
Prometheus -- ClientCertificate + proof of private key --> Exporter
Exporter validates client CA/identity/policy
Sau TLS handshake: HTTP GET /metrics
~~~

Ở phía Prometheus:

~~~yaml
scrape_configs:
  - job_name: "payments-mtls"
    scheme: https
    static_configs:
      - targets: ["payments-metrics.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/target-server-ca.pem
      cert_file: /etc/prometheus/certs/scraper-client.pem
      key_file: /etc/prometheus/secrets/scraper-client.key
      server_name: payments-metrics.example.internal
      min_version: TLS12
~~~

Ở phía **target HTTPS server/proxy**, quản trị viên phải cấu hình **trusted client CA**, yêu cầu/kiểm client certificate và chính sách cho phép danh tính Prometheus. Chỉ đặt <code>cert_file/key_file</code> phía Prometheus **không buộc server xác thực client**; target phải yêu cầu và thực thi mTLS.

## 8. mTLS không tự tương đương Authorization

Một server có thể chấp nhận mọi chứng chỉ do CA nội bộ ký, dù chỉ một service account cụ thể mới được đọc <code>/metrics</code>. Đó là khác biệt giữa:

- **Authentication:** “Client có private key đúng và certificate đáng tin?”.
- **Authorization:** “Danh tính client này **được phép đọc metrics của workload/tenant này** không?”.

Nên xác định policy tại proxy/exporter:

~~~text
Client cert Subject/SAN hoặc SPIFFE identity
          ↓
Trusted client CA?
          ↓
Identity thuộc nhóm được cấp quyền scrape target X?
          ↓
GET /metrics -> 200, nếu không -> deny
~~~

Một số môi trường **kết hợp mTLS và Bearer token**: client phải có cert hợp lệ *và* token hợp lệ. Đây là hai lớp khác nhau, có thể cùng tồn tại khi server được cấu hình như vậy. Không thay chúng bằng một secret dùng chung cho toàn bộ exporters nếu cần giới hạn blast radius.

## 9. Ranh giới TLS ở exporter, reverse proxy và service mesh

Các mô hình thường gặp:

| Mô hình | Ai kết thúc TLS? | Prometheus xác minh ai? |
|---|---|---|
| Exporter hỗ trợ HTTPS trực tiếp | Exporter | Certificate exporter |
| Nginx/Envoy proxy phía trước exporter HTTP | Proxy | Certificate proxy; proxy bảo vệ upstream |
| Service mesh mTLS | Sidecars/gateway theo mesh policy | Có thể xác minh mesh endpoint/identity tùy datapath |
| Ingress HTTPS → backend HTTP | Ingress | Certificate Ingress; đoạn backend phải có trust boundary riêng |
| Prometheus → authenticated API-server proxy → kubelet | API Server/proxy theo topology | Identity API Server, bearer/RBAC cho proxy path |

**HTTPS ở Ingress không tự mã hóa đoạn từ Ingress đến exporter**. Nếu backend là HTTP, cần giới hạn mạng/policy; nếu yêu cầu end-to-end encryption, cân nhắc re-encrypt hoặc mTLS thêm một hop.

Khi được cấp phát client cert bởi service mesh, chưa chắc có thể đưa PEM đó vào <code>tls_config</code>: một số mesh gắn credential vào sidecar/agent theo cơ chế riêng. Kiểm thiết kế trust và các điểm kết thúc TLS thực tế trước khi khai báo trùng.

## 10. Không nhầm client credentials với cấu hình HTTPS của chính Prometheus

~~~text
Prometheus scrape target:
  prometheus.yml → scrape_configs[].scheme/tls_config/basic_auth/authorization

User truy cập Prometheus web/API:
  --web.config.file → tls_server_config/basic_auth_users

Prometheus gửi dữ liệu Remote Write:
  prometheus.yml → remote_write[].tls_config/authorization/...

Alertmanager notification / webhook:
  alertmanager.yml → HTTP client config trong receiver tương ứng
~~~

Một lỗi hay gặp: cấu hình <code>--web.config.file</code> để bảo vệ Prometheus UI, sau đó kết luận outbound scrape cũng đã được HTTPS. **Không đúng**: đây là hai hướng kết nối khác nhau.

## 11. HTTP Basic Authentication khi scrape

Một số exporters hoặc proxies yêu cầu Basic credentials trên <code>/metrics</code>. Trong Prometheus, sử dụng <code>basic_auth</code>:

~~~yaml
scrape_configs:
  - job_name: "legacy-exporter-basic"
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets: ["legacy-metrics.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: legacy-metrics.example.internal
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/legacy-exporter-password
~~~

HTTP Basic truyền username/password trong một header dạng Base64, **không phải mã hóa bí mật**. Nếu không có HTTPS, bất kỳ ai đọc được đường truyền có thể khôi phục credentials. Chỉ dùng Basic **cùng TLS được xác minh**, giới hạn quyền tài khoản ở mức chỉ đọc metrics và quay vòng credential theo chính sách.

**Không đưa password trực tiếp vào YAML được commit**. Khi password file đổi, xác nhận cách phiên bản Prometheus đang chạy nạp lại credential (theo HTTP client/file reload semantics), rồi kiểm một scrape cycle có xác thực thành công; đừng mặc định mọi bí mật được đọc lại cùng nhịp.

## 12. HTTP Bearer token: <code>authorization</code> thay cho cấu hình cũ

Một proxy hoặc Kubernetes API Server thường yêu cầu Bearer token:

~~~yaml
scrape_configs:
  - job_name: "metrics-bearer"
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets: ["metrics-gateway.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/gateway-ca.pem
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/metrics-scrape-token
~~~

Prometheus gửi header HTTP theo ý nghĩa:

~~~http
Authorization: Bearer <REDACTED_TOKEN>
~~~

Trong cấu hình Prometheus mới, ưu tiên <code>authorization.type: Bearer</code> và <code>credentials_file</code>. Một số release cũ có <code>bearer_token</code>/<code>bearer_token_file</code> nhưng các trường này đã được đánh dấu deprecated trong nhiều phiên bản. **Kiểm schema đúng release**; không trộn cơ chế auth cũ và mới trong cùng một scrape job.

**Bearer token là quyền truy cập, không phải chứng chỉ TLS.** Token có thể bị gửi tới máy chủ giả mạo nếu bỏ verify server certificate hoặc cho phép redirect/proxy không đáng tin; luôn kiểm định TLS và giới hạn token theo audience, scope và thời hạn nếu hệ thống phát hành hỗ trợ.

## 13. OAuth2 client credentials: khi scrape gateway bảo vệ bằng IdP

Trong một số kiến trúc, Prometheus cần lấy token OAuth2 từ authorization server rồi dùng token để gọi target:

~~~yaml
scrape_configs:
  - job_name: "service-metrics-oauth2"
    scheme: https
    static_configs:
      - targets: ["metrics-api.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/metrics-api-ca.pem
      server_name: metrics-api.example.internal
    oauth2:
      client_id: "prometheus-metrics-readonly"
      client_secret_file: /etc/prometheus/secrets/oauth-client-secret
      token_url: "https://identity.example.internal/oauth2/token"
      scopes:
        - metrics.read
      tls_config:
        ca_file: /etc/prometheus/certs/identity-ca.pem
~~~

Có **hai HTTPS transactions độc lập**:

1. Prometheus → OAuth2 token endpoint, dùng cấu hình <code>oauth2.tls_config</code> nếu IdP có CA riêng.
2. Prometheus → metrics target, dùng <code>scrape_config.tls_config</code> và Access Token nhận được.

Vì vậy, x509 error có thể xảy ra ở **token endpoint** hoặc **target endpoint**. Đừng chỉ thay CA của target nếu lỗi thực ra phát sinh khi cấp token. Một số release Prometheus hỗ trợ thêm các OAuth2 grant types khác; ví dụ ở đây chọn **client credentials** phổ biến và cần kiểm đúng schema release.

## 14. Basic, Bearer và OAuth2 không được cấu hình chồng lấn

Những cơ chế tạo HTTP <code>Authorization</code> header như:

~~~text
basic_auth
authorization
oauth2
~~~

được Prometheus xem là **các phương án loại trừ nhau trong một HTTP client config**. Đặt cả <code>basic_auth</code> và <code>authorization</code> trong cùng job là sai cấu hình, không phải “2 lớp an toàn hơn”.

Tuy nhiên, có thể sử dụng đồng thời:

~~~text
mTLS client certificate
    +
Authorization: Bearer ...
~~~

vì **chứng chỉ ở lớp TLS** và **Bearer ở lớp HTTP**. Hệ thống đích phải thực sự yêu cầu cả hai mới có ý nghĩa bảo vệ kép; một token không tự kích hoạt mTLS và ngược lại.

### Bảng chọn phương án

| Yêu cầu của target | Phía Prometheus |
|---|---|
| Chỉ HTTPS, server CA công khai tin cậy | <code>scheme: https</code>, kiểm hostname/SAN |
| HTTPS với CA nội bộ | Thêm <code>tls_config.ca_file</code> |
| HTTPS + client certificate | Thêm <code>tls_config.cert_file/key_file</code> |
| HTTPS + username/password | Thêm <code>basic_auth</code> với password file |
| HTTPS + static/service token | Thêm <code>authorization.credentials_file</code> |
| HTTPS + OAuth2 dynamic token | Thêm <code>oauth2</code> theo IdP |
| HTTPS + mTLS + token | Cả <code>tls_config.cert_file/key_file</code> và một kiểu HTTP auth được phép |

**Đừng lựa chọn theo việc “phương án nào dễ khiến UP=1 nhất”**. Phương án phải khớp policy của endpoint, được security owner phê duyệt và có rotation/incident handling.

## 15. Kubernetes: ServiceAccount token cho kubelet hoặc API Server proxy

Khi Prometheus chạy trong Kubernetes, ServiceAccount có thể được mount token và CA để gọi API Server:

~~~yaml
# Trích đoạn scrape qua Kubernetes API Server proxy; yêu cầu RBAC riêng.
scrape_configs:
  - job_name: "kubelet-secure"
    scheme: https
    kubernetes_sd_configs:
      - role: node
    tls_config:
      ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
    authorization:
      type: Bearer
      credentials_file: /var/run/secrets/kubernetes.io/serviceaccount/token
    relabel_configs:
      - source_labels: [__meta_kubernetes_node_name]
        target_label: node
      - target_label: __address__
        replacement: kubernetes.default.svc:443
      - source_labels: [__meta_kubernetes_node_name]
        target_label: __metrics_path__
        regex: (.+)
        replacement: /api/v1/nodes/$1/proxy/metrics
~~~

Trong ví dụ này, Prometheus xác minh **API Server certificate** và gửi Bearer token để API Server phân quyền **nodes/proxy**. Nó **không phải** kết nối mTLS trực tiếp tới kubelet node. Nếu scrape kubelet HTTPS trực tiếp, target address, CA/hostname và quyền kubelet authn/authz có thể khác.

**Lưu ý RBAC:** <code>nodes/proxy</code> là quyền nhạy cảm với khả năng truy cập nhiều đường kubelet; không cấp rộng chỉ để thử metrics. Nên dùng ServiceAccount chuyên biệt, Kubernetes RBAC tối thiểu theo mô hình cluster và đường scrape được security team thông qua.

## 16. Private key và token phải là secret, không phải nhãn hay URL

Không đưa credential vào địa chỉ scrape, target labels, HTTP parameters hoặc YAML được commit. Những ví dụ **KHÔNG AN TOÀN** sau chỉ dùng để nhận diện anti-pattern:

~~~text
# BAD: URL chứa password có thể lọt vào logs/target pages.
https://user:password@metrics.example.internal/metrics

# BAD: chuyển secret thành Prometheus label có thể query qua HTTP API.
target_label: client_secret
replacement: REAL_SECRET

# BAD: commit token/password thật vào YAML.
basic_auth:
  password: REAL_PASSWORD
~~~

Các rủi ro:

- URL/labels có thể đi vào logs, TSDB, metrics APIs, support bundles hoặc traces.
- Plaintext secrets trong Git có thể nằm trong Git history, backups, CI artifacts dù file được sửa sau đó.
- Người có quyền đọc runtime config, process environment, container volume hoặc dump vẫn có thể truy xuất thông tin nhạy cảm; “đặt trong file” không đủ bảo vệ nếu không giới hạn filesystem permissions.

Ưu tiên Secret Store/Kubernetes Secret có quản trị, CSI Secret Store hoặc secret agent; mount **chỉ** vào Pod được cấp quyền và không in secret content ra CI logs.

## 17. Quyền đọc file và Secret volumes

Các loại file phổ biến:

| File trong container | Nội dung | Mức độ bảo vệ |
|---|---|---|
| <code>/etc/prometheus/certs/target-ca.pem</code> | CA bundle để tin máy chủ | Không bí mật, nhưng phải bảo vệ tính toàn vẹn |
| <code>/etc/prometheus/certs/scraper-client.pem</code> | Client certificate công khai | Bảo vệ danh tính và tính toàn vẹn |
| <code>/etc/prometheus/secrets/scraper-client.key</code> | **Private key mTLS** | Bí mật quan trọng, quyền đọc tối thiểu |
| <code>/etc/prometheus/secrets/metrics-token</code> | Bearer token | Bí mật và thường có thời hạn |
| <code>/etc/prometheus/secrets/legacy-password</code> | Basic password | Bí mật; tránh chia sẻ giữa jobs |

Chính sách thường gồm: Secret volume chỉ mount vào Pod cần dùng, <code>readOnly: true</code> khi khả thi, process UID/GID của Prometheus có quyền đọc hợp lệ, không dùng <code>chmod 777</code>, và tránh chạy <code>cat private.key</code> để kiểm tra.

Ví dụ **fragment** Kubernetes Pod manifest:

~~~yaml
volumeMounts:
  - name: prometheus-scrape-tls
    mountPath: /etc/prometheus/scrape-tls
    readOnly: true
volumes:
  - name: prometheus-scrape-tls
    secret:
      secretName: prometheus-scrape-client-tls
~~~

Đoạn trên **không phải** Prometheus CRD hoàn chỉnh. Với Prometheus Operator cần khai báo secret mounting theo API/CRD của phiên bản tương ứng; không tự chèn <code>volumes</code> vào bất kỳ vị trí nào trong <code>spec</code>.

## 18. Certificate chain, SAN, EKU và private key

Trong mTLS, hai bên xác thực các đối tượng khác nhau:

| Thành phần | Certificate máy chủ | Certificate khách Prometheus |
|---|---|---|
| Chain | Leaf + intermediates tới root trusted của Prometheus | Leaf + intermediates tới root trusted của target |
| SAN | DNS/IP endpoint mà Prometheus kiểm | Danh tính client theo policy của server (DNS/URI/SPIFFE ID...) |
| EKU | <code>serverAuth</code> khi profile áp dụng | <code>clientAuth</code> khi profile áp dụng |
| Private key | Server/proxy giữ | Chỉ Prometheus/secret agent được giữ |
| Revocation/expiry | Quản trị phía target/server CA | Quản trị phía client CA/identity issuer |

**Hai chứng chỉ không nhất thiết cùng một CA**. <code>tls_config.ca_file</code> phía Prometheus là trust bundle cho **server certificate**; client certificate của Prometheus được target/proxy kiểm bằng **client trust policy ở server**, hoàn toàn có thể là CA khác.

Một CA bundle đúng nhưng server SAN sai vẫn là lỗi. Client certificate còn hạn nhưng không có <code>clientAuth</code> hoặc danh tính chưa được cho phép vẫn có thể bị server từ chối.

## 19. Rotation chứng chỉ và token cần được lên kế hoạch

~~~mermaid
flowchart LR
    ISSUE["Cấp CA/cert/token"] --> MOUNT["Mount Secret, giới hạn quyền"]
    MOUNT --> TEST["Canary: kiểm trust, SAN, identity"]
    TEST --> SCRAPE["Scrape + giám sát lỗi/expiry"]
    SCRAPE --> RENEW["Gia hạn trước expiry"]
    RENEW --> RECHECK["Kiểm credential mới được nạp"]
    RECHECK --> REVOKE["Thu hồi credential cũ khi an toàn"]
    REVOKE --> SCRAPE
~~~

Các câu hỏi bắt buộc cho quy trình rotation:

1. Ai sở hữu CA server, CA client, certificate, token và mật khẩu?
2. Expiry dates và SLO gia hạn là gì?
3. Khi CA chuyển đổi, trust bundle có **overlap trust** trong thời gian rollout không?
4. Secret mount có cập nhật bản mới không, có bị subPath mount khiến file cũ tồn tại?
5. Phiên bản Prometheus, exporter/proxy có tự đọc lại file chứng chỉ hay cần reload/restart?
6. Làm sao chứng minh scraper đang dùng **credential mới** mà không lộ private key?
7. Nếu cert/token mới bị từ chối, có rollback an toàn không?
8. Khi phát hiện credential bị lộ, thời gian thu hồi quyền là bao lâu?

Không gắn lịch certificate rotation vào scrape interval theo cảm tính. Thử với mỗi thành phần vì Go TLS client, reverse proxy, mesh agent và Kubernetes Secret volume có cơ chế reload khác nhau.

## 20. Không dùng <code>insecure_skip_verify: true</code> để che lỗi

~~~yaml
tls_config:
  insecure_skip_verify: true   # BAD: bỏ qua xác minh server certificate
~~~

Thuộc tính này làm Prometheus bỏ qua việc xác minh chứng chỉ máy chủ, bao gồm trust chain/hostname. Khi đó kẻ chiếm DNS/mạng/proxy có thể giả endpoint, đọc dữ liệu và có nguy cơ nhận HTTP credentials sau handshake. <code>up=1</code> đạt bằng cách tắt verify **không chứng minh bảo mật**.

| Thông báo lỗi | Cách khắc phục an toàn |
|---|---|
| Unknown authority | Mount CA bundle đúng, kiểm root/intermediate chain |
| Certificate expired/not yet valid | Gia hạn cert, đồng bộ clocks, kiểm NotBefore/NotAfter |
| SAN không có DNS đang truy cập | Dùng đúng DNS hoặc cấp cert có SAN đúng; <code>server_name</code> nếu có chủ đích |
| Server dùng TLS quá cũ | Nâng cấp exporter/proxy; không hạ toàn bộ policy vô tội vạ |
| Certificate required/rejected | Kiểm client cert/key, clientAuth EKU, client CA và allowlist phía server |
| HTTP 401/403 | Cấp đúng credential/scope/role; handshake TLS đã có thể thành công |

Trong bài lab có thể mô tả vì sao bỏ verify khiến lỗi biến mất nhưng **không sử dụng <code>-k</code>/<code>--insecure</code> làm nghiệm thu**.

## 21. SNI, SAN và việc scrape qua IP/Service DNS

Một exporter có thể có certificate:

~~~text
DNS SAN: metrics-api.monitoring.svc.cluster.local
DNS SAN: metrics-api.example.internal
IP SAN:  (không có)
~~~

Nếu Prometheus scrape:

~~~yaml
static_configs:
  - targets: ["10.20.30.40:9443"]
~~~

certificate có thể không match **IP**. Lúc đó có hai cách đúng tùy network:

- Scrape bằng DNS có trong SAN, ví dụ <code>metrics-api.monitoring.svc.cluster.local:9443</code>.
- Nếu IP là địa chỉ ổn định có phép truy cập và certificate được phát hành cho DNS đó, cấu hình <code>tls_config.server_name</code> theo DNS SAN đã xác minh; kiểm proxy routing/SNI khớp.

Trên một scrape job dùng nhiều target IP với **các DNS identity khác nhau**, một <code>server_name</code> cố định có thể sai cho các target còn lại. Đừng giả rằng relabeling đổi <code>instance</code> cũng đổi TLS verification name; cấu hình TLS nằm ở HTTP client cấp job.

### Server name trong mesh

Nếu Envoy/gateway tự làm TLS origination và xác thực upstream, Prometheus chỉ thấy **certificate của gateway**, không trực tiếp thấy certificate của exporter. Cần mô tả rõ trust boundary, identity mapping và nơi kiểm authorization thay vì giả định end-to-end mTLS.

## 22. Hãy phân biệt TLS handshake, HTTP status và exposition parsing

Một lần scrape có thể thất bại ở nhiều điểm:

~~~mermaid
flowchart TD
    DNS["Resolve DNS / connect TCP"] --> TLS{"TLS handshake + server verification"}
    TLS -->|Lỗi| X509["x509 / handshake errors, không có HTTP response"]
    TLS -->|Đạt| AUTH{"HTTP authentication/authorization"}
    AUTH -->|401/403| DENY["Credential/scope/policy không đúng"]
    AUTH -->|Đạt| GET["GET /metrics"]
    GET -->|404/5xx| HTTP["Sai path hoặc server error"]
    GET -->|200| BODY{"Metrics body parse được?"}
    BODY -->|Không| PARSE["Unsupported Content-Type / invalid metrics"]
    BODY -->|Có| APPEND["Append samples, up=1"]
~~~

**x509 error xảy ra trước khi gửi HTTP GET** đến target application handler; nếu server đã trả HTTP 401 thì thường TLS handshake đã hoàn tất và cần xem HTTP auth. Với TLS-terminating reverse proxy, mã 401/403 có thể do proxy chứ không phải exporter. Với OAuth2, lỗi có thể xảy ra khi Prometheus gọi **token endpoint**, trước cả kết nối tới target.

## 23. Danh mục lỗi phổ biến và ý nghĩa

| Triệu chứng từ target / logs | Giải thích có thể | Ưu tiên kiểm |
|---|---|---|
| <code>x509: certificate signed by unknown authority</code> | Root/intermediate CA không được trust | <code>ca_file</code>, server certificate chain |
| <code>x509: certificate is valid for X, not Y</code> | SAN/hostname mismatch | Target address, <code>server_name</code>, cert SAN |
| <code>certificate has expired</code> | Server leaf hoặc intermediate hết hạn | Certificate dates và full chain |
| <code>remote error: tls: bad certificate</code> | Có thể server từ chối client cert hoặc TLS policy | Server-side logs/client cert chain/EKU |
| <code>tls: certificate required</code> | Server yêu cầu client cert nhưng Prometheus không trình | <code>cert_file/key_file</code>, target CA |
| <code>tls: handshake failure</code> | Protocol/cipher/cert/SNI mismatch | Kết nối TLS phía client và server |
| <code>server gave HTTP response to HTTPS client</code> | Dùng HTTPS đến một HTTP endpoint | <code>scheme</code>, port, proxy termination |
| HTTP 401 | Thiếu/sai/expired authentication credential | Basic/Bearer/OAuth2, target auth logs |
| HTTP 403 | Có thể xác thực xong nhưng thiếu quyền | Scope/role/tenant policy, RBAC |
| HTTP 404 | Sai <code>metrics_path</code>/Ingress routing | Target URL, rewrite rules |
| HTTP 429 | Quota/rate limit tại proxy/exporter | Scrape fanout, limit, tenancy |
| HTTP 5xx | Server/proxy/backend lỗi | Backend logs, resource pressure |
| HTTP 200 nhưng scrape FAIL | Không phải Prometheus exposition hợp lệ | Content-Type, format, parse error |
| <code>context deadline exceeded</code> | Connect/TLS/HTTP/body quá chậm | Timeout, DNS, CPU, proxy delays |

**Không áp một bản vá duy nhất cho mọi lỗi**. Bằng chứng quan trọng nhất là <code>lastError</code>, URL thực của target, HTTP status (nếu có) và logs cả hai phía, đồng thời bảo vệ secret fields khỏi bị log.

## 24. <code>promtool check config</code> kiểm cái gì?

Trước khi dùng cấu hình:

~~~bash
# Trên môi trường build/staging có promtool cùng release Prometheus:
promtool check config /etc/prometheus/prometheus.yml
~~~

<code>promtool</code> giúp kiểm YAML/syntax/rules và một số ràng buộc schema theo phiên bản. Nó **không đủ để chứng minh**:

- Private CA thực sự được target dùng đúng chain hay không.
- DNS SAN/SNI khớp endpoint khi runtime thực hiện handshake.
- Client cert/key được server đích chấp nhận theo policy.
- Token có đúng scope/audience/chưa expiry hay không.
- Secret volume đã mount, process UID có quyền đọc ở đúng runtime container.
- Proxy/Ingress không redirect request sang host lạ.
- Target trả Prometheus metrics parse được và số series đúng kỳ vọng.

**Nghiệm thu** cần cả kiểm config, canary end-to-end từ network namespace của Prometheus, và Prometheus Targets API readback.

## 25. Các công cụ kiểm chứng chỉ không làm lộ private key

Trên sandbox hoặc máy được cấp quyền, có thể xem thông tin **public certificate**:

~~~bash
# READ-ONLY: metadata public certificate, không in private key.
openssl x509 -in /etc/prometheus/certs/scraper-client.pem \
  -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage

# READ-ONLY: kiểm certificate CA công bố.
openssl x509 -in /etc/prometheus/certs/target-ca.pem \
  -noout -subject -issuer -dates
~~~

Lưu ý phiên bản OpenSSL có khác biệt trong việc xử lý nhiều <code>-ext</code> options; có thể chạy riêng một <code>-ext subjectAltName</code> nếu bản hiện tại không xuất cả hai. Không chạy lệnh in private key ra stdout hoặc gửi nó cho hệ thống quan sát/AI chat.

Kiểm certificate qua network **không dùng client credential**:

~~~bash
# READ-ONLY đến đúng endpoint được cấp quyền.
openssl s_client \
  -connect metrics-api.example.internal:9443 \
  -servername metrics-api.example.internal \
  -CAfile /etc/prometheus/certs/target-ca.pem \
  -verify_return_error </dev/null
~~~

Thành công kiểm server TLS không tự chứng minh mTLS đã hoàn tất, vì target có thể **bắt buộc client certificate** và từ chối trước/sau khi nhận certificate request. Khi cần thử mTLS, dùng một **canary identity được cấp quyền**, không mang private key production ra laptop hoặc ghi nó vào log.

## 26. <code>curl</code> có xác minh TLS: mẫu chỉ đọc

Test HTTPS GET trên sandbox với CA được cấp:

~~~bash
# READ-ONLY: không bỏ verify, không dump credentials ra logs.
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/target-ca.pem \
  'https://metrics-api.example.internal:9443/metrics'
~~~

Nếu cần client cert:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/target-ca.pem \
  --cert /etc/prometheus/certs/canary-client.pem \
  --key /etc/prometheus/secrets/canary-client.key \
  'https://metrics-api.example.internal:9443/metrics'
~~~

Lệnh trên **không đưa password/token vào command-line arguments**, nhưng có thể khiến metrics exposition hiện trên terminal — mà chính metrics đôi khi chứa label/hostnames nhạy cảm. Có thể redirect output tới công cụ lọc nội bộ được cấp quyền; không gửi body lên dịch vụ công khai. Nếu cần Bearer auth, tránh <code>curl --verbose</code> vì có thể lộ Authorization headers, và không đưa token thật vào shell history.

## 27. Target state: <code>up=0</code> là kết quả, không phải nguyên nhân

Từ Prometheus:

~~~promql
# Tình trạng scrape target hiện tại.
up{job="payments-mtls"}

# Thời gian scrape gần nhất.
scrape_duration_seconds{job="payments-mtls"}

# Samples scraper đã nhận.
scrape_samples_scraped{job="payments-mtls"}

# Số samples còn lại sau metric relabeling.
scrape_samples_post_metric_relabeling{job="payments-mtls"}
~~~

API để xem lỗi cụ thể:

~~~bash
# READ-ONLY: xem health/lastError/lastScrape/scrapeUrl từng target.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

<code>up=0</code> có thể do TLS, auth, port, timeout, HTTP response hoặc parse error. **Chỉ riêng up không phân biệt các nguyên nhân.** <code>up=1</code> chỉ nói scrape thành công; nó không có nghĩa target không bị lộ public hoặc HTTP auth đủ least privilege.

## 28. Certificate expiry monitoring không thể chỉ nhìn <code>up</code>

Nếu certificate của exporter hết hạn sau 7 ngày, job vẫn có thể <code>up=1</code> cho tới ngày hết hạn. Cần đo và alert **trước** mốc đó. Có nhiều nguồn:

- Certificate monitoring exporter/blackbox module có hỗ trợ kiểm expiry qua handshake.
- CA/secret management system xuất metrics về thời hạn credential.
- Công cụ nội bộ kiểm định certificate của các endpoint được phép theo lịch.

Ví dụ khi blackbox exporter được cấu hình đúng và xuất:

~~~promql
# Unix timestamp chứng chỉ TLS sẽ hết hạn, đơn vị seconds.
probe_ssl_earliest_cert_expiry

# Còn bao nhiêu ngày đối với endpoint được probe.
(probe_ssl_earliest_cert_expiry - time()) / 86400
~~~

**Caveat:** Metrics có thể không tồn tại nếu blackbox module/protocol không probe TLS hoặc certificate path mong muốn. Kiểm exporter version/module/labels, không mặc định nó giám sát đúng cả **client cert của Prometheus**. Certificate của target và certificate khách cần theo dõi **riêng**.

## 29. Prometheus Operator <code>ServiceMonitor</code>: TLS và HTTP auth

Với Prometheus Operator, thay vì chỉnh trực tiếp <code>prometheus.yml</code>, bạn thường khai báo TLS/auth ở **endpoint của ServiceMonitor**. Ví dụ:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: payments-secure
  namespace: monitoring
  labels:
    release: production-monitoring
spec:
  namespaceSelector:
    matchNames:
      - payments
  selector:
    matchLabels:
      app: payments-metrics
  endpoints:
    - port: https-metrics
      scheme: https
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s
      tlsConfig:
        serverName: payments-metrics.payments.svc
        ca:
          secret:
            name: payments-metrics-trust
            key: ca.crt
        cert:
          secret:
            name: payments-scrape-client
            key: tls.crt
        keySecret:
          name: payments-scrape-client
          key: tls.key
      authorization:
        type: Bearer
        credentials:
          name: payments-scrape-token
          key: token
~~~

Đây là **ví dụ CRD theo API concept của Operator**: trường <code>tlsConfig.ca</code>/<code>cert</code> là SecretOrConfigMap selectors, <code>keySecret</code> là SecretKeySelector, và <code>authorization.credentials</code> trỏ tới Secret. **Tên fields, quyền tham chiếu Secret, scope namespace, và hỗ trợ version cần được đối chiếu với Operator CRD đang cài**. Không dán nguyên manifest lên production hoặc coi những Secret giả định này đã tồn tại.

### Điểm cần xem

- <code>spec.selector.matchLabels</code> khớp **Service labels** (không phải Pod labels); <code>port</code> là named Service port.
- Prometheus CR <code>serviceMonitorSelector</code> và <code>serviceMonitorNamespaceSelector</code> chọn đúng ServiceMonitor.
- Secrets/certificates nằm đúng namespace theo quy tắc CRD, Prometheus Operator được phép đọc và sinh config tương ứng.
- <code>serverName</code> khớp SAN của **endpoint TLS thực sự được kết nối**, có thể là Service, proxy hoặc gateway.
- Bearer + mTLS chỉ phối hợp thành công khi server thật sự đòi cả hai; nếu không cần cả hai, giảm bề mặt secrets.
- Kiểm generated scrape config và Targets API; <code>kubectl apply</code> thành công không chứng minh TLS handshake đã thành công.

## 30. ServiceMonitor không đồng nghĩa Prometheus đang sử dụng Secret

Một ServiceMonitor có thể tồn tại nhưng không có target nào vì selector/namespace/port sai. Khi đó cũng **không có lời gọi TLS scrape** đến target để kiểm chứng chứng chỉ.

Các bước xác minh:

1. Prometheus CR đã chọn ServiceMonitor?
2. Service có named port và Endpoints/EndpointSlices theo selector?
3. Operator đã reconcile/reload config không lỗi?
4. Trong Prometheus Targets API, scrape URL đúng host, port, scheme, path?
5. Target có <code>health="up"</code> không? Nếu down, <code>lastError</code> phản ánh TLS hay auth?
6. Secret có được chuyển thành files/secret config ở runtime theo version và RBAC?

Đừng cấp quyền đọc tất cả Secrets trong cluster chỉ để làm một ServiceMonitor “hoạt động”. Thiết kế scope phù hợp Prometheus Operator security model.

## 31. Service discovery và relabeling có thể làm thay đổi endpoint được tin cậy

Một scrape job có thể dùng Kubernetes SD hoặc file SD rồi relabel:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_service_annotation_prometheus_io_scheme]
    target_label: __scheme__
  - source_labels: [__meta_kubernetes_service_annotation_prometheus_io_path]
    target_label: __metrics_path__
~~~

Đây là **mẫu anti-pattern nếu annotation có thể bị sửa bởi người không đáng tin**: kẻ có quyền sửa annotations có thể đổi từ <code>https</code> sang <code>http</code> hoặc trỏ tới path có dữ liệu nhạy cảm. Tài liệu Prometheus Security Model nhấn mạnh SD + relabeling có thể trao một phần quyền quyết định scrape targets cho người thay metadata.

Để giảm rủi ro:

- Cố định <code>scheme: https</code> cho jobs cần TLS, đừng tin annotation không kiểm soát để hạ cấp.
- Giới hạn SD theo namespace/labels/selector được quản trị và target allowlist.
- Không cho job có Bearer credentials truy cập targets tùy ý do một tenant khác kiểm soát.
- Kiểm <code>__address__</code>, <code>__scheme__</code>, <code>__metrics_path__</code> sau relabeling, không chỉ trước discovery.
- Đặt boundary riêng cho exporter kiểu Blackbox/SNMP có thể truy cập hosts theo HTTP query parameters.

## 32. Redirect và proxy: đường đi của credential có thể thay đổi

<code>follow_redirects</code> trong HTTP client config mặc định thường là <code>true</code>. Nếu endpoint ban đầu trả 302/307 đến một hostname khác, Prometheus/HTTP client có thể thực hiện request mới theo chính sách redirect và auth header forwarding của phiên bản Go/Prometheus.

Không dựa vào một giả định mơ hồ rằng mọi credentials **luôn được chuyển** hoặc **không bao giờ được chuyển** sang bất kỳ host nào. Chính sách thực tế phụ thuộc code HTTP client, origins và header types. Với endpoint metrics có token nhạy cảm, cân nhắc:

~~~yaml
scrape_configs:
  - job_name: "sensitive-metrics-no-redirect"
    scheme: https
    follow_redirects: false
    static_configs:
      - targets: ["metrics-secure.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/target-ca.pem
    authorization:
      credentials_file: /etc/prometheus/secrets/metrics-token
~~~

Nếu target trả 301/302, hãy sửa URL/path/proxy route **đúng đích** thay vì cho phép redirect vô hạn. Việc bật proxy outbound hoặc <code>proxy_from_environment</code> cũng làm thay đổi network trust boundary: HTTP proxy CONNECT, CA trust và DNS tại proxy phải được security review.

## 33. TLS không thay thế NetworkPolicy, firewall và quota

HTTPS/mTLS bảo vệ danh tính và traffic, nhưng chưa đủ:

- Endpoint <code>/metrics</code> có thể chứa topology, IDs, error labels, client names, hostnames; đừng coi metrics là dữ liệu bí mật đã tự được kiểm soát.
- Port exporter không nên mở công khai Internet nếu không có lý do; giới hạn ingress theo network policy/firewall.
- Một client đã xác thực có thể liên tục scrape quá nhanh gây CPU/memory pressure hoặc Denial-of-Service (DoS).
- Lưu lượng TLS và serialization lớn có thể làm exporter/sidecar/Prometheus CPU tăng.
- Tổ chức multi-tenant cần identity và quyền theo tenant, không chỉ một CA chung.
- Khi target bị compromise, dữ liệu metrics có thể bị giả mạo; authentication chỉ xác minh một phần xuất xứ, không bảo đảm nội dung instrumentation đúng.

Tài liệu Prometheus Security Model xem việc bảo vệ runtime configuration, network và service discovery là trách nhiệm của operator. **Scrape thành công qua mTLS không có nghĩa endpoint an toàn trước mọi mối đe dọa**.

## 34. Lab A — Kiểm CA, SAN và HTTPS chỉ đọc

**Điều kiện:** một metrics sandbox HTTPS được cấp quyền, có public certificate và CA bundle được quản trị. Không bật <code>insecure_skip_verify</code>; không dùng credential production trên máy lạ.

### Bước 1 — Đối chiếu danh tính máy chủ

Ghi lại:

~~~text
Expected URL: https://metrics-lab.example.internal:9443/metrics
Expected server DNS SAN: metrics-lab.example.internal
Trusted CA file: /etc/prometheus/certs/lab-ca.pem
TLS min policy: TLS 1.2 trở lên
~~~

### Bước 2 — Kiểm chain qua OpenSSL

~~~bash
# READ-ONLY trên đúng endpoint sandbox.
openssl s_client \
  -connect metrics-lab.example.internal:9443 \
  -servername metrics-lab.example.internal \
  -CAfile /etc/prometheus/certs/lab-ca.pem \
  -verify_return_error </dev/null
~~~

Quan sát verification result, certificate chain, SAN và dates. Không coi việc TCP connect thành công là đủ.

### Bước 3 — GET với curl giữ verify

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/lab-ca.pem \
  'https://metrics-lab.example.internal:9443/metrics'
~~~

Nếu target đòi mTLS/HTTP auth, request này có thể không trả 200 dù **server TLS verification đã hợp lệ**. Ghi chính xác ranh giới lỗi thay vì gộp thành “TLS không hoạt động”.

### Bước 4 — Nghiệm thu

**PASS lab A** khi người học giải thích CA vs SAN vs SNI, biết vì sao TLS handshake có thể đạt nhưng HTTP 401, và không dùng <code>-k</code> như tiêu chuẩn thành công.

## 35. Lab B — mTLS client certificate và khóa riêng

Sử dụng **client identity dành riêng cho canary/sandbox** được issuer phát hành. Không copy private key production vào laptop hoặc ghi nó trong tài liệu.

### Bước 1 — Kiểm public client certificate

~~~bash
openssl x509 \
  -in /etc/prometheus/certs/lab-client.pem \
  -noout -subject -issuer -dates -ext extendedKeyUsage
~~~

Đảm bảo certificate phù hợp <code>clientAuth</code> profile và thời hạn.

### Bước 2 — GET dùng certificate đúng

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/lab-server-ca.pem \
  --cert /etc/prometheus/certs/lab-client.pem \
  --key /etc/prometheus/secrets/lab-client.key \
  'https://metrics-lab.example.internal:9443/metrics'
~~~

Ở server logs/telemetry, kiểm identity được chấp nhận và policy cho phép scrape. Nếu HTTP 403 sau handshake, target có thể đã nhận client certificate nhưng từ chối quyền đọc metrics.

### Bước 3 — Phân biệt ba failure modes

| Lỗi giả định | Ranh giới nghi ngờ |
|---|---|
| Client không tin certificate server | CA/SAN server trust |
| Server báo cần client cert / bad certificate | Client cert/key/EKU/trusted client CA |
| Handshake thành công nhưng HTTP 403 | Target authorization policy |

**PASS lab B:** chứng minh có xác minh certificate **hai chiều**, kết luận theo logs/handshake/HTTP status, không vô hiệu verify và không in private key.

## 36. Lab C — Bearer token + TLS qua một target canary

### Bước 1 — Chuẩn bị token bằng secret mechanism

Token phải có quyền **metrics.read** hoặc scope tương ứng và thuộc đúng audience/tenant. Secret file được mount sẵn trong container canary theo quyền tối thiểu.

### Bước 2 — Cấu hình scrape sandbox

~~~yaml
scrape_configs:
  - job_name: "metrics-bearer-canary"
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["metrics-lab.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/lab-ca.pem
      min_version: TLS12
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/lab-metrics-token
~~~

### Bước 3 — Kiểm YAML và runtime

~~~bash
# SANDBOX ONLY: kiểm cấu hình theo phiên bản promtool thực.
promtool check config /etc/prometheus/prometheus.yml

# READ-ONLY sau khi sandbox có config:
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Trong Targets API kiểm scrape URL, status và lastError. Khi Bearer token thiếu/sai, target có thể trả 401/403; khi CA sai, handshake thất bại trước HTTP. **Không in token, không đặt token trong label**.

**PASS lab C:** canary ghi samples đúng phạm vi và TLS verification vẫn bật; biết cách tách error x509 với unauthorized.

## 37. Lab D — Phân loại lỗi bằng Targets API

**Mục tiêu:** xem một scrape failure xảy ra ở lớp nào. Dùng sandbox có thể mô phỏng các tình huống mà không chạm production. Nếu không có sandbox, phân tích bảng fixture thay vì cố tạo lỗi thật.

~~~bash
# READ-ONLY: target details, gồm scrapeUrl, health, lastError.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'

# READ-ONLY: Prometheus đang chạy phiên bản nào.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/buildinfo'
~~~

Các dữ kiện giả định:

| Target | lastError / status | Nguyên nhân trước tiên cần phân loại |
|---|---|---|
| A | <code>x509: unknown authority</code> | Prometheus không tin CA server |
| B | <code>x509: valid for api.internal, not 10.1.0.4</code> | SAN/DNS mismatch |
| C | <code>remote error: tls: certificate required</code> | Client mTLS certificate không có/không đúng |
| D | <code>server returned HTTP status 401</code> | HTTP credentials thiếu/sai/hết hạn |
| E | <code>server returned HTTP status 404</code> | Wrong <code>metrics_path</code> hoặc route |
| F | <code>context deadline exceeded</code> | Connect/TLS/HTTP/body mất quá thời gian |
| G | HTTP 200 nhưng parse error | Response không hợp metrics exposition |

Nêu ba mức bằng chứng cho từng dòng: lỗi ở client Prometheus, log exporter/proxy và cấu hình đã nạp. **Không tăng scrape timeout để sửa 401** và không thay CA để sửa 404.

**PASS lab D:** tìm đúng ranh giới network/TLS/HTTP/parse, xác định phép kiểm chỉ đọc tiếp theo và không lộ credentials.

## 38. Lab E — Kiểm SNI và SAN với cùng endpoint IP

Một sandbox HTTPS lắng nghe ở <code>10.30.40.50:9443</code>, nhưng certificate chỉ có DNS SAN <code>metrics-node.example.internal</code>.

### Thử cách 1: kết nối qua IP với tên TLS đúng

~~~yaml
scrape_configs:
  - job_name: ip-canary
    scheme: https
    static_configs:
      - targets: ["10.30.40.50:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/lab-ca.pem
      server_name: metrics-node.example.internal
~~~

**Yêu cầu:** server certificate đã được CA tin cậy ký và chứa đúng DNS SAN. Nếu server đòi HTTP Host header tương ứng, hãy ưu tiên scrape bằng DNS thực tế phù hợp thay vì cố che mọi vấn đề routing bằng <code>server_name</code>.

### Thử cách 2: kết nối bằng DNS hợp lệ

~~~yaml
static_configs:
  - targets: ["metrics-node.example.internal:9443"]
~~~

Với trường hợp 2, không cần override server_name nếu DNS resolution và certificate phù hợp. Điều này giảm rủi ro shared SNI khi job có nhiều targets.

**PASS lab E:** chứng minh <code>scheme:https</code>, DNS lookup, server_name/SNI và SAN là các khái niệm khác nhau; không kết luận sử dụng IP nhất thiết phải <code>insecure_skip_verify:true</code>.

## 39. Lab F — Canary rotate CA/client certificate

**Chỉ thực hiện trong PKI sandbox** hoặc hệ thống thử nghiệm được phép. Không sửa trust root hoặc client certificates production khi chưa có change plan.

### Pha 1: baseline

Ghi:

~~~text
Root CA current: CA-v1
Exporter cert:    leaf-v1
Scraper client:   scraper-v1
Scrape interval:  30s
Expected up:      1
~~~

### Pha 2: trust overlap

Đưa **CA-v2** vào trust bundles phù hợp ở cả server/client (nếu cả hai issuer được thay), trong khi CA-v1 vẫn được chấp nhận theo policy. Canary kiểm:

- Server certificate với chain mới được Prometheus verify.
- Client certificate mới được target chấp nhận với đúng identity/scope.
- Bearer token (nếu có) vẫn hợp lệ; không gộp nhiều biến cùng lúc.
- Prometheus đã đọc file mới, không giữ cache configuration/Secret cũ.

### Pha 3: chuyển và thu hồi

Sau khi monitoring qua đủ nhiều scrape cycles và xác nhận canary, thay cert/token cũ và thu hồi CA-v1 theo kế hoạch đã duyệt. Nếu hỏng, rollback bằng **credential còn hợp lệ** và trust bundle được quản lý; không đặt <code>insecure_skip_verify:true</code>.

**PASS lab F:** có thời gian cutover, kiểm expiry/cert identity, scrape health, quy trình rollback và không tiết lộ secret material.

## 40. Case study A — Self-signed cert khiến scrape x509, nhóm muốn tắt verify

Nhóm triển khai exporter sau TLS proxy bằng certificate do CA nội bộ ký. Prometheus target DOWN:

~~~text
up{job="payments-mtls"} = 0
lastError = x509: certificate signed by unknown authority
~~~

**Nguyên nhân:** target dùng HTTPS nhưng Prometheus không tin CA đó hoặc chain không đầy đủ. Đây không nhất thiết là “cert tự ký leaf” theo nghĩa certificate không có issuer; đôi khi intermediate thiếu cũng gây thông báo tương tự.

### Hướng xử lý

1. Xác minh target đúng hostname/port/proxy và server certificate SAN.
2. Lấy **public CA bundle** từ kênh PKI đáng tin, không từ chính endpoint chưa được xác thực.
3. Mount vào container Prometheus bằng secret/config distribution được quản trị.
4. Cấu hình <code>tls_config.ca_file</code> trong đúng scrape job.
5. Kiểm file quyền đọc, chạy <code>promtool check config</code>, canary GET/Targets API.
6. Khi <code>up=1</code>, xác minh certificate verification còn bật và target data hợp lệ.

**Không** dùng <code>insecure_skip_verify</code> làm lời giải cuối. Nó loại bỏ chính bước xác minh máy chủ cần thiết để tin endpoint.

## 41. Case study B — mTLS đã đúng nhưng target trả 403

Target Envoy yêu cầu client certificate do CA của workload identity cấp. Prometheus có cert/key hợp lệ, TLS handshake hoàn tất, nhưng metrics path trả 403:

~~~text
TLS: success
HTTP: 403 Forbidden
Identity (proxy log): spiffe://prod/monitoring/prometheus
Requested path: /metrics
~~~

Điều này có thể có nghĩa client đã được xác thực nhưng **không nằm trong allowlist quyền scrape** hoặc policy chỉ cho đọc một subset resources. Các bước:

1. Xác minh proxy đã nhận và xác thực identity nào.
2. Kiểm AuthorizationPolicy ở server/proxy và path/port.
3. Đối chiếu service account/tenant/namespace cho quyền chỉ đọc <code>/metrics</code>.
4. Cấp đúng quyền qua GitOps/security review, không dùng CA chung để cho mọi clients truy cập.
5. Kiểm lại 403→200 mà không hạ TLS, xác nhận metrics body parse được.

**Bài học:** mTLS chứng minh danh tính, không tự trao mọi quyền HTTP. Mở rộng quyền quá mức để loại 403 là một lỗ hổng vận hành.

## 42. Case study C — Secret rotation làm một nửa scrape jobs mất dữ liệu

Sau khi Kubernetes Secret được cập nhật, một số Prometheus pods scrape khỏe, số khác liên tục có 401 hoặc TLS <code>bad certificate</code>. Có thể:

- Secret mount qua <code>subPath</code> không nhận update tự động như thư mục Secret volume thông thường.
- Replica khác nhau đang giữ version credential khác nhau do rollout/reload lệch.
- Server proxy chưa tin CA mới trên mọi nodes.
- Issuer phát cert mới với SAN/EKU/policy khác.
- Prometheus version/client transport không nạp lại cert hoặc token như người vận hành kỳ vọng.

### Xác minh theo thứ tự

1. Ghi revision của Secret/issuer **không in nội dung**.
2. So file certificate **public metadata** và dates giữa các Prometheus replicas theo cách được phép.
3. Kiểm secret volume mount, pod UID/restart time, agent logs và target lastError.
4. Kiểm target proxy đang chấp nhận **CA/client identity nào**.
5. Trước khi thu hồi credential cũ, giữ overlap trust theo runbook và làm canary.
6. Ghi phạm vi samples thiếu và ảnh hưởng recording/alerting rules trong thời gian lỗi.

**Bài học:** <code>kubectl get secret</code> thành công không chứng minh mỗi HTTP client đã sử dụng credential mới; phải đo **end-to-end scrape**.

## 43. Case study D — Redirect từ metrics endpoint sang tên miền khác

Một metrics endpoint bắt đầu trả HTTP 302 đến <code>https://metrics-new.example.net/metrics</code> sau khi đổi Ingress. Cùng thời điểm đó, ServiceAccount token có quyền đọc nhãn Kubernetes object được gắn vào scrape job.

**Nguy cơ:** request ra ngoài domain được dự kiến có thể vượt trust/authorization boundary; cách client chuyển Authorization header giữa hostnames tùy HTTP stack và không nên dựa vào behavior chưa kiểm chứng. Cách xử lý:

1. Dừng giả định “redirect harmless”: xác minh destination domain thuộc quyền quản trị và có CA/SAN hợp lệ.
2. Có thể đặt <code>follow_redirects: false</code> trong job nhạy cảm và sửa cấu hình URL sang endpoint canonical đã duyệt.
3. Xác minh SD/relabel không bị tenant không đáng tin sửa hostname.
4. Thử canary với credential ít quyền và theo dõi proxy/security logs đã được redact.
5. Chỉ bật redirect khi có lý do và policy về cross-host identity/headers/TLS validation.

**Bài học:** TLS verify trên hostname ban đầu không cho phép mọi redirect target nhận cùng quyền truy cập.

## 44. Runbook xử lý scrape target DOWN khi bật TLS/xác thực

Giữ nguyên tắc **phân loại trước, sửa một nguyên nhân mỗi lần, kiểm chứng end-to-end**.

### Bước 1 — Xác định target và thời điểm

Ghi:

~~~text
Job: payments-mtls
Expected scrape scheme: https
Expected endpoint: payments-metrics.example.internal:9443/metrics
First failed scrape UTC: ...
Prometheus version: ...
Target server/proxy version: ...
lastError: ...
Previous successful timestamp: ...
~~~

Không đưa token/password/private key vào incident ticket. Nếu <code>scrapeUrl</code> chứa credential vì một cấu hình cũ, redact trước khi lưu.

### Bước 2 — Đọc lỗi từ Prometheus, không đoán theo <code>up</code>

~~~bash
# READ-ONLY trên API được cấp quyền.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config'
~~~

API config có thể che một số secret fields nhưng vẫn có thông tin topology và filenames nhạy cảm; không công khai output. Xác định runtime scrape URL và xem có phải relabeling đã đổi <code>__scheme__</code>, <code>__address__</code>, <code>__metrics_path__</code>.

### Bước 3 — Chỉ ra ranh giới xảy ra lỗi

| Ranh giới | Dấu hiệu |
|---|---|
| DNS/TCP | Không resolve, no route, connection refused, timeout |
| TLS server verification | x509 unknown authority, SAN mismatch, expired |
| mTLS client authentication | client cert required/bad cert/handshake reject |
| HTTP auth | 401/403, sai token, scope, RBAC |
| HTTP routing | 301/302 redirect, 404, wrong path |
| Metrics exposition | 200 nhưng Prometheus parse fail |
| Append/time series | Sample/label collision hoặc out-of-order theo logs/version |

Nếu lỗi rõ là <code>x509</code>, **đừng sửa Alertmanager hoặc PromQL**; chúng nằm sau scrape và không thể cứu handshake. Nếu lỗi 401, **đừng tăng timeout**.

### Bước 4 — Đối chiếu trust material và endpoint

Tìm certificate public metadata, CA issuer, SAN, EKU, hạn dùng, server-side logs. Kiểm **đúng tệp** đang mount trong **Pod Prometheus đang lỗi**, không chỉ máy quản trị. Với mTLS, kiểm cả client cert chain/trusted client CA và chính sách identity ở target.

### Bước 5 — Kiểm HTTPS canary từ network path tương đương

Canary phải ở một môi trường được cấp quyền có:

- Network policy/routing/DNS tương đương Prometheus.
- Same CA trust với Prometheus hoặc được chủ đích mô phỏng.
- Credential canary riêng (nếu mTLS/Bearer) để không làm lộ production credential.
- Không dùng <code>--insecure</code>, không bật redirect tự do.

Nếu curl thành công trên laptop nhưng Prometheus vẫn fail, có thể do **filesystem mount, Service DNS, proxy, token audience hoặc CA khác** giữa hai môi trường. Điều này phải được ghi vào bằng chứng.

### Bước 6 — Chỉnh trong GitOps/Operator và validate

Chọn đúng sửa lỗi:

- CA/SAN → issuer/certificate/trust bundle/hostname.
- mTLS client → client cert/key/trust/identity.
- Authorization → token/password/permission.
- Routing → scrape URL, proxy rule/ServiceMonitor port/path.
- Timeout → sau khi chứng minh latency thật là nguyên nhân.

Chạy <code>promtool check config</code> theo version; với Operator, kiểm manifest CRD/selector, generated scrape config. **Không sửa production filesystem trực tiếp** nếu hạ tầng được GitOps quản lý; thay đổi sẽ mất khi reconcile và khó audit.

### Bước 7 — Verify sau rollout

Chờ đủ vài scrape cycles:

~~~promql
up{job="payments-mtls"}
scrape_duration_seconds{job="payments-mtls"}
scrape_samples_scraped{job="payments-mtls"}
~~~

Kiểm <code>lastError</code> rỗng, scrape success, sample counts hợp lý, không tăng cardinality bất thường, recording/alerting rules có dữ liệu trở lại. Nếu có nhiều HA replicas, kiểm **từng scraper** chứ không chỉ một global query đã dedup.

### Bước 8 — Kết thúc bằng bằng chứng an toàn

Incident được đóng khi:

1. Server TLS validation còn bật.
2. Cert chain/SAN/expiry khớp policy.
3. mTLS hoặc HTTP authorization đúng identity/permission.
4. Không phát tán credentials sang logs/ticket.
5. Scrape data và alerts hoạt động trong các phiên bản triển khai.
6. Có owner và kế hoạch rotation/rollback.

## 45. Bảng tra cứu nhanh: lỗi, giả thuyết và cấm làm

| Tình huống | Giả thuyết cần kiểm | Không nên làm |
|---|---|---|
| x509 unknown authority | Sai root/intermediate CA | Bật <code>insecure_skip_verify</code> |
| x509 mismatch | DNS/SAN/SNI sai | Đổi server_name tùy tiện không kiểm cert |
| Cert expired | Issuer/renewal job lỗi | Lùi clock của process/server |
| mTLS certificate required | Thiếu client cert/key | Dùng Bearer thay mTLS nếu server đòi cert |
| mTLS bad cert | Client trust/EKU/chain/policy | Import toàn bộ CA không kiểm soát |
| 401 after TLS | Token/password sai hoặc không được gửi | Mở metrics endpoint public |
| 403 after TLS | Xác thực có thể đạt nhưng role/scope sai | Cấp <code>cluster-admin</code> |
| 404 path | Sai metrics_path/rewrite | Tắt xác thực |
| 302 sang domain khác | Canonical URL/proxy redirect thay đổi | Tin mọi redirect target với cùng credential |
| Timeout | Connection/handshake/body chậm | Tăng timeout vô hạn |
| UP=1 nhưng KSM/metrics không đủ | Exporter trả ít metrics hoặc role không đủ | Xem up là đủ |
| OAuth token URL x509 | IdP TLS CA/SAN sai | Chỉ sửa target TLS CA |
| Secret mới không được nhận | SubPath mount/cache/reload behavior | In token/key vào log để so sánh |
| Một replica UP, một replica DOWN | Secret revisions hoặc node network khác | Kết luận toàn HA khỏe từ query aggregate |
| Job có <code>basic_auth</code> và <code>authorization</code> | Xung đột HTTP config | Giữ cả hai để “tăng bảo mật” |
| Job lấy scheme từ untrusted annotation | SD/relabel trust boundary | Cho tenant chọn bất kỳ URL HTTPS/HTTP |
| Cert gần hết hạn nhưng up=1 | Chưa đến expiry | Chờ certificate hết hạn mới xử lý |
| Metrics endpoint HTTPS nhưng trả sensitive labels | Authorization/network policy thiếu | Coi TLS là bảo mật dữ liệu hoàn chỉnh |

## 46. Câu hỏi tự đánh giá có đáp án

**1. Khi scrape target HTTPS, Prometheus đóng vai trò HTTP client hay server?**

**Đáp án:** HTTP **client**. Exporter hoặc proxy trước exporter là HTTPS server.

**2. <code>scheme: https</code> tự bảo đảm client certificate authentication không?**

**Đáp án:** không. Nó dùng HTTPS; để mTLS cần client certificate/key phía Prometheus và target phải yêu cầu/xác minh certificate ấy.

**3. <code>ca_file</code> phía Prometheus có tác dụng gì?**

**Đáp án:** chứa CA trust bundle giúp Prometheus xác minh certificate của **server target**.

**4. <code>cert_file</code> và <code>key_file</code> trong scrape TLS config dùng cho gì?**

**Đáp án:** certificate và private key **khách Prometheus** khi target yêu cầu mTLS.

**5. Certificate server do CA đúng cấp nhưng SAN sai thì kết nối có được chấp nhận không?**

**Đáp án:** không theo TLS verification bình thường. Cả chain và hostname/SAN phải phù hợp.

**6. SNI khác SAN ở đâu?**

**Đáp án:** SNI là tên client gửi khi TLS handshake để server chọn certificate/virtual host; SAN là tập identities mà certificate chứng nhận và client kiểm.

**7. Khi scrape qua IP nhưng certificate chỉ có DNS SAN, phải tắt verify không?**

**Đáp án:** không. Ưu tiên DNS trong SAN hoặc cấu hình <code>server_name</code> có kiểm chứng đối với endpoint do bạn quản trị.

**8. <code>server_name</code> là cấu hình riêng cho mỗi target discovered không?**

**Đáp án:** không tự động; nó thuộc TLS HTTP client config cấp scrape job, cần tách jobs/định danh nếu mỗi target có SNI khác.

**9. HTTPS có nghĩa bất cứ client nào trong mạng đều bị xác thực không?**

**Đáp án:** không. Server TLS xác thực máy chủ và mã hóa kết nối; client cần Basic/Bearer/mTLS hoặc cơ chế khác nếu policy yêu cầu.

**10. mTLS có đồng nghĩa client được cấp quyền đọc mọi metric không?**

**Đáp án:** không. Server vẫn cần authorization policy theo client identity, tenant và path.

**11. Có thể dùng cả mTLS và Bearer token không?**

**Đáp án:** có nếu target yêu cầu: TLS client cert và HTTP Authorization là hai lớp độc lập.

**12. Có nên cấu hình <code>basic_auth</code> cùng <code>authorization</code> và <code>oauth2</code> không?**

**Đáp án:** không; các HTTP auth configurations này loại trừ nhau trong cùng HTTP client config.

**13. Basic Authentication tự mã hóa username/password không?**

**Đáp án:** không. Basic chỉ Base64 encode header; cần TLS để bảo vệ trên đường truyền.

**14. Bearer token đặt ở đâu trong Prometheus?**

**Đáp án:** ưu tiên <code>authorization.type: Bearer</code> và <code>authorization.credentials_file</code> trong đúng scrape job.

**15. Có nên dùng <code>bearer_token_file</code> ở mọi Prometheus release mới?**

**Đáp án:** không mặc định; nhiều release xem nó là legacy/deprecated. Kiểm schema phiên bản và ưu tiên <code>authorization</code> phù hợp.

**16. Một OAuth2 scrape job cần TLS cho mấy endpoints?**

**Đáp án:** ít nhất có thể là **hai**: token URL và metrics target, mỗi bên có CA/SAN riêng.

**17. Lỗi x509 khi lấy OAuth token có được sửa bằng target <code>tls_config.ca_file</code> không?**

**Đáp án:** không nhất thiết. Phải kiểm <code>oauth2.tls_config</code> của IdP/token endpoint.

**18. Vì sao secret nên nằm trong <code>credentials_file</code> thay vì <code>credentials</code> plaintext?**

**Đáp án:** để tránh commit hoặc lộ secret trong cấu hình; vẫn phải bảo vệ file và kiểm runtime rotation.

**19. Có nên đặt token vào Prometheus label <code>token=...</code> không?**

**Đáp án:** không. Labels đi vào TSDB và có thể query qua API; làm vậy biến secret thành telemetry.

**20. Tại sao <code>insecure_skip_verify: true</code> không phải cách sửa x509 đúng?**

**Đáp án:** nó bỏ xác minh server, mở nguy cơ MITM/giả endpoint và lộ HTTP credentials.

**21. Lỗi <code>unknown authority</code> ưu tiên kiểm gì?**

**Đáp án:** CA trust bundle, certificate chain/root/intermediate và file mount trong container Prometheus.

**22. Lỗi <code>certificate is valid for X, not Y</code> ưu tiên kiểm gì?**

**Đáp án:** DNS/SAN, target address sau relabeling, <code>server_name</code> và certificate thực sự được proxy trả về.

**23. HTTP 401 chứng minh CA sai không?**

**Đáp án:** không. HTTP 401 thường xảy ra **sau** khi TLS đã thiết lập; xem HTTP credentials, expiry và target auth.

**24. HTTP 403 sau mTLS thành công có thể là vấn đề gì?**

**Đáp án:** target đã xác thực client identity nhưng từ chối quyền, tenant/scope/path hoặc RBAC không đủ.

**25. Lỗi 404 metrics path nên sửa CA trước không?**

**Đáp án:** không. Kiểm <code>metrics_path</code>, proxy/Ingress rewrite và URL.

**26. <code>promtool check config</code> có xác minh server certificate của target qua mạng không?**

**Đáp án:** không. Nó chủ yếu validate cấu hình theo schema; cần canary handshake và Targets API readback.

**27. <code>--web.config.file</code> có cấu hình TLS outbound scrape không?**

**Đáp án:** không. Đó là HTTPS/auth cho Prometheus web/API **inbound**.

**28. Mỗi lần đổi cert Kubernetes Secret thì mọi Prometheus Pod tự dùng cert mới ngay không?**

**Đáp án:** không bảo đảm. Phụ thuộc mount/update, subPath, file reading/caching và phiên bản/rollout; cần kiểm từng replica.

**29. CA cho server certificate và CA cho client certificate có bắt buộc giống nhau?**

**Đáp án:** không. Mỗi hướng xác minh có trust store/issuer riêng.

**30. Client certificate cần EKU nào nếu TLS profile áp dụng EKU?**

**Đáp án:** <code>clientAuth</code>; server certificate thường cần <code>serverAuth</code>.

**31. Một scrape target trả <code>up=1</code> có chứng minh endpoint không bị public exposure không?**

**Đáp án:** không. Scrape thành công không phản ánh NetworkPolicy/firewall hoặc khả năng truy cập từ Internet.

**32. <code>up=0</code> tự nói lỗi TLS hay OAuth không?**

**Đáp án:** không. Phải xem <code>lastError</code>, logs và URL/response để phân loại.

**33. <code>scrape_samples_scraped</code> giúp gì sau khi sửa TLS?**

**Đáp án:** kiểm dữ liệu thực sự được đọc, không chỉ kết nối đã lên; cùng với duration và lastError.

**34. Một exporter dùng proxy TLS nhưng backend HTTP: TLS có end-to-end tới exporter không?**

**Đáp án:** không. TLS chỉ tới proxy nếu proxy terminate; hop backend cần bảo vệ bằng network policy hoặc TLS thêm.

**35. Khi target redirect sang hostname mới, có thể cho phép mọi redirect với Bearer token không?**

**Đáp án:** không nên. Kiểm trust boundary/headers và target canonical; <code>follow_redirects: false</code> có thể phù hợp với job nhạy cảm.

**36. Vì sao service discovery/relabeling có thể là rủi ro bảo mật?**

**Đáp án:** người sửa metadata có thể gián tiếp đổi target address, scheme, path; một job có credentials có thể bị hướng tới endpoint sai.

**37. Phải xem gì khi certificate gần hết hạn nhưng scrape vẫn UP?**

**Đáp án:** expiry alert từ PKI, blackbox probe hoặc certificate exporter; đừng chờ target bị từ chối mới rotate.

**38. <code>probe_ssl_earliest_cert_expiry</code> chắc chắn theo dõi client certificate của Prometheus không?**

**Đáp án:** không. Thường phản ánh server TLS chain được probe theo module; client cert cần theo dõi riêng.

**39. Nếu một replica UP và một replica DOWN sau secret rotation, global query vẫn có dữ liệu, sự cố đã hết chưa?**

**Đáp án:** chưa. Phải kiểm từng scraper/cert version vì HA dedup có thể che replica down.

**40. Những bằng chứng chính để nghiệm thu scrape bảo mật là gì?**

**Đáp án:** đúng endpoint, TLS verify CA/SAN/SNI, mTLS/HTTP auth đúng identity/scope, secret protection/rotation, target scrape health+samples, security controls và rollback rõ ràng.

## 47. Checklist nghiệm thu bảo mật scrape targets

| Giai đoạn | Hạng mục | Tiêu chí PASS |
|---|---|---|
| **Scope** | Xác định Prometheus là HTTP client | Không nhầm với TLS web API inbound/Remote Write |
| Scope | Có owner của exporter/proxy và quyền truy cập | Target nằm trong trust/network boundary đã duyệt |
| **Identity** | Server certificate chain | CA tin cậy, đầy đủ intermediates |
| Identity | Server hostname | SAN khớp DNS/IP và <code>server_name</code> nếu override |
| Identity | SNI/proxy | TLS termination và identity đúng proxy/endpoint |
| Identity | TLS versions | Phiên bản tối thiểu phù hợp policy (TLS12/TLS13 nếu hỗ trợ) |
| Identity | <code>insecure_skip_verify</code> | **false/không khai báo**; không làm workaround |
| Identity | mTLS required? | Client cert/key đúng profile và server đòi/xác minh |
| Identity | Client CA/authorization | Server trust client CA và kiểm danh tính/scope |
| **HTTP auth** | Basic/Bearer/OAuth2 | Đúng **một** kiểu HTTP auth được cấu hình khi cần |
| HTTP auth | OAuth2 token URL | TLS CA/SAN riêng cho IdP và quyền token đúng audience |
| HTTP auth | Least privilege | Credential chỉ có quyền đọc metrics đúng tenant/path |
| **Secrets** | Phân phối CA/cert/key/token | Secret manager/volume đã được quản trị |
| Secrets | File permissions | Process đọc được, key/token không public/readable toàn cluster |
| Secrets | Logs/config/UI | Không lộ password/token/private key qua logs, labels, Git, URLs |
| Secrets | Rotation/expiry | Có owner, threshold, overlap trust, quy trình thu hồi |
| Secrets | Rollback | Có credential cũ còn hợp lệ trong khoảng an toàn và kế hoạch phục hồi |
| **Discovery** | Target after relabeling | <code>__scheme__</code>, <code>__address__</code>, <code>__metrics_path__</code> đúng |
| Discovery | Tenant/namespace scope | SD selectors/NetworkPolicy không mở scrape tới hosts tùy ý |
| Discovery | Redirect/proxy | Chính sách redirect kiểm soát, không gửi token tới host lạ |
| **Operator** | ServiceMonitor selection | Selector/namespace/Service port đúng |
| Operator | Secret selectors | CA/cert/key/token đúng CRD version, namespace, RBAC |
| **Network** | Port exposure | Không công khai metrics/debug endpoints không có lý do |
| Network | TLS termination hops | Ingress/mesh/backend hop đều có trust policy phù hợp |
| **Validation** | <code>promtool check config</code> | Cấu hình hợp lệ cho Prometheus release đang chạy |
| Validation | Canary GET | TLS verify còn bật, đúng credentials và identity |
| Validation | Targets API | LastError rỗng, health UP, scrapeUrl đúng |
| Validation | Samples | <code>scrape_samples_scraped</code> và metrics cần dùng có mặt |
| Validation | Alerting | No data/target down/expiry alerts hoạt động đúng |
| Validation | HA replicas | Mọi scraper replicas nhận đúng Secrets và scrape thành công |
| Validation | Audit | Có thay đổi GitOps, evidence, owner, expiry date và rollback trigger |

Nếu thiếu bằng chứng rằng **máy chủ đã được xác thực bằng CA/SAN đúng**, thì không thể xem rollout là an toàn chỉ vì target đang UP.

## 48. Tài liệu tham khảo và lưu ý phiên bản

Các tài liệu sau giúp đối chiếu **cấu hình chính xác theo Prometheus và Operator release đang chạy**:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_configs</code>, <code>scheme</code>, <code>tls_config</code>, <code>ca_file</code>, <code>cert_file</code>, <code>key_file</code>, <code>server_name</code>, <code>insecure_skip_verify</code>, <code>min_version</code>, <code>basic_auth</code>, <code>authorization</code>, <code>oauth2</code>, proxy và redirects.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): giả định trust, khả năng bị lộ metrics/endpoints, tác động của service discovery/relabeling, HTTP Basic, TLS, credentials và bảo mật runtime.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): cấu hình HTTPS cho **web endpoint của Prometheus**; dùng làm tài liệu phân biệt inbound và outbound.
- [Prometheus — Securing API and UI endpoints](https://prometheus.io/docs/guides/tls-encryption/): minh họa TLS phía server, nhấn mạnh hỗ trợ TLS cho outbound scrape targets riêng.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): <code>up</code>, <code>scrape_duration_seconds</code>, scrape-generated labels và metrics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/targets</code>, <code>/api/v1/status/config</code>, <code>/api/v1/status/buildinfo</code> để chẩn đoán chỉ đọc.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm cấu hình/rules trước khi chạy scraper; không thay thế network TLS handshake.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): ServiceMonitor endpoint <code>tlsConfig</code>, <code>authorization</code>, Secret selectors và quản lý scrape jobs theo CRD.
- [Prometheus Operator — Getting Started](https://prometheus-operator.dev/docs/getting-started/introduction/): cách Operator sinh cấu hình Prometheus từ ServiceMonitor/PodMonitor và các policy tổ chức.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): phân phối Secret volumes, ứng dụng, quyền và vòng đời secret.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity, token semantics, phân quyền khi scrape Kubernetes API.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): giới hạn quyền cho service identities.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): kiểm public TLS certificate chain/SNI từ endpoint được phép.
- [Blackbox Exporter — README](https://github.com/prometheus/blackbox_exporter/blob/master/README.md): probe TLS/HTTP, metric expiry theo module, các giới hạn khi không probe client certificates.

Không chép ví dụ từ <code>latest</code> sang Prometheus 2.x/3.x hoặc Prometheus Operator CRD khác phiên bản mà không chạy validation/canary. Đặc biệt chú ý những thay đổi schema OAuth2, HTTP auth, secret refs và khả năng hot reload của TLS files theo từng release.

**Những hostname <code>*.example.internal</code>, địa chỉ IP, CA paths, namespace, token placeholders và tình huống sự cố đều là fixtures.** Tài liệu không chứa credential thực và không có thao tác kết nối hoặc thay đổi cấu hình production nào được thực hiện khi viết.

## 49. Kết luận

Khi **Prometheus scrape một target qua HTTPS**, nó là **HTTP client**. Mục tiêu đầu tiên của TLS là xác minh server bằng **CA chain và DNS/IP SAN** (cùng SNI khi cần), bảo vệ tính bí mật/toàn vẹn đường truyền và tránh gửi credentials đến máy chủ giả mạo. Nếu target yêu cầu **mTLS**, Prometheus còn phải trình client certificate + private key, và target phải thực sự kiểm certificate đó theo **trusted client CA và authorization policy**. Các tầng Basic, Bearer hoặc OAuth2 là **HTTP authentication** riêng, không thay thế server TLS verification.

Đối với Prometheus cấu hình trực tiếp, các trường quan trọng nằm trong <code>scrape_configs</code>: <code>scheme: https</code>, <code>tls_config.ca_file/cert_file/key_file/server_name</code>, cộng **một** kiểu HTTP auth phù hợp. Với Prometheus Operator, ServiceMonitor/PodMonitor chỉ khai báo các lựa chọn tương ứng qua CRD và Secrets; phải kiểm khả năng mount, RBAC, Service named ports, generated configuration và target readback. TLS của giao diện Prometheus web/API và TLS Remote Write là **các kết nối khác**, không được nhầm với scrape outbound.

Một hệ thống an toàn phải quản lý **vòng đời secrets, SAN/EKU, expiry và rotation**, không đưa token/key vào logs/labels/URLs, không để SD/relabeling hoặc redirect lách ranh giới tin cậy và không dùng <code>insecure_skip_verify: true</code> để làm target UP. Khi có lỗi, xác định ranh giới **DNS/TCP → TLS handshake → HTTP auth → metrics parse → TSDB append**, xử lý đúng nguyên nhân, validate config bằng promtool và xác minh canary bằng TLS verify còn bật. Chỉ nghiệm thu khi **đúng danh tính, đúng quyền và đúng dữ liệu** đều được kiểm chứng, thay vì chỉ nhìn một lần HTTP 200 hoặc <code>up=1</code>.
