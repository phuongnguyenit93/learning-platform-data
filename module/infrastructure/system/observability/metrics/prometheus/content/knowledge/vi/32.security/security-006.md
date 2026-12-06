# Giới hạn mạng tới endpoint metric, exporter và điểm tiếp nhận dữ liệu

## 1. Tình huống thực tế: hệ thống metrics hoạt động nhưng cửa mạng mở quá rộng

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics theo mô hình time series: scrape exporters, service discovery và relabeling, lưu TSDB, truy vấn PromQL, chạy recording/alerting rules và tích hợp Grafana. Đường metrics thường bị coi là “chỉ có số liệu kỹ thuật” nên nhiều đội để endpoint `/metrics`, Prometheus UI hoặc exporter lắng nghe trên mọi interface mà không giới hạn nguồn truy cập.

Một cuộc rà soát bảo mật phát hiện:

- Ứng dụng checkout expose `http://app:8080/metrics` cho **mọi namespace** thay vì chỉ hệ thống monitoring.
- Node exporter trên port `9100` mở đến mạng không đáng tin cậy, để lộ hostname, filesystem và cấu hình máy.
- Blackbox exporter `/probe?target=...` cho phép client tùy ý yêu cầu probe các địa chỉ khác.
- Prometheus HTTP API `9090` có thể truy vấn toàn bộ labelsets, tải nhiều dữ liệu và lộ địa chỉ nội bộ.
- Remote Write/OTLP receiver đã được bật mà không có sender authentication hay rate limits.
- Một quy tắc deny egress vội vàng khiến Prometheus mất DNS/Kubernetes service discovery và tạo hàng loạt cảnh báo `up=0`.

**Mục tiêu bài này:** thiết kế ranh giới mạng theo **chiều lưu lượng và mức tin cậy**, không chỉ “đóng port”. Giải pháp phải vừa ngăn truy cập trái phép, vừa giữ đường thu thập cần thiết, có khả năng nghiệm thu và rollback mà không làm mù giám sát.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân loại endpoint **export metrics**, **scrape**, **query/admin**, **push ingest** và **alerting**.
2. Vẽ ma trận source → destination → protocol/port/path cho Prometheus, exporters, Kubernetes API, Grafana và receivers.
3. Dùng Kubernetes `NetworkPolicy` để deny mặc định và cho phép **Pod/namespace cụ thể**.
4. Giải thích giới hạn của `NetworkPolicy` với DNS, node traffic, `hostNetwork`, Service DNAT và L7 paths.
5. Bảo vệ endpoint bằng TLS/mTLS, reverse proxy, token/basic auth và secrets thích hợp.
6. Giảm rủi ro từ Blackbox/SNMP exporters, Pushgateway, Federation, Remote Write và OTLP.
7. Bảo vệ ingest trước giả mạo series, high cardinality và request resource exhaustion.
8. Đánh giá cấu hình bằng lab canary, positive/negative tests, tự giám sát và runbook.

> **Phạm vi an toàn:** Tên namespaces, port, CIDR, tokens và các hostname trong bài là **môi trường lab giả định**. Không áp một NetworkPolicy deny-all lên production khi chưa có inventory dependencies, đường quản trị và rollback. Không kiểm thử endpoint không thuộc quyền truy cập, không chạy lệnh phá hoại hay xóa dữ liệu.

## 2. Hai mặt của hệ thống quan sát: bên cung cấp và bên nhận metrics

Prometheus có nhiều vai trò trên mạng:

```mermaid
flowchart LR
    AP["Application Pod<br/>/metrics :8080"] -->|"HTTP response"| PM["Prometheus :9090"]
    PM -->|"GET /metrics :8080"| AP
    PM -->|"GET /metrics :9100"| NE["Node exporter"]
    PM -->|"GET /probe :9115"| BB["Blackbox exporter"]
    PM -->|"K8s API :443"| K["Kubernetes API"]
    GF["Grafana"] -->|"PromQL query :9090"| PM
    PM -->|"Alertmanager API :9093"| AM["Alertmanager"]
    PM -->|"Remote Write push TLS :443"| RB["Remote backend"]
    OT["OTel Collector"] -->|"OTLP/HTTP POST :9090"| PM
```

Sơ đồ diễn đạt **các luồng tùy chọn**, không phải tất cả đều phải mở. Đường Application → Prometheus trong sơ đồ mô tả **body HTTP response** của một lần Prometheus chủ động mở kết nối scrape; ứng dụng không tự kết nối chủ động đến Prometheus chỉ vì được scrape.

### Bốn nhóm endpoint

| Nhóm | Ví dụ | Ai chủ động gọi? | Rủi ro |
| --- | --- | --- | --- |
| **Metrics exposure** | `/metrics` ở app, node exporter, kube-state-metrics | Prometheus/Collector scraper | Lộ cấu trúc hệ thống, overload exporter |
| **Prometheus query/management** | `/api/v1/query`, `/api/v1/targets`, `/-/reload`, `/api/v1/admin/...` | Grafana, SRE, automation | Lộ toàn bộ TSDB, query DoS, sửa/xóa nếu bật admin |
| **Ingest receiver** | `/api/v1/write`, `/api/v1/otlp/v1/metrics`, Pushgateway | Prometheus sender/Collector/SDK hoặc batch jobs | Data poisoning, cardinality/TSDB pressure |
| **Control/notification** | Alertmanager API/UI, webhooks | Prometheus, operators, notification system | Tạo/silence alerts, lộ notification metadata |

**Một port có thể phục vụ nhiều routes.** Prometheus thường dùng web port `9090` cho UI, API, `/metrics` và OTLP/Remote Write nếu được bật. `NetworkPolicy` ở L3/L4 **không phân biệt** `/api/v1/query` với `/api/v1/admin/...` trên cùng TCP port; cần một lớp xác thực và kiểm soát theo đường URL (L7) khi có nhiều nhóm người dùng.

## 3. Bắt đầu bằng mô hình đe dọa, không bắt đầu bằng YAML

Tài liệu [Prometheus Security Model](https://prometheus.io/docs/operating/security/) nêu rõ các endpoint metrics/API/debug không nên expose lên mạng Internet công cộng nếu chưa có biện pháp phù hợp. Metrics có thể tiết lộ thông tin về server và hệ thống mà nó theo dõi.

| Tài sản | Đối tượng cần ngăn | Hậu quả |
| --- | --- | --- |
| Exporter `/metrics` | Người dùng/POD không được ủy quyền | Metadata leak, query scraping tốn CPU |
| Prometheus query UI/API | Tenant hoặc attacker không có quyền | Lộ tất cả series/labels, query resource exhaustion |
| Debug `/debug/pprof` | Caller không tin cậy | Rò chi tiết runtime, tiêu thụ tài nguyên |
| Pushgateway/OTLP/Remote Write ingest | Sender bất kỳ | Ingest metrics giả, chèn nhãn, ngốn disk |
| Blackbox/SNMP exporter | Caller tự chọn probe target | Dẫn exporter kết nối tới địa chỉ/thiết bị không được phép |
| Alertmanager API/UI | Người dùng không có quyền | Tạo silences, thay đổi trạng thái alerts |
| Credentials scrape/remote write | Pod bị compromise/logging | Đọc metrics private hoặc ghi vào backend |
| Kubernetes discovery | ServiceAccount cấp quyền rộng | Rò inventory, quyền watch vượt phạm vi |

### Ba câu hỏi điều tra tối thiểu

1. **Ai cần kết nối đến thành phần này?** Pod, namespace, node, VPN, gateway hoặc external backend nào?
2. **Để làm gì?** GET `/metrics`, query PromQL, gửi OTLP/Remote Write, webhook hay health probe?
3. **Nếu caller bị compromise, tác động tối đa là gì?** Đọc metadata, thực hiện probe, ghi samples, xóa TSDB, silencing alerts, lộ token?

Không chỉ ghi “monitoring namespace được phép”. Cần inventory **source identity, destination identity, port, direction, hostname và auth** theo từng trust boundary.

## 4. Ma trận mạng mẫu trước khi lập NetworkPolicy

Giả sử cluster có các namespaces `monitoring`, `apps`, `observability-gateway` và `kube-system`.

| Source | Destination | L4 | HTTP path/ý nghĩa | Chính sách |
| --- | --- | --- | --- | --- |
| Prometheus Pod `monitoring` | App Pod `apps` | TCP 8080 | GET `/metrics` | Cho phép |
| Prometheus Pod `monitoring` | Node exporter | TCP 9100 | GET `/metrics` | Chỉ từ monitoring; xử lý hostNetwork riêng |
| Prometheus Pod `monitoring` | kube-state-metrics | TCP 8080 | GET `/metrics` | Cho phép |
| Prometheus Pod | Kubernetes API | TCP 443 | Discovery/watch | Cho phép riêng theo cluster topology |
| Prometheus Pod | DNS service | UDP/TCP 53 | Resolve service names | Cho phép |
| Grafana Pod | Prometheus query gateway | TCP 443 | Query API | Cho phép sau auth |
| Prometheus Pod | Alertmanager | TCP 9093 | Submit alerts | Cho phép |
| Prometheus Pod | Remote Write backend | TCP 443 | Gửi samples | Cho phép chỉ backend được phê duyệt |
| OTel Collector Pod | Ingest gateway | TCP 443 | OTLP/HTTP metrics | Cho phép theo identity |
| Push job | Pushgateway | TCP 9091 | Mutating metrics API | Chỉ batch job đã định danh |
| Internet/unknown Pod | Metrics/exporter/API/ingest | Bất kỳ | Không có use case | **Deny** |

**Port và path chỉ là ví dụ.** TLS reverse proxy có thể dùng 443, kube-state-metrics có port name khác, kube-apiserver endpoint có thể là VIP không trùng Pod IP. Phải đo/đọc manifests thực trước khi “copy bảng thành policy”.

## 5. Quy tắc mạng phải theo chiều khởi tạo kết nối

Với scrape:

```text
Prometheus Pod ──TCP GET──> Exporter Pod
Prometheus Pod <──HTTP body── Exporter Pod
```

Với Remote Write:

```text
Prometheus Pod ──HTTPS POST──> Remote backend
Prometheus Pod <──status────── Remote backend
```

Với OTLP push:

```text
Collector Pod ──HTTPS POST──> Receiver gateway
Collector Pod <──status──────── Receiver gateway
```

Kubernetes NetworkPolicy cần xét **egress ở source** và **ingress ở destination** nếu các Pods đều được isolate. Phản hồi của kết nối đã được cho phép **thường được implicitly allowed** theo mô hình stateful NetworkPolicy, không cần mở một quy tắc kết nối chủ động ngược chiều chỉ để trả HTTP response.

## 6. Default deny là nền tảng, không phải một nút bật toàn cluster

NetworkPolicy chuẩn hoạt động theo **additive allow-list**:

- Khi không có policy chọn Pod ở một chiều, chiều đó thường **không bị isolate**.
- Khi có một policy chọn Pod và khai báo `Ingress` hoặc `Egress`, chiều tương ứng bị isolate; chỉ những flows được **một trong các policies cho phép** mới qua.
- Nhiều policies hợp lại bằng **union of allows**, không có thứ tự ưu tiên và không có explicit deny rule để vô hiệu hóa một allow khác.
- Cả egress của Pod nguồn và ingress của Pod đích (nếu có isolate) đều phải cho phép.

### Default deny cho namespace lab

```yaml
# Chỉ dành cho namespace lab đã kiểm inventory.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: monitoring-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Nó **không tự áp** sang namespace `apps` hay toàn cluster. Trước khi áp, phải tạo/kiểm những allow policies tương ứng, đặc biệt DNS, API server, scrape, Alertmanager, remote backend, Grafana và probes.

### Hai điều kiện tiên quyết

1. CNI/network plugin **phải thực thi NetworkPolicy**; Kubernetes API có thể chấp nhận YAML nhưng một CNI không hỗ trợ sẽ không enforce.
2. Phải tính đến **hostNetwork, node traffic và Service IP NAT**; NetworkPolicy chuẩn không bảo đảm bảo vệ mọi đường như một firewall ở host hoặc L7 proxy.

Đọc [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) để đối chiếu semantics.

## 7. Một allow cho metrics chỉ từ Pod Prometheus ở namespace monitoring

Mục tiêu: exporter application có labels `app: checkout` ở namespace `apps`; chỉ các Pods `app.kubernetes.io/name: prometheus` trong namespace `monitoring` được GET port `8080`.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-metrics-from-prometheus
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 8080
```

**Hai selectors nằm trong cùng một phần tử của `from`** nên yêu cầu **đồng thời** namespace=monitoring **và** Pod label=prometheus. Nếu viết thành **hai phần tử `from` khác nhau**, điều kiện trở thành **OR**: mọi Pod trong namespace monitoring **hoặc** mọi Pod match label trong namespace đích được phép — mở quá rộng.

### Giới hạn của policy này

- Nếu Pod checkout không được isolate egress, nó vẫn có thể chủ động gọi nơi khác.
- Nếu Prometheus được isolate egress, phải có một allow riêng **từ Prometheus đến app**.
- Policy chỉ giới hạn **TCP 8080**, không tách `/metrics` khỏi `/admin` nếu cùng listener/port.
- Kubelet/node và `hostNetwork` traffic có các ngoại lệ tùy CNI, không được bảo đảm bị policy này chặn.

## 8. Allow egress từ Prometheus tới exporter của ứng dụng

Khi đã bật deny egress cho Prometheus Pod trong namespace `monitoring`, thêm:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-to-checkout-metrics
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 8080
```

Kết hợp policy ở mục 7 và 8: Pod Prometheus được gọi checkout:8080; Pod checkout chấp nhận caller Prometheus. **Không nên** mở `namespaceSelector: {}` cho mọi namespace chỉ để fix một target đang `up=0`.

### Đừng tin labels cho đến khi xác minh

Với Prometheus Operator, labels generated Pods có thể khác ví dụ. Lấy labels bằng lệnh read-only, đối chiếu đúng selector. Nếu selector không match Pod nào, policy **không mang lại bảo vệ như mong đợi**.

## 9. Nhãn namespace và nhãn Pod: hai tập điều kiện khác nhau

Trong Kubernetes:

- `namespaceSelector` chọn namespaces theo **labels của Namespace object**, không phải các labels trên từng Pod.
- `podSelector` (bên trong `from`/`to` có namespaceSelector) chọn Pods trong các namespaces đó.
- `podSelector` ngoài cùng dưới `spec` chọn **những Pods chịu policy trong namespace chứa NetworkPolicy**.

```text
spec.podSelector               -> policy áp vào ai? (Pod đích/nguồn)
ingress[].from.namespaceSelector -> đối tác thuộc namespace nào?
ingress[].from.podSelector       -> đối tác là Pod nào?
egress[].to...                  -> tương tự theo hướng egress
```

**Nếu chỉ dùng `namespaceSelector` mà không giới hạn `podSelector`**, mọi Pod trong namespace được chọn có thể tiếp cận port đó (nếu chiều egress bên kia cho phép). Trong namespace chia sẻ cho nhiều teams, đây có thể là ranh giới tin cậy quá rộng.

## 10. Mở DNS sau khi deny egress: phải dựa trên DNS thực

Đặt `default-deny-egress` có thể chặn DNS, khiến Prometheus không resolve Service names/exporters, dù Service discovery vẫn có entries. Một ví dụ phù hợp với CoreDNS Pods có nhãn `k8s-app: kube-dns` trong namespace `kube-system`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-allow-dns
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Không phải mọi cluster dùng nhãn này.** Một số dùng NodeLocal DNSCache trên node IP hoặc DNS provider riêng; CNI có thể nhìn traffic tới Service IP sau hoặc trước DNAT. Phải xác định `/etc/resolv.conf`, DNS Deployment/DaemonSet, service IP và plugin behavior trước khi dùng policy.

### Vì sao cần cả UDP và TCP?

DNS chủ yếu dùng UDP 53 nhưng có thể dùng TCP khi response lớn hoặc client fallback. Chỉ allow UDP có thể gây các lỗi phân giải tên lúc có record sets lớn, khó tái hiện.

## 11. Kubernetes API discovery: mở đúng đường nhưng không đoán endpoint IP

Prometheus Kubernetes SD cần xem các đối tượng API tùy `role` (Pod/Service/Endpoints/EndpointSlice/Node). Cần phân biệt:

1. **RBAC** quyết định ServiceAccount được đọc objects nào.
2. **Network** quyết định Prometheus Pod có kết nối được API server `443` hay không.

Một ServiceAccount có `list/watch pods` nhưng NetworkPolicy chặn egress tới Kubernetes API → discovery lỗi. Ngược lại, network mở `443` không tự cấp Kubernetes RBAC.

### Tại sao không đưa một IP CIDR mẫu cho kube-apiserver?

Kubernetes API có thể là control-plane VIP, node IP, external managed endpoint, hoặc Kubernetes Service `kubernetes.default.svc`. NetworkPolicy với `ipBlock` kết hợp `Service ClusterIP`/DNAT có behavior **phụ thuộc CNI và thứ tự NAT**; không có một CIDR chung cho mọi cluster.

**Cách đúng:** inventory API endpoint và đường mạng thực, dùng tính năng CNI platform-specific (FQDN/Service-aware egress nếu có) hoặc whitelist IP ranges được quản lý; thử connectivity và watch streams trong staging trước khi bật deny egress.

### Chỉ mở 443 là chưa đủ

Nếu dùng `kubernetes_sd_configs`, kiểm target identity, ServiceAccount mount, RBAC và token rotation. Không tăng quyền lên `cluster-admin` khi gặp `connection timed out`; đó là lỗi network, không phải authorization.

## 12. Egress của Prometheus tới Alertmanager và remote backend

Ngoài các scrapes, Prometheus có thể chủ động gọi Alertmanager và Remote Write receiver.

### Allow Alertmanager trong namespace monitoring

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-to-alertmanager
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: alertmanager
      ports:
        - protocol: TCP
          port: 9093
```

Nếu Alertmanager cũng bị isolate ingress, phải allow **source Prometheus Pod** từ chiều Alertmanager. NetworkPolicies chỉ cho phép flows mà các selectors thực sự match.

### Remote Write backend ở bên ngoài cluster

```text
Prometheus Pod → DNS/proxy → backend metrics.example.invalid:443
```

Policy chuẩn Kubernetes **không lọc theo hostname/FQDN**; đừng hardcode IP của SaaS backend có thể đổi qua DNS. Dùng egress gateway/CNI policy có FQDN support, hoặc service mesh/network firewall theo contract của nền tảng; kết hợp TLS server name và credentials riêng.

Không mở toàn Internet `0.0.0.0/0:443` như biện pháp mặc định. Nếu tạm mở để debug, phải có ticket, thời gian hết hạn và telemetry xác nhận có thể thu hẹp lại.

## 13. NetworkPolicy không thay thế TLS, xác thực hay phân quyền HTTP

Một chính sách chỉ cho phép `TCP 9090` **không hiểu** đường HTTP. Trên cùng port đó có thể có:

- `GET /api/v1/query`: đọc metrics.
- `POST /-/reload`: quản lý tiến trình khi `--web.enable-lifecycle` bật.
- `POST /api/v1/admin/tsdb/delete_series`: xóa series khi `--web.enable-admin-api` bật.
- `POST /api/v1/otlp/v1/metrics`: gửi data vào TSDB khi OTLP receiver bật.

Vì thế không thể dùng NetworkPolicy L3/L4 để cho phép Grafana chỉ GET query nhưng cấm cùng caller gửi OTLP hay gọi admin trên cùng port. Cần **API gateway/reverse proxy L7** kiểm soát path/method/identity, và chỉ bật các HTTP features thực sự cần.

**`--web.config.file`** hỗ trợ TLS và basic auth nhưng không phải cơ chế **RBAC/tenant isolation theo từng route**. User đã được HTTP basic-auth xác thực có thể có quyền rộng ở API. Phải thiết kế riêng quyền query, ingest và admin.

## 14. Chọn bind address và Service type theo ranh giới mạng

Prometheus thường lắng nghe `0.0.0.0:9090` nếu không đổi flag, có thể reachable từ nhiều interface tùy firewall.

### Lab chỉ có loopback

```bash
prometheus \
  --config.file=./prometheus.yml \
  --web.listen-address=127.0.0.1:9090
```

Trong Kubernetes, loopback này nằm **trong network namespace của Pod**, không phải localhost của Grafana Pod. Nếu Grafana ở Pod khác cần query, Prometheus phải bind một interface reachable và có các lớp bảo vệ mạng.

### Production

- Ưu tiên `ClusterIP` thay vì `NodePort`/`LoadBalancer` công khai khi không cần.
- Giới hạn Pod IP và Service access bằng NetworkPolicy/CNI/host firewall.
- Cho users qua auth/query gateway, không expose debug/admin URLs.
- Chia endpoints theo gateway roles nếu phải kiểm tra HTTP methods/paths khác nhau.
- Không nhầm `ClusterIP` với ACL: Pod bất kỳ vẫn có thể kết nối nếu network không isolate.

## 15. TLS và mTLS cho Prometheus HTTP web listener

Prometheus hỗ trợ file web config riêng qua `--web.config.file`. Ví dụ:

```yaml
# web.yml -- file certificates/keys chỉ là đường minh họa.
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key
  client_auth_type: RequireAndVerifyClientCert
  client_ca_file: /etc/prometheus/tls/trusted-client-ca.crt
```

Khởi động:

```bash
prometheus \
  --config.file=./prometheus.yml \
  --web.config.file=./web.yml \
  --web.listen-address=0.0.0.0:9090
```

Với `RequireAndVerifyClientCert`, client phải trình chứng chỉ được CA tin cậy ký. Server cert phải có SAN hợp lệ với hostname client gọi; hostname mismatch phải sửa chain/SAN, **không dùng `insecure_skip_verify: true`** để che lỗi.

### Lưu ý

1. TLS/mTLS bảo vệ kết nối, **không tự phân quyền theo tenant và API route**.
2. Nếu Grafana, Federation và Collector đều kết nối chung listener, các caller đó phải có đúng certificate hoặc đi qua gateway.
3. Nếu TLS chấm dứt tại ingress, đường **ingress → Prometheus** và direct Pod-IP bypass vẫn cần bảo vệ.
4. `web.yml` và `prometheus.yml` có schema khác; không đặt `tls_server_config` ở root `prometheus.yml`.

Nguồn: [Prometheus HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/).

## 16. Basic authentication và giới hạn của nó

```yaml
# web.yml -- placeholder KHÔNG phải một bcrypt hash hợp lệ.
basic_auth_users:
  dashboard_reader: "<bcrypt-hash-from-secret-manager>"
```

Phải tạo bcrypt hash bằng công cụ/phương pháp quản lý secret đã phê duyệt và không commit plaintext/hash thật vào repository. Basic Auth chỉ nên chạy **trên TLS**, nếu không credentials có thể bị lộ trên wire.

### Hai lệnh kiểm tra khác nhau

```bash
promtool check web-config ./web.yml
promtool check config ./prometheus.yml
```

Mẫu `web.yml` phía trên **chưa pass** cho đến khi thay placeholder bằng bcrypt hash hợp lệ. `promtool check config` không thay `promtool check web-config`.

Basic Auth một mình không có per-route RBAC, token expiry/tenant isolation, rate limits hoặc danh sách Pod được phép vào. Các khả năng này cần proxy/gateway và policies khác.

## 17. Scrape HTTPS exporter bằng client certificate và token

```yaml
scrape_configs:
  - job_name: checkout-private
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["checkout-metrics.apps.svc.cluster.local:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/metrics-ca.crt
      cert_file: /etc/prometheus/certs/prom-client.crt
      key_file: /etc/prometheus/certs/prom-client.key
      server_name: checkout-metrics.apps.svc.cluster.local
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/checkout-read-token
    follow_redirects: false
```

Phải kiểm exporter/gateway thực sự nghe HTTPS 9443, server cert SAN trùng hostname, client cert/CA phù hợp, token có scope read-only và secrets chỉ được mount read-only. `mTLS` và Bearer có thể dùng cùng nhau nếu hệ thống yêu cầu, nhưng không phải mọi deployment cần cả hai.

**`follow_redirects: false`** giảm rủi ro Prometheus tự theo redirect bất ngờ; không thay firewall hoặc allowlist targets. Tên file credentials phải được tạo trước khi khởi động, và không ghi giá trị token vào cấu hình text.

## 18. Bảo vệ credentials và vòng đời chứng chỉ

- Kubernetes Secrets cần RBAC chặt, encryption at rest và audit; Secret object **không tự là end-to-end encryption**.
- Chỉ Prometheus/Collector có quyền đọc credentials mà chúng dùng; các workload apps không được `list/get` tất cả Secrets ở monitoring namespace.
- ServiceAccount JWT dùng cho Kubernetes API discovery cần scope, token rotation và audience hợp lệ.
- Chứng chỉ phải được rotation trước expiry, exporter/gateway có monitoring TLS handshake failures.
- Không đặt token trong query string, label value, Grafana panel, alert annotation hoặc ticket logs.
- Nếu credential bị rò, thu hồi và rotate theo incident process; chỉ sửa NetworkPolicy không hủy token đã lộ.
- Dùng separate credentials cho scrape, remote write, query UI và administration.

**Kiểm tra credentials bằng test không lộ bí mật**: không in raw `Authorization` headers qua `curl -v` vào nhật ký chia sẻ.

## 19. Node exporter: port 9100 và `hostNetwork` có rủi ro đặc biệt

Node exporter thường chạy DaemonSet, đọc host metrics và có thể dùng `hostNetwork: true` hoặc bind vào node address tùy chart. Nó expose CPU, filesystem, network interfaces, mountpoints và host metadata; dù endpoint read-only, dữ liệu này vẫn có giá trị cho người không được phép.

```text
Prometheus Pod --GET :9100/metrics--> Node exporter ở node IP
```

Nếu Node exporter chạy trên `hostNetwork`:

- Kubernetes NetworkPolicy `podSelector`/`namespaceSelector` có thể **không kiểm soát** traffic node-IP tùy CNI.
- Node security group/firewall, `hostPort`, `NodePort` hoặc network perimeter quyết định endpoint có thể reachable từ đâu.
- Cần phối hợp **host firewall**, cloud network ACL/SG hoặc CNI host endpoint policies và test từ mạng không tin cậy.

**Không chỉ áp NetworkPolicy cho namespace monitoring rồi tuyên bố port 9100 đã kín**. Phải kiểm actual listener, node addresses và đường từ user VPN/office/Internet.

## 20. Kube-state-metrics cũng có thể lộ topology Kubernetes

Kube-state-metrics có thể expose:

```promql
kube_pod_info
kube_deployment_status_replicas
kube_persistentvolumeclaim_info
```

Series/labels giúp quan sát namespaces, object names, deployment changes, storage. Giới hạn:

1. Service dạng `ClusterIP`, chỉ Prometheus/approved scrapers được inbound.
2. ServiceAccount kube-state-metrics được cấp read-only RBAC cho những resource cần thiết.
3. Kiểm allowlist nhãn/annotations trước khi expose metadata không cần.
4. Không đưa `/metrics` lên Internet để Grafana truy cập trực tiếp; Grafana phải query Prometheus/backend.
5. Monitor sample count/high-cardinality labels sau thay đổi Kubernetes.

**Quyền đọc Kubernetes API và quyền truy cập KSM HTTP là hai ranh giới khác nhau.** Giảm quyền API không thay việc giới hạn người có thể đọc metrics đã tổng hợp.

## 21. Blackbox exporter: `/probe?target=...` là một đường tạo kết nối

```text
Prometheus -> blackbox-exporter:9115/probe?target=https://service.example.invalid
             |
             +--> Blackbox tự gọi https://service.example.invalid
```

Nếu một caller có thể chỉ định tùy ý `target`, Blackbox có khả năng bị lợi dụng để probe các địa chỉ/endpoint mà caller không được truy cập trực tiếp. Theo [Prometheus security model](https://prometheus.io/docs/operating/security/), Blackbox/SNMP exporters nhận targets qua URL parameters còn có rủi ro sử dụng credentials để kết nối các đích ngoài ý muốn.

### Phòng vệ nhiều lớp

- Ingress exporter chỉ cho phép Prometheus/approved controller; chặn direct end-user access.
- Giới hạn **egress từ chính Blackbox** tới mục tiêu cần kiểm thử, không mở toàn bộ RFC1918 hoặc control-plane.
- Chỉ cấp modules/credentials theo mục tiêu approved.
- Nếu dùng L7 gateway, validate cả query parameters `target`/`module`.
- Đặt timeout/concurrency và response-size limits để tránh quá tải.
- Kiểm soát quyền sửa Prometheus scrape config, Kubernetes SD metadata và relabel policy, vì kẻ tấn công gián tiếp thay targets cũng có thể điều khiển nơi exporter kết nối.

**Một target allowlist ở `scrape_configs` không thay thế network egress policy của exporter.**

## 22. Cấu hình Blackbox cho danh sách target cố định

```yaml
scrape_configs:
  - job_name: blackbox-approved
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://status.example.invalid/health
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox.monitoring.svc.cluster.local:9115
```

Prometheus gọi Blackbox HTTP port 9115, Blackbox gọi endpoint test qua 443. Cần kiểm **cả hai** đường, thêm DNS egress cho Blackbox nếu lookup qua DNS. Không cho Blackbox egress tùy ý đến các network endpoints chứa secrets.

### Giới hạn hostname và redirect

Một target URL an toàn lúc cấu hình có thể đổi IP hoặc redirect tới host khác; việc chặn thực sự cần kiểm tra **destination IP sau DNS** và behavior của module/proxy. Chỉ string-match hostname ở tài liệu hoặc relabel không đủ nếu threat model có SSRF.

## 23. SNMP exporter: mạng quản trị thiết bị và secrets

SNMP exporter có thể nhận `target` qua HTTP query rồi kết nối thiết bị qua UDP (thường `161`). Thiết kế:

- Prometheus mới được gọi SNMP exporter HTTP endpoint.
- SNMP exporter chỉ được egress tới **management subnets/devices được duyệt**.
- Dùng SNMPv3 authentication/privacy nếu device hỗ trợ; không gửi community strings qua mạng không tin cậy.
- Credentials module phải có scope hẹp và không reuse để query host tùy ý.
- Dành scrape interval/concurrency phù hợp để không gây tải cho network appliances.
- Xem firewall ngoài cluster nếu thiết bị nằm ngoài CNI network policy.

**Không mở UDP 161 ra toàn Internet** để giải quyết `up=0` của một thiết bị duy nhất. Nếu SNMP request timeout, kiểm routing/firewall/device ACL và authorization riêng.

## 24. Pushgateway là endpoint ghi dữ liệu, không chỉ `/metrics` read-only

```mermaid
flowchart LR
    J["Batch jobs đã duyệt"] -->|"POST /metrics/job/..."| PG["Pushgateway :9091"]
    P["Prometheus"] -->|"GET /metrics"| PG
    U["Unknown Pods"] -. "DENY" .-> PG
```

Pushgateway cho batch jobs push metric groups và Prometheus scrape lại. Người truy cập API Pushgateway có thể **thay đổi hoặc xóa nhóm metrics**, vì vậy đây là bề mặt ghi.

| Caller | Được phép | Bị cấm |
| --- | --- | --- |
| Batch writer cụ thể | POST/PUT dữ liệu của job được cấp quyền | Ghi metric của team khác |
| Prometheus scraper | GET `/metrics` | DELETE/mutation |
| Grafana | Query Prometheus/backend | Gọi trực tiếp Pushgateway |
| Unknown Pods | Không | Tất cả |

**NetworkPolicy TCP 9091 không phân biệt GET và POST**. Nếu cần phân quyền read/write, dùng gateway L7/auth với các Service paths/identities phù hợp. Pushgateway còn thường được scrape với `honor_labels: true`; caller không được kiểm soát có thể **giả nhãn job/instance** để làm dữ liệu bị gán sai.

## 25. Federation `/federate`: chỉ đọc nhưng không vô hại

Federation cho Prometheus parent GET `/federate?match[]=...` từ Prometheus leaf. Nó có thể expose:

- Service/cluster labels, IP và instance names.
- Các series phù hợp `match[]` do caller gửi.
- Query khối lượng lớn với selector rộng, tốn CPU/RAM/network.

### Nguyên tắc

1. Chỉ approved parent Prometheus được gọi leaf `/federate`.
2. Dùng TLS/auth và giới hạn incoming queries bằng gateway nếu nhiều tenants.
3. Parent chỉ dùng **metric allowlist** đã thống nhất.
4. Không dựa vào `match[]` ở parent như cơ chế bảo vệ leaf trước một client khác có quyền kết nối.
5. Giới hạn request concurrency/size và theo dõi source query pressure.
6. Không mở leaf query API toàn bộ cho người chỉ cần một tập federation metrics.

Vì Prometheus web listener có cả `/federate` và query/admin trên cùng port, **tách L7 routing/auth** khi cần quyền federation khác với quyền người xem dashboards.

## 26. Prometheus query UI/API: dữ liệu và tài nguyên đều có giá trị

Khi `/api/v1/query` hoặc `/api/v1/query_range` được lộ ra:

- Caller có thể xem các series, labels, metadata và target topology.
- PromQL có thể đọc dữ liệu sâu trong retention mà một người dùng khác không nên thấy.
- Regex rộng và range query dài có thể gây resource exhaustion.
- `/debug/pprof` và status endpoints có thể lộ runtime/host details.
- Query string không được escape khi nhúng user input có thể dẫn tới **PromQL injection** trong ứng dụng tự xây.

**Bảo vệ query không chỉ bằng “read-only”.** Cần identity-based access, namespace/tenant separation ở backend phù hợp, query concurrency/size/time limits và gateway rate limits. Grafana permissions có thể giới hạn dashboards, nhưng không thay quyền API nếu ai cũng gọi trực tiếp Prometheus.

### Không nên

```text
Internet -> LoadBalancer:9090 -> Prometheus UI/API không auth
```

### Thay bằng

```text
Approved users/VPN -> Query gateway (auth + roles + rate limits)
                    -> Prometheus ClusterIP (NetworkPolicy allow gateway)
```

Nếu cần PromQL multi-tenancy có phân quyền row/series thực sự, dùng backend/query architecture hỗ trợ tenant isolation thay vì giả định Prometheus basic-auth tự lọc từng label.

## 27. Administrative endpoints: tắt theo mặc định, mở có change control

Các cờ quan trọng:

```text
--web.enable-admin-api              # mặc định false
--web.enable-lifecycle              # mặc định false
--web.enable-remote-write-receiver  # mặc định false
--web.enable-otlp-receiver          # mặc định false
```

### Phân loại quyền và hành động

| Route | Vai trò | Biện pháp |
| --- | --- | --- |
| `/api/v1/query` | Read | Auth + query limits |
| `/-/healthy`, `/-/ready` | Health | Chỉ platform probes/đối tác hợp lệ |
| `/-/reload` | Mutation config khi lifecycle bật | Disable trừ controller được cấp phép |
| `/-/quit` | Tắt process khi lifecycle bật | Block từ mọi caller ngoài operator |
| `/api/v1/admin/tsdb/delete_series` | Xóa series | Admin API mặc định disable |
| `/api/v1/admin/tsdb/snapshot` | Snapshot có ảnh hưởng storage | Admin API mặc định disable; workflow có quyền |
| `/api/v1/write` | Remote Write ingest | Chỉ bật khi có use case kiểm soát |
| `/api/v1/otlp/v1/metrics` | OTLP/HTTP metrics ingest | Chỉ bật khi có use case kiểm soát |

**Không bật admin/lifecycle để kiểm tra “có hoạt động không” trong production.** Nếu cần reload, có thể dùng SIGHUP/config reloader được điều phối; nếu bật HTTP lifecycle, tách route bằng gateway, xác thực và audit.

## 28. Remote Write receiver: cổng ingest phải có sender allowlist

Prometheus hỗ trợ Remote Write receiver khi bật `--web.enable-remote-write-receiver` (từ 2.33). Endpoint mặc định:

```text
POST /api/v1/write
```

Đây **không phải** Prometheus scrape target, và tài liệu Prometheus nói receiver này không nên coi là cách ingest hiệu quả để thay toàn bộ scraping ở quy mô lớn.

### Threat model

- Sender có quyền nhưng bị compromise → ghi series giả.
- Sender không auth → tạo metric cardinality cao, chiếm TSDB.
- Nhiều HA senders cùng labelset/timestamps → duplicate/out-of-order.
- Receiver disk full/OOM → ảnh hưởng cả query và local scrape.

### Hàng rào

1. Mặc định **không bật** trừ khi cần.
2. L7 gateway/mTLS/token phân biệt senders; network allowlist theo Pods/namespaces/egress proxies.
3. Rate limits và request body caps theo SLO.
4. Nhãn `cluster`/`replica`/tenant identity được chuẩn hóa; không tin labels thay authentication.
5. Theo dõi ingest rate, TSDB head series, WAL, errors và disk.
6. Khi ingest quy mô lớn, cân nhắc backend sinh ra để nhận remote write thay vì một Prometheus server đơn lẻ.

## 29. OTLP receiver: endpoint khác và yêu cầu bảo mật tương tự

Native Prometheus OTLP Metrics receiver từ 2.47 dùng flag:

```text
--web.enable-otlp-receiver
POST /api/v1/otlp/v1/metrics
```

Nó nhận **OTLP/HTTP metrics**, không phải OTLP/gRPC 4317 hay traces/logs. Với Collector:

```text
OTel SDK -> Collector OTLP/gRPC :4317
        -> Collector OTLP/HTTP exporter
        -> Prometheus :9090/api/v1/otlp/v1/metrics
```

**Tương tự Remote Write:** xác thực sender, hạn chế endpoint trong private network, kiểm ingress rate/body size, lọc resource attributes có cardinality cao, quan sát Collector queue và receiver CPU/RAM/TSDB.

### Đừng dùng chung “một port 9090 được mở là đủ”

Nếu Grafana đã được phép gọi Prometheus port 9090, mặc định NetworkPolicy không cấm Grafana POST vào cùng receiver khi flag bật. Cần **L7 gateway policy** hoặc split query/ingest access qua các lớp kiểm soát được thực thi.

## 30. Scrape target không tin cậy có thể ảnh hưởng label identity

Prometheus security model giả định targets có thể không tin cậy. Mặc định scrape labels có thể giúp ngăn target tự nhận `job/instance` của đối tượng khác; nhưng:

```yaml
honor_labels: true
```

cho target labels quyền ưu tiên khi trùng với labels do scraper gắn, phục vụ các trường hợp đặc biệt như Federation và Pushgateway. Nếu lạm dụng nó với exporter không đáng tin:

- Source có thể tự nhận `job`/`instance` của target khác.
- Label contract bị phá, dashboard/alerts có thể nhầm target.
- Series identity collision trở nên khó phân biệt.

**Không bật `honor_labels: true` trên mọi scrape job theo thói quen.** Tắt mặc định cho ordinary exporters, chỉ dùng khi có nhu cầu và đã kiểm nguồn/labels.

### Service discovery là một trust boundary

Nếu một user có quyền tạo Pod/Service annotations và Prometheus dùng chúng để quyết định `__address__`/`__metrics_path__`, user có thể tác động nơi Prometheus kết nối. Tách quyền Kubernetes resource edits, giới hạn discovery namespace/labels, relabel allowlists, network egress và credential scope.

## 31. Đừng biến Kubernetes relabeling thành open network proxy

Một ví dụ chọn annotations:

```yaml
scrape_configs:
  - job_name: app-discovery
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Config chỉ cho Pods trong namespace `apps` có annotation và port name phù hợp. **Không tự có security isolation**: người có quyền sửa Pod trong namespace này có thể thay annotations/port/host networking tùy policy.

### Defense in depth

- Admission policies/Pod Security Admission kiểm soát `hostNetwork`, privileged Pods và host ports.
- RBAC hạn chế ai tạo/sửa Pods, Services và annotations.
- NetworkPolicy egress Prometheus chỉ tới approved namespaces/Pods/ports.
- Kiểm `__address__`, scheme, path và port names không được lấy từ dữ liệu user tùy ý khi có credentials.
- Scrape credentials dùng riêng theo job/namespace, không cho mọi discovered target chung một token quyền cao.

**Target relabeling là cơ chế chọn/đổi targets, không phải firewall hay cơ chế xác thực mạnh.**

## 32. Allow OTLP Collector tới một ingest gateway riêng

Mục tiêu: chỉ Pods `app=otel-collector` ở namespace `telemetry` được tới **ingest gateway** `app=metrics-ingest` namespace `monitoring` qua 8443.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: metrics-ingest-from-collectors
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app: metrics-ingest
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: telemetry
          podSelector:
            matchLabels:
              app: otel-collector
      ports:
        - protocol: TCP
          port: 8443
```

**Điểm quan trọng:** policy này chỉ áp lên **gateway Pods**, không bảo vệ trực tiếp Prometheus Pods. Phải thêm policy chỉ gateway được phép kết nối Prometheus internal port `9090`, đồng thời chặn direct ingress tới Prometheus từ Collector và workloads khác. Gateway cần authN/authZ, method/path allowlist, TLS và rate limits. Nếu Collector egress bị deny, cần thêm allow từ `telemetry` tới gateway.

### Phân chia quyền theo path

```text
Gateway query:
  GET/POST /api/v1/query, /api/v1/query_range -> Grafana identities

Gateway ingest:
  POST /api/v1/otlp/v1/metrics -> OTel Collector identities
  POST /api/v1/write            -> Remote Write identities

Gateway admin:
  deny /api/v1/admin/*, /-/quit, /-/reload từ normal clients
```

Các HTTP paths là **policy minh họa**; Gateway phải biết chính xác allowed route/method của phiên bản đang chạy. Reverse proxy cần chặn direct bypass, không chỉ bảo vệ hostname công khai.

## 33. Tách query gateway với ingest gateway có lợi ích gì?

```mermaid
flowchart LR
  G["Grafana / SRE"] -->|"AuthN, query-only"| Q["Query gateway :443"]
  C["OTel / Remote writers"] -->|"mTLS + quotas"| I["Ingest gateway :443"]
  Q -->|"Private API query"| P["Prometheus Server :9090"]
  I -->|"Private API ingest"| P
  P --> T["TSDB / WAL"]
  U["Unknown Pods/Internet"] -. "DENY" .-> P
```

Khi tách gateway:

- Query clients không nhận token ghi.
- Ingest clients không tự nhận quyền đọc toàn bộ TSDB.
- Có thể đặt request body cap/rate limits khác cho ingestion.
- Có thể chặn debug/admin paths riêng.
- Đường Prometheus web listener nội bộ chỉ cho **gateway identities** và platform probes.

**Nếu cùng một Prometheus server xử lý cả query và ingest, hai workloads vẫn tranh chấp CPU/RAM/TSDB.** Split gateway tăng kiểm soát truy cập, không tạo resource isolation bên trong database.

## 34. Prometheus self-scrape và vòng lặp monitoring

Khi Prometheus tự scrape `127.0.0.1:9090/metrics`:

```yaml
scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Đường loopback trong cùng Pod/network namespace **không giống** đường Pod-to-Pod. Nếu đã bật HTTPS/mTLS trên toàn web listener, self-scrape plain HTTP sẽ fail; cần đổi `scheme`, TLS config và auth phù hợp, hoặc dùng một route/listener được bảo vệ theo cấu trúc runtime.

### Giám sát độc lập vẫn cần

Nếu Prometheus server down hoặc bị network deny toàn bộ, nó **không thể tự gửi alert cuối cùng**. Một Prometheus khác hoặc platform monitor phải scrape/query server health từ đường độc lập, có quyền và network allow chính xác.

## 35. Alertmanager có HTTP port và gossip port riêng

Prometheus gửi alerts tới Alertmanager qua HTTP API, thường TCP `9093`. Trong mô hình Alertmanager HA, các replicas còn trao đổi trạng thái qua cluster gossip (mặc định thường **9094 TCP/UDP**, nhưng có thể đổi flags).

```text
Prometheus -> Alertmanager:9093/TCP      (alert delivery)
SRE/Grafana -> Alertmanager API/UI       (auth/query/silence policy)
Alertmanager peer <-> peer:9094/TCP+UDP  (HA gossip nếu bật)
Alertmanager -> SMTP/Slack/Pager service (notification egress)
```

Nếu áp default-deny chỉ mở `9093`, một cụm Alertmanager HA có thể mất gossip và notification egress, dù Prometheus vẫn gửi được alerts. **Không mở `9094` toàn cluster/Internet**; chỉ approved peers cần traffic này.

## 36. Remote backend, object storage và sidecars cần network inventory

Khi sử dụng Thanos/Mimir/Cortex, Remote Write, Agent hoặc object storage:

- Prometheus/Agent → remote write receiver cần TLS/authorization + egress.
- Sidecar → object storage cần egress và credentials riêng, không dùng wildcard 443 chung.
- Query frontend/gateway → stores có thể dùng HTTP/gRPC ports do deployment quy định.
- Ruler/Alertmanager/notification webhooks có dependencies riêng.
- Object storage endpoint có thể đổi IP; FQDN-based egress cần CNI/gateway hỗ trợ.

**Ma trận mạng phải cập nhật theo architecture thật.** Không thêm port 10901 hoặc 4317 vào production nếu deployment không dùng components đó.

## 37. Service discovery và kube-apiserver là đường điều khiển nhạy cảm

Kubernetes SD dùng watch/list API. Khi network chặn API, Prometheus có thể không thấy targets mới, không cập nhật Pod IP sau reschedule, hoặc giữ discovery cache cũ.

### Các bước chẩn đoán

1. Trong đúng Pod/ServiceAccount, kiểm DNS `kubernetes.default.svc` theo môi trường được cấp phép.
2. Phân biệt **connection timeout/refused** với HTTP `401/403`.
3. Xem ServiceAccount mount, token và RBAC `list/watch` đúng resource.
4. Kiểm CNI egress policy và API endpoint location.
5. Xem Prometheus service discovery logs/targets và relabel output.
6. Sau khi mở network, xác minh targets mới cập nhật, không chỉ `kubectl get pods` thành công từ laptop.

**Đọc Kubernetes API từ laptop không chứng minh Prometheus Pod được phép kết nối.** Phải kiểm đúng namespace/network identity cần bảo vệ.

## 38. NetworkPolicy có ngoại lệ cho node và `hostNetwork`

Theo [Kubernetes docs](https://kubernetes.io/docs/concepts/services-networking/network-policies/), traffic từ node chứa Pod có các ngoại lệ, và behavior với `hostNetwork` Pod là **implementation-specific**. Đồng thời:

- Kubelet probes có thể đến từ node theo đường mà NetworkPolicy không chặn như Pod thường.
- `hostNetwork` Pod có thể được xem là node-IP traffic thay vì Pod label identity.
- `ipBlock` kết hợp ClusterIP/NodePort/DNAT có kết quả phụ thuộc plugin/đường mạng.
- Tạo NetworkPolicy object không bảo đảm enforcement nếu CNI không hỗ trợ.
- Kết nối đã tồn tại khi policy thay đổi có thể vẫn tiếp tục một thời gian theo implementation.

Với node exporter, host metrics và administrative node APIs, cần **host firewall/cloud security groups/CNI host policies** và kiểm thử thực tế từ vùng mạng không tin cậy.

## 39. NetworkPolicy không hỗ trợ FQDN, TLS identity hay HTTP method chuẩn

NetworkPolicy cơ bản chọn peers bằng `namespaceSelector`, `podSelector`, `ipBlock` cùng `port`/`protocol`. Những trường sau chỉ là **pseudocode KHÔNG HỢP LỆ**:

```yaml
# KHÔNG APPLY: minh họa những điều NetworkPolicy chuẩn không hiểu.
to:
  - fqdn: metrics.example.invalid
allowedPaths:
  - /api/v1/query
requireTLSClientSAN: grafana
```

Lọc FQDN, L7 methods/URLs, TLS identity và service-aware egress cần extension CNI, gateway hoặc service mesh, có version/behavior khác nhau. Không copy pseudo config vào YAML thật.

## 40. DNS, redirects và Service IP làm thay đổi destination

Khi Prometheus scrape hostname:

1. DNS resolve qua resolver phải được phép.
2. TLS certificate SAN/CA khớp server name được cấu hình.
3. Egress policy phải áp đúng IP cuối cùng qua CNI, kể cả Service DNAT.
4. `follow_redirects: false` trong scrape config có thể giảm việc tự theo redirects sang đích không định trước.
5. Nếu dùng proxy, credentials không được tự forward tới các host ngoài allowlist.
6. Đo target/hostname changes, redirect errors và DNS failures trước khi mở thêm đường.

**TLS server verification và destination network allowlist giải quyết hai câu hỏi khác nhau.** Server có cert hợp lệ không có nghĩa toàn bộ destinations HTTPS đều được phê duyệt.

## 41. Guardrails cho scrape endpoint không tin cậy

Ngay cả endpoint đã giới hạn mạng vẫn có thể bị lỗi hoặc compromise rồi trả payload rất lớn.

```yaml
scrape_configs:
  - job_name: user-managed-exporters
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics
    sample_limit: 10000
    body_size_limit: 16MB
    label_limit: 40
    target_limit: 100
    honor_labels: false
    follow_redirects: false
    static_configs:
      - targets:
          - demo-exporter.apps.svc.cluster.local:8080
```

**Giá trị chỉ minh họa.** Kiểm Prometheus version/schema trước khi dùng. Target vượt `sample_limit` có thể khiến **cả scrape fail**, không có đảm bảo ingest 10.000 samples đầu.

| Guardrail | Hạn chế | Không thay thế |
| --- | --- | --- |
| `sample_limit` | Samples sau metric relabel vượt ngưỡng | Không chặn truy cập mạng |
| `body_size_limit` | Body scrape quá lớn | Không xác thực exporter |
| `label_limit` | Số labels quá nhiều trên một sample | Không kiểm danh tính nhãn |
| `target_limit` | Số targets sau relabel quá cao | Không kiểm quyền sửa SD |
| `scrape_timeout` | Exporter treo lâu | Không bảo đảm data completeness |
| `honor_labels: false` | Giảm nguồn ghi đè scraper identity | Không chống mọi poisoning |

**Không tăng limits như giải pháp đầu tiên** khi exporter trả data bất thường. Đo payload, rate, series count và xác định owner trước.

## 42. Không đưa secrets/PII vào labels hoặc instrumentation

```text
Nguy hiểm:
http_requests_total{user_email="person@example.invalid"}
http_requests_total{session_token="SECRET"}
http_requests_total{request_id="unique-every-request"}

Ổn định hơn:
http_requests_total{service="orders",route="/orders/{id}",code="200"}
```

### Rủi ro kép

- **Bảo mật:** labels có thể được đọc từ Prometheus API, Grafana, snapshots, alert annotations và remote backends.
- **Hiệu năng:** giá trị dynamic tăng time-series cardinality, RAM TSDB và WAL.

Filter tại instrumentation/SDK trước; metric relabel xảy ra **sau khi body đã được scrape**, còn write relabel có thể xảy ra **sau local ingest**. Drop ở remote write **không có nghĩa** dữ liệu nhạy cảm chưa từng đi qua exporter/Prometheus TSDB.

Khi phát hiện metric chứa secret, chỉ ngừng scrape **không xóa lịch sử đã ingest**. Cần rotate secret, tìm bản sao ở TSDB/remote/backups và xử lý theo incident policy; không tự gọi Admin API delete mà chưa có change approval.

## 43. Lab A — Vẽ ma trận mạng trước khi chặn traffic

**Mục tiêu:** không thiết kế deny theo suy đoán. Lab dùng bốn thành phần:

```text
Namespace monitoring-lab:
  prometheus-lab (TCP 9090)
  blackbox-lab   (TCP 9115)

Namespace apps-lab:
  checkout-lab   (TCP 8080, GET /metrics)

Namespace telemetry-lab:
  collector-lab  (OTLP HTTP egress)
```

### Nhiệm vụ

1. Chọn caller cho từng endpoint.
2. Ghi luồng chủ động và chiều HTTP response.
3. Xác định quyền **Prometheus → checkout**, **Prometheus → blackbox**, **Blackbox → target approved**.
4. Xác định Grafana có thực sự nằm trong lab không; nếu không, không mở query port cho Grafana.
5. Ghi DNS/API server egress và ai sở hữu các exceptions.
6. Đưa từng dòng vào bảng:

| Source identity | Destination identity | Protocol/port | Purpose | Expected result |
| --- | --- | --- | --- | --- |
| prometheus-lab | checkout-lab | TCP 8080 | Scrape | ALLOW |
| prometheus-lab | blackbox-lab | TCP 9115 | Probe | ALLOW |
| blackbox-lab | approved endpoint | TCP 443 | Outbound probe | ALLOW |
| unknown-pod | checkout-lab | TCP 8080 | Không có | DENY |
| unknown-pod | prometheus-lab | TCP 9090 | Query/ingest không cấp quyền | DENY |

**Đáp án nguyên tắc:** ma trận chỉ ghi flows có use case. Đừng tự mở “monitoring namespace tới mọi Pod/port” nếu chỉ cần scrape checkout:8080.

## 44. Lab B — Xác minh policy selectors trước khi apply

**Điều kiện:** có namespace `monitoring-lab` và `apps-lab` cùng Pods labels được tạo riêng trong một cluster lab được cấp quyền.

### Kiểm tra chỉ đọc

```bash
kubectl get namespaces --show-labels
kubectl -n monitoring-lab get pods --show-labels
kubectl -n apps-lab get pods --show-labels
kubectl -n apps-lab get networkpolicies
```

### Nhận xét

Nếu policy `namespaceSelector.kubernetes.io/metadata.name: monitoring` nhưng namespace lab thực là `monitoring-lab`, rule **không chọn đúng namespace**. Nếu policy `spec.podSelector` không match checkout Pod, policy **không isolate Pod** đó, nguy hiểm hơn một rule deny sai.

### Validate cấu trúc trên tệp lab riêng

```bash
# Chỉ parse/validate client side, không tạo resources.
kubectl apply --dry-run=client -f networkpolicy-lab.yaml
```

**Validation YAML không kiểm CNI thực thi policy**. Runtime positive/negative tests vẫn bắt buộc.

## 45. Lab C — AND so với OR trong NetworkPolicy peers

### Trường hợp AND: đúng khi muốn Pod + namespace đồng thời

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: monitoring-lab
    podSelector:
      matchLabels:
        app: prometheus
```

Một phần tử của list `from` chứa **cả hai selectors**. Chỉ Pods `app=prometheus` thuộc `monitoring-lab` được phép.

### Trường hợp OR: rộng hơn dự kiến

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: monitoring-lab
  - podSelector:
      matchLabels:
        app: prometheus
```

Hai phần tử `from` là **OR**: cho phép mọi Pod trong `monitoring-lab` hoặc mọi Pod `app=prometheus` trong **namespace chứa policy**. Nhiều người đọc nhầm đây là AND.

### Bài tập

Policy nằm trong namespace `apps-lab`. Một Pod `app=frontend` ở `monitoring-lab` có truy cập được không?

**Đáp án:** Với cấu hình OR, có thể **có** vì nhánh namespaceSelector match cả namespace, dù Pod không mang label `app=prometheus`. Với cấu hình AND, **không**.

## 46. Lab D — Kiểm thử positive/negative traffic mà không phá production

**Chỉ trong cluster lab** có CNI thực thi policies, sử dụng một approved debug Pod có `curl`/`wget`. Không cần dùng container production làm công cụ thử mạng.

### Positive test

Từ Pod có identity **Prometheus lab**, GET exporter:

```bash
# Thay bằng tên Service thực và Pod được cấp quyền trong lab.
curl -fsS --connect-timeout 3 --max-time 6 \
  http://checkout-metrics.apps-lab.svc.cluster.local:8080/metrics
```

### Negative test

Từ một Pod **không nằm trong allowlist**, thử cùng TCP port. Mong đợi kết nối không thiết lập hoặc bị chặn theo CNI/gateway. Không lấy một lỗi HTTP `403` làm bằng chứng chắc chắn là NetworkPolicy deny — `403` thường đến từ **ứng dụng/proxy đã nhận request**, còn NetworkPolicy thường chặn ở L3/L4.

### Vì sao cần test DNS riêng?

Nếu `nslookup` bị chặn nhưng TCP Pod IP lại reachable, có thể là DNS egress bị deny, không phải app ingress. Nếu timeout TCP từ allowed Pod nhưng DNS resolve được, xem ingress/egress policies, CNI logs và Service endpoints.

### Kết quả phải lưu

| Test | Expected | Observed | Diễn giải |
| --- | --- | --- | --- |
| Approved Pod → exporter:8080 | Allow | HTTP 200 metrics | Đường scrape còn hoạt động |
| Unapproved Pod → exporter:8080 | Deny | Timeout/reject | CNI policy có hiệu lực |
| Prometheus → DNS:53 | Allow | Resolve đúng | Không chặn nhầm DNS |
| Prometheus → Kubernetes API:443 | Allow | TLS/HTTP auth response | Có đường network; RBAC kiểm riêng |

**Không thử bằng cách gửi lưu lượng dày đặc** để “đo tường lửa”; lab chỉ cần các requests nhỏ theo mục tiêu.

## 47. Lab E — Phân biệt NetworkPolicy deny với HTTP 401/403

Xem các tình huống:

| Hiện tượng | Khả năng đầu tiên | Kiểm tra kế tiếp |
| --- | --- | --- |
| DNS timeout | Egress DNS bị deny | DNS targets, UDP/TCP 53, NodeLocal cache |
| TCP connect timeout | L3/L4 block, routing, app chưa listen | NetworkPolicy, CNI flows, target port |
| TLS handshake failed | Certificate/SNI/CA/mTLS | Server SAN, client cert, TLS settings |
| HTTP 401 | Thiếu hoặc sai authentication | Token/Basic Auth/gateway logs |
| HTTP 403 | Identity có nhưng không được phép | L7 authorization hoặc Kubernetes RBAC |
| HTTP 404 | Path/proxy rewrite sai hoặc route chưa bật | URL, process flags, gateway policy |
| HTTP 429 | Rate limit/quota | Gateway counters, sender throughput |
| HTTP 5xx | Receiver/exporter/proxy có lỗi | Resource pressure và backend logs |

### Câu hỏi

Nếu `up=0` và log scrape có `403 Forbidden`, có nên thêm `0.0.0.0/0` vào egress?

**Không.** HTTP `403` cho thấy request đã tới một HTTP component và bị từ chối, nên trước tiên phải xem token/permission/gateway logic. Mở mạng rộng hơn không sửa đúng nguyên nhân và làm tăng attack surface.

## 48. Lab F — Bảo vệ Pushgateway bằng hai quyền khác nhau

Một batch job cần push metrics, Prometheus cần scrape `/metrics`.

### Mẫu threat review

```text
Writer identity: batch-job-orders
Action: POST/PUT /metrics/job/orders
Scope: chỉ job orders; không xóa job team khác

Reader identity: prometheus-server
Action: GET /metrics

Unknown identity: DENY
```

NetworkPolicy có thể allow hai identities tới Pushgateway port 9091, nhưng **không phân biệt methods**. Với yêu cầu read/write thật sự, thêm L7 proxy/gateway kiểm path/method/token hoặc kiến trúc tương đương.

### Negative test ở lab

Thử **GET `/metrics`** từ identity không thuộc allowlist để xác nhận network deny. Không thử lệnh DELETE nhóm dữ liệu thật hay POST metrics giả vào Pushgateway production.

## 49. Lab G — Blackbox exporter và giới hạn đường đi

**Mục tiêu:** chứng minh chỉ chặn inbound Blackbox chưa đủ.

Cho một module probe HTTPS `approved.example.invalid` (đích giả định). Ba đường cần có:

```text
1) Prometheus -> Blackbox HTTP :9115
2) Blackbox -> DNS resolver :53
3) Blackbox -> approved HTTPS target :443
```

Nếu chặn đường 1, `up` federation/Blackbox scrape fail. Nếu chỉ chặn đường 3, endpoint Blackbox còn reachable nhưng `probe_success` có thể bằng 0. Nếu cho phép mọi đích outbound, một caller có quyền thay target có thể dùng Blackbox như proxy không mong muốn.

### Đáp án

Chỉ mở ingress từ Prometheus **và** egress tới đích/đường DNS được duyệt; bảo vệ quyền sửa probe target list/modules/credentials. Không dùng private subnet wildcard nếu chỉ cần một vài đối tác.

## 50. Lab H — Review một policy có vẻ chặt nhưng thực tế chưa đủ

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitoring-namespace
  namespace: apps-lab
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring-lab
      ports:
        - port: 8080
          protocol: TCP
```

### Đọc đúng rủi ro

1. Bất kỳ Pod nào ở `monitoring-lab` đều có thể gọi checkout:8080, không chỉ Prometheus.
2. Nếu `8080` có `/admin`, NetworkPolicy không chặn HTTP path đó.
3. Nếu checkout bị caller từ node/hostNetwork, có ngoại lệ tùy CNI.
4. Nếu CNI không hỗ trợ enforcement, YAML vẫn có thể được API chấp nhận.
5. Nếu còn NetworkPolicy khác cho phép rộng hơn, rules được **union**, không bị policy này thu hẹp.
6. Nếu Prometheus egress bị isolate, cần allow tương ứng ở chiều source.

**Sửa thiết kế:** thêm `podSelector` trong cùng `from` element, tách metrics listener/port hoặc dùng L7 auth, kiểm toàn bộ policies đang chọn Pod, test từ approved và unapproved Pods.

## 51. Runbook A — Sau default-deny, hàng loạt exporter `up=0`

**Triệu chứng:** ngay sau thay đổi NetworkPolicy, các targets thuộc namespace `apps` đồng loạt `up=0`.

### Khoanh vùng

1. Xác nhận thời điểm policy rollout và danh sách targets thay đổi.
2. Xem `/targets`/`/api/v1/targets` tại Prometheus: timeout, connection refused, 401/403 hay invalid metrics?
3. Kiểm `kubectl get networkpolicies -A`, những policies đang chọn Prometheus và exporters.
4. Đối chiếu namespace labels và Pod labels thực tế, nhất là `namespaceSelector` + `podSelector`.
5. Kiểm cả source egress và destination ingress. Cho một chiều không đủ nếu phía kia bị isolate.
6. Kiểm exporter listen address/port và Kubernetes Service endpoints.
7. Nếu service names không resolve, chuyển điều tra sang DNS.
8. Nếu một job fail còn job khác tốt, so các target ports/namespaces thay vì rollback toàn hệ thống.
9. Đối chiếu positive test trong lab; không nới broad CIDR theo suy đoán.
10. Khi phục hồi, xác nhận có data points mới và không mất alerting rules.

### PromQL hữu ích

```promql
up{job=~".*exporter.*"} == 0
sum by (job) (up == 0)
scrape_duration_seconds{job=~".*exporter.*"}
```

**`up=0` không phân biệt NetworkPolicy và exporter lỗi.** Cần kết hợp HTTP/scrape error reason, network flow logs và Pod events.

## 52. Runbook B — Chặn egress làm Prometheus mất DNS

**Triệu chứng:** targets dùng hostname đồng loạt thất bại, logs báo `no such host`/`lookup timed out` nhưng Pod IP direct test có thể reachable.

### Kiểm tra

1. Kiểm `/etc/resolv.conf` của debug Pod lab (không đọc secret trong production).
2. Xác định DNS implementation: CoreDNS Service, NodeLocal DNSCache hay provider khác.
3. Xác minh DNS resolver IP và Pods/DaemonSet labels thật.
4. Kiểm allow UDP **và** TCP 53 từ Prometheus khi egress isolate.
5. Xem NetworkPolicy CNI và DNAT behavior với DNS ClusterIP.
6. Kiểm DNS health/latency từ nguồn được phép.
7. Chỉ thêm quy tắc đúng resolver, không allow toàn bộ kube-system egress.

### Điều không nên làm

Không đổi toàn bộ `targets: ["10.x.x.x:port"]` từ DNS sang IP cố định như giải pháp dài hạn. Pod IP động khiến monitoring ngừng sau reschedule; sửa DNS policy mới giải quyết nguyên nhân.

## 53. Runbook C — Kubernetes SD trả 403 hoặc timeout

**Triệu chứng:** logs Prometheus báo Kubernetes API forbidden hoặc cannot list/watch Pods.

| Dấu hiệu | Khả năng cao | Hành động |
| --- | --- | --- |
| TCP timeout | Egress/network route/Firewall | Kiểm API endpoint, CNI/egress policy |
| TLS x509 error | CA/server name/clock | Sửa TLS trust và token mount |
| HTTP 401 | ServiceAccount token sai/hết hạn/audience | Xem token lifecycle |
| HTTP 403 | RBAC thiếu `list/watch` | Xem Role/ClusterRole/Binding đúng scope |
| HTTP 200 nhưng targets rỗng | Discovery selectors/relabel | Kiểm namespace selector và relabel output |

### Kiểm RBAC bằng identity thích hợp (chỉ khi được phép impersonate)

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus \
  -n apps
```

Nếu bạn không có quyền impersonation, câu lệnh có thể fail vì thiếu permission **impersonate**, không chứng minh ServiceAccount thiếu `list pods`. Dùng workflow xác minh identity đã được platform team cấp phép.

**Đừng cấp `cluster-admin` để sửa lỗi network timeout.**

## 54. Runbook D — Exporter `/metrics` bị public hoặc reachable ngoài ý muốn

**Triệu chứng:** network scan được phê duyệt phát hiện TCP 9100/8080 hoặc HTTPS endpoint chứa metrics trên IP public/ingress.

### Phản ứng

1. Xác định đường tới endpoint: LoadBalancer, NodePort, Ingress, hostPort, hostNetwork hay firewall.
2. Kiểm thời gian tồn tại, phạm vi truy cập, các labels/metadata đã expose và access logs.
3. Với listener host/node, sửa security group/node firewall hoặc binding/port publishing.
4. Với Pod/service, sửa Service type, Ingress routes, namespace/Pod policies và CNI enforcement.
5. Nếu endpoint mang secrets/PII, kích hoạt incident process và rotate secrets phù hợp; ngừng public route **không xóa dữ liệu đã bị đọc**.
6. Test lại từ approved và unapproved mạng; giữ chứng cứ không chứa secrets.
7. Đảm bảo Prometheus vẫn scrape được sau khi thu hẹp.

**Không xóa exporter rồi coi là đã chữa xong** nếu nguyên nhân vẫn là wildcard firewall hoặc public Ingress route.

## 55. Runbook E — TLS/mTLS/auth làm exporter trả 401/403

**Triệu chứng:** sau khi bật TLS hoặc proxy auth, Prometheus scrape fail.

### Kiểm tra

1. Xác định URL gồm `scheme`, `host`, `port`, `metrics_path`.
2. Xác nhận reverse proxy có route cho `GET /metrics`.
3. TLS CA/server SAN đúng, client có private key/cert hợp lệ.
4. Bearer token/Basic Auth được mount đúng path, có quyền đọc file.
5. Gateway policy có chọn đúng client identity, audience và path?
6. Logs có `401` (authentication), `403` (authorization) hay handshake failure?
7. Kiểm token/cert rotation và clocks; không log token.
8. Sau khi sửa, kiểm target `up=1` và data freshness.

### Không làm

Không tắt TLS verification, disable auth hoặc tạo token `admin` dùng chung cho mọi exporters như một workaround.

## 56. Runbook F — Query API mở rộng hơn policy đã định

**Triệu chứng:** một workload không thuộc Grafana/monitoring vẫn đọc được `/api/v1/query` hoặc `/api/v1/targets`.

### Điều tra

1. Xác định caller dùng Pod IP, ClusterIP, Ingress, NodePort, port-forward hay proxy route.
2. Kiểm toàn bộ NetworkPolicies chọn Prometheus Pod; **union of allows** có policy cũ mở rộng không?
3. Kiểm Service/Ingress trực tiếp tới Pod có bypass query gateway không.
4. Xem CNI có enforce chính sách ở đường traffic thực không.
5. Kiểm load balancer/cloud SG, hostNetwork và node traffic.
6. Kiểm Prometheus web auth và gateway L7 authorization, có phân biệt user query và ingest không?
7. Thu hẹp flows, test lại bằng identity không được phép và theo dõi query availability.
8. Tìm dấu hiệu truy vấn dữ liệu ngoài phạm vi và mở incident review nếu cần.

**NetworkPolicy chỉ theo port không đủ** nếu người đọc query cùng port với receiver/admin routes; phải audit L7 path policies.

## 57. Runbook G — Blackbox/SNMP exporter bị dùng probe ngoài phạm vi

**Triệu chứng:** exporter logs/egress flow records cho thấy probes tới subnet/host không nằm trong inventory được phê duyệt.

### Xử lý

1. Khoanh caller nào gọi `/probe` và ai có quyền sửa target/module.
2. Thu hẹp inbound chỉ từ approved Prometheus/automation identities.
3. Thu hẹp egress từ exporter theo subnet/port hoặc egress gateway.
4. Kiểm probe modules có credentials/authorization nhạy cảm không.
5. Thu hồi/rotate credential có khả năng bị đưa sang endpoint ngoài ý muốn.
6. Rà soát redirect/DNS resolution/HTTP proxy behavior.
7. Gắn owner và allowlist change process cho targets mới.
8. Theo dõi exporter probe volume/targets và unexpected egress.

Không chỉ sửa `scrape_configs` vì exporter API có thể vẫn trực tiếp reachable.

## 58. Runbook H — OTLP hoặc Remote Write receiver tăng series bất thường

**Triệu chứng:** sau khi bật endpoint ingest, Prometheus RSS/WAL/PVC tăng, query chậm hoặc `429/5xx`.

### Kiểm tra

1. Xác minh endpoint nào bật: `--web.enable-otlp-receiver` hay `--web.enable-remote-write-receiver`.
2. Kiểm những source identities thật có quyền gọi ingress gateway.
3. Xem request rate/body sizes, HTTP statuses, batch/retries và sender queues.
4. Kiểm `prometheus_tsdb_head_series` và series created/removed rate.
5. Kiểm resource/metric labels không kiểm soát (request ID, Pod UID, tenant tự gán).
6. Đánh giá duplicate/OOO errors từ nhiều senders cùng labelset.
7. Siết source allowlist/quotas và label transformation tại Collector/SDK.
8. Nếu input rate vượt receiver capacity lâu dài, scale backend hoặc đổi ingest architecture.
9. Khi recovery, xác minh query correctness và không có data gaps ngoài SLO.

**Không giải quyết bằng xóa WAL hoặc tăng queue vô hạn.** Cần khắc phục nguồn traffic và ingestion budget.

## 59. Runbook I — Alertmanager có alerts nhưng không gửi notifications

**Triệu chứng:** Prometheus đánh giá alerting rules thành công, Alertmanager nhận alert nhưng on-call không nhận thông báo.

### Chẩn đoán ba luồng

1. **Prometheus → Alertmanager :9093**: có tới được API không?
2. **Alertmanager ↔ Alertmanager :9094 TCP/UDP** (nếu HA): gossip/cluster members healthy không?
3. **Alertmanager → notification provider**: DNS, TLS, SMTP/HTTPS egress, token và quotas có hoạt động không?

`/-/ready` của một Alertmanager replica không chứng minh external webhook/mail delivery đã thành công. Xem notifications failed/retried, provider status, silences/route config và access controls.

### Không mở bừa

Không allow mọi TCP/UDP egress để chữa một webhook `403`; xác minh certificate, token/tenant permission và exact destination.

## 60. Runbook J — NetworkPolicy có rồi nhưng traffic vẫn đi qua

**Triệu chứng:** YAML policy tồn tại, nhưng negative test từ unauthorized Pod vẫn kết nối thành công.

### Checklist nguyên nhân

1. CNI có thực thi NetworkPolicy hay chỉ lưu API object?
2. Policy `namespace` đúng và `spec.podSelector` match Pod muốn bảo vệ?
3. Có NetworkPolicy **khác** cho phép traffic đó không (union of allows)?
4. `namespaceSelector` và `podSelector` có bị tách thành hai OR elements?
5. Caller đi qua Pod network hay host/node/`hostNetwork`/Ingress path?
6. Traffic đến Pod IP, ClusterIP hay node IP qua DNAT?
7. Test dùng connection đã có từ trước? Hãy tạo connection mới để kiểm.
8. CNI đã áp rule xong chưa (eventual enforcement delay)?
9. NodeLocal DNS/cache hoặc kubelet traffic có ngoại lệ?
10. Đã xem CNI flow logs/host firewall thay vì kết luận chỉ từ `kubectl get networkpol`?

**Kết luận:** Kubernetes API chấp nhận NetworkPolicy không phải bằng chứng network path đã bị chặn. Chỉ negative test và các logs ở data plane mới chứng minh enforcement trong phạm vi đã kiểm.

## 61. Security observability: theo dõi cả policy, traffic và dữ liệu

Một hệ thống đã siết mạng nhưng mất `/metrics` sẽ làm mù vận hành. Vì thế cần đo đồng thời **an ninh** và **khả năng giám sát**.

| Mức | Telemetry | Giải thích |
| --- | --- | --- |
| Network/CNI | Allowed/denied flows theo source/destination/port | Chính sách có tác dụng không? |
| DNS | DNS query success, latency, failures | Deny egress có làm hỏng service discovery? |
| TLS/Auth | TLS handshake, 401/403 và cert expiry | Credential hoặc gateway policy lỗi? |
| Prometheus scrape | `up`, `scrape_duration_seconds` | Targets có scrape được không? |
| SD | Discovered/active target counts, Kubernetes watch errors | Có mục tiêu nào biến mất do mạng/RBAC? |
| Prometheus web | HTTP requests theo route/status/duration | Query/ingest/admin access có bất thường? |
| TSDB | `prometheus_tsdb_head_series`, append rate, WAL/disk | Ingest có gây cardinality pressure? |
| Remote Write | Pending, send retries/failures, timestamp lag | Egress remote backend bị lỗi? |
| Collector/OTLP | Accepted/rejected metric points, exporter queue | Push pipeline còn hoạt động? |
| Alertmanager | Delivery failures, gossip peers, silences | Đường notification có thông suốt? |
| Independent monitor | API endpoint/heartbeat/expected targets | Prometheus có tự mất khả năng báo lỗi không? |

### Một số query tham khảo

```promql
# Các scrape targets đang fail.
sum by (job) (up == 0)

# Active TSDB series (quan sát cardinality).
prometheus_tsdb_head_series

# Churn: số series tạo trong 15 phút.
increase(prometheus_tsdb_head_series_created_total[15m])

# Target scrape vượt sample limit (tùy phiên bản).
increase(prometheus_target_scrapes_exceeded_sample_limit_total[15m])

# Blackbox targets không probe thành công (nếu job có metric này).
probe_success{job="blackbox-approved"} == 0
```

**Tên self-metrics thay đổi theo phiên bản và config.** Query rỗng không tự bằng 0; phải kiểm `/metrics` thực tế, nguồn scrape và rule selectors.

### Ví dụ alert khi nhiều exporters cùng fail

```yaml
groups:
  - name: monitoring-network-health
    interval: 1m
    rules:
      - alert: MultipleExporterScrapesFailed
        expr: |
          sum by (job) (up{job=~".*exporter.*"} == 0) > 5
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Nhiều exporter trong một job cùng không scrape được"
```

Đây **chỉ là ví dụ**; ngưỡng 5 phải tùy số targets và lịch maintenance. Nếu Prometheus itself down, nó không đánh giá rule này — cần monitor độc lập và tín hiệu từ CNI/gateway.

## 62. Quy trình triển khai siết mạng có thể rollback

```mermaid
flowchart TD
  A["Inventory endpoints, owners, ports, identities"] --> B["Vẽ traffic matrix và SLO"]
  B --> C["Chọn CNI support, policies và L7 gateway"]
  C --> D["Validate YAML + labels + namespaces"]
  D --> E["Canary tại namespace/Pod lab"]
  E --> F["Positive + negative tests"]
  F --> G{"Scrape + query + alerts đều khỏe?"}
  G -->|Không| H["Rollback policy trong source-of-truth"]
  G -->|Có| I["Rollout theo nhóm namespace"]
  I --> J["Giám sát traffic denies và missing metrics"]
```

### Trước rollout

1. Chọn owner và cửa sổ thay đổi; xác định cách truy cập khẩn cấp còn hoạt động khi Prometheus bị mất network.
2. Lập danh mục đầy đủ app exporters, node exporters, KSM, Blackbox/SNMP, Pushgateway, Prometheus, Grafana, Alertmanager, Kubernetes API, DNS, Remote Write/OTLP và sidecars đang dùng.
3. Ghi **source/destination Pod labels/namespace labels**, port/protocol, URL path và nhóm quyền.
4. Kiểm CNI policy support, hostNetwork behavior và network topology.
5. Thiết kế deny mặc định **trước**, rồi thêm allows đúng use case, nhưng **không áp production deny trước khi kiểm đủ allows**.
6. Validate với `kubectl --dry-run` và policy lint/admission theo công cụ được phép.
7. Chuẩn bị dashboard scrape target count, CNI denies, DNS/API failures và rollback trigger.

### Rollout từng bước

1. Apply vào một namespace **lab** với targets giả lập.
2. Positive test approved caller và negative test unapproved caller.
3. Canary vào một namespace workload thật có quyền, không làm cả fleet cùng lúc.
4. Theo dõi ít nhất nhiều chu kỳ scrape và SD refresh, không chỉ một lần `up=1`.
5. Đảm bảo recording/alerting rules không thiếu series, Grafana query và Alertmanager notifications vẫn ổn.
6. Kiểm Remote Write/OTLP queue không tăng nếu mở/đóng egress.
7. Ghi lại kết quả tests và các ngoại lệ có owner, expiry date.
8. Rollout phần còn lại theo GitOps/change management.

### Rollback

Rollback về **bản policy đã duyệt** trong source-of-truth, không thao tác xóa ngẫu nhiên NetworkPolicy của namespace production. Nếu policy deny làm monitoring gián đoạn, cần giữ logs bằng kênh độc lập để xác minh nguyên nhân. Khôi phục đường mạng không tự backfill samples bị bỏ lúc exporter không scrape được; phải ghi data gap và ảnh hưởng SLO.

## 63. Bài tập tự đánh giá có đáp án

### Bài 1 — Exporter `/metrics` có thể public chỉ vì read-only?

**Đáp án:** Không. Metrics/labels có thể tiết lộ hạ tầng, dễ gây resource exhaustion khi scrape dày. Chỉ trusted scrapers được phép truy cập, có network/auth/TLS tùy threat model.

### Bài 2 — Prometheus scrape là kết nối chiều nào?

**Đáp án:** Prometheus **chủ động** kết nối đến exporter (TCP GET), exporter trả response trên cùng connection. NetworkPolicy cần source egress và destination ingress khi các Pods bị isolate.

### Bài 3 — Chặn ingress Prometheus thì exporter có bị chặn?

**Đáp án:** Không nhất thiết. Prometheus là **source** của scrape; muốn bảo vệ exporter phải kiểm destination ingress và Prometheus egress, không chỉ bảo vệ HTTP API của Prometheus.

### Bài 4 — `NetworkPolicy` mặc định khi namespace không có policies?

**Đáp án:** Pods thường **non-isolated** cho các chiều không được chọn bởi policy. CNI phải thực thi NetworkPolicy thì rules mới có hiệu lực.

### Bài 5 — Có explicit deny rule được ưu tiên hơn allow trong NetworkPolicy?

**Đáp án:** Không trong NetworkPolicy cơ bản. Các allows của policies áp dụng cùng chiều được **union**; phải sửa/remove nguồn allow không mong muốn.

### Bài 6 — `namespaceSelector` và `podSelector` cùng một phần tử `from` là gì?

**Đáp án:** **AND**: namespace match và Pod match đồng thời.

### Bài 7 — Hai phần tử `from` tách riêng namespaceSelector và podSelector là gì?

**Đáp án:** **OR**: một nhánh cho namespace, một nhánh cho Pod match theo phạm vi mặc định. Có thể mở rộng quyền ngoài ý muốn.

### Bài 8 — Chặn egress Prometheus, thứ gì dễ bị mất đầu tiên?

**Đáp án:** DNS, Kubernetes API discovery, exporters, Alertmanager và remote storage. Phải inventory từng dependency.

### Bài 9 — Mở mỗi UDP 53 có đầy đủ DNS?

**Đáp án:** Chưa chắc. DNS có thể dùng TCP fallback, và NodeLocal DNSCache/Service IP cần đúng identity/topology.

### Bài 10 — Kubernetes ServiceAccount có RBAC đủ nhưng network API timeout?

**Đáp án:** Đây có thể là network/CNI/firewall problem; RBAC không sửa timeout. Kiểm API endpoint egress, DNS và route trước.

### Bài 11 — Kubernetes API trả `403 Forbidden`, có cần mở mọi port?

**Đáp án:** Không. HTTP 403 cho biết đã đến một HTTP component nhưng không được authorize; kiểm Role/RoleBinding/identity.

### Bài 12 — Vì sao chỉ cho TCP 9090 không đủ phân quyền?

**Đáp án:** Trên port 9090 có query/admin/ingest routes. NetworkPolicy không lọc HTTP paths/methods. Cần L7 gateway và tắt các routes không cần.

### Bài 13 — `--web.enable-admin-api` có nên bật công khai?

**Đáp án:** Không. Nó bật các API quản trị có thể xóa dữ liệu; mặc định nên tắt, chỉ bật theo workflow được phê duyệt và access controls chặt.

### Bài 14 — `--web.enable-lifecycle` ảnh hưởng gì?

**Đáp án:** Bật `/-/reload` và `/-/quit` qua HTTP; cần bảo vệ path/method hoặc tránh bật nếu không cần.

### Bài 15 — `--web.config.file` là Prometheus YAML config thông thường?

**Đáp án:** Không. Nó là **web config riêng** cho TLS/basic auth, validate bằng `promtool check web-config`; `prometheus.yml` validate bằng `promtool check config`.

### Bài 16 — TLS/mTLS có thay thế NetworkPolicy?

**Đáp án:** Không. TLS xác minh/mã hóa kết nối, còn NetworkPolicy kiểm soát luồng Pod/IP/port; L7 auth/ACL kiểm quyền path/method. Nên phối hợp các lớp.

### Bài 17 — `insecure_skip_verify: true` chữa x509 lỗi?

**Đáp án:** Nó bỏ xác minh server, làm suy yếu bảo mật; không nên dùng. Sửa CA bundle, certificate SAN/hostname, clock và trust chain.

### Bài 18 — Node exporter dùng `hostNetwork`, NetworkPolicy Pod-only đủ chưa?

**Đáp án:** Không bảo đảm. CNI có thể xử lý hostNetwork như node traffic; kiểm node firewall, SG/ACL, CNI host policy và negative tests.

### Bài 19 — Blackbox exporter nhận `target` từ URL có vấn đề gì?

**Đáp án:** Caller được phép có thể khiến exporter kết nối tới destination ngoài mong muốn; hạn chế ingress, egress, target allowlist, modules và credentials.

### Bài 20 — SNMP exporter cần bảo vệ cả hai chiều?

**Đáp án:** Có. Prometheus → SNMP exporter HTTP và SNMP exporter → devices UDP/161 cần policies/ACL đúng; không cho thiết bị tùy ý.

### Bài 21 — Pushgateway chỉ cho GET metrics?

**Đáp án:** Không. Nó hỗ trợ push/mutation metric groups; writers và readers cần quyền khác nhau ở L7. NetworkPolicy theo TCP port không phân biệt POST/DELETE.

### Bài 22 — Vì sao `honor_labels: true` có rủi ro?

**Đáp án:** Nó cho labels từ exporter có thể thắng labels của scraper khi trùng; nếu exporter không tin cậy có thể giả identity `job`/`instance`. Dùng có chủ đích cho Federation/Pushgateway.

### Bài 23 — Federation `/federate` chỉ đọc thì hoàn toàn an toàn?

**Đáp án:** Không. Nó có thể lộ series/labels và chịu query/serialization tải lớn; cần auth, source allowlist và budget.

### Bài 24 — Receiver Remote Write được bật bằng gì?

**Đáp án:** `--web.enable-remote-write-receiver`; endpoint `POST /api/v1/write`. Mặc định không nên bật nếu không có use case.

### Bài 25 — Receiver OTLP Metrics có cùng protocol với Remote Write?

**Đáp án:** Không. OTLP/HTTP metrics sử dụng `POST /api/v1/otlp/v1/metrics` với `--web.enable-otlp-receiver`; Remote Write có payload/route khác.

### Bài 26 — Mở 443 ra `0.0.0.0/0` để chữa Remote Write 403?

**Đáp án:** Không. HTTP 403 thường là authorization/quota/gateway. Mở toàn Internet tăng attack surface mà chưa giải quyết nguyên nhân.

### Bài 27 — `sample_limit: 10000` có giữ 10.000 mẫu đầu?

**Đáp án:** Không nên giả định. Vượt limit có thể fail **toàn bộ scrape**; cần xem logs và giảm nguồn metrics/cardinality đúng cách.

### Bài 28 — CNI đã tạo NetworkPolicy nhưng unauthorized Pod vẫn truy cập?

**Đáp án:** Kiểm CNI support, selectors, policy khác union allow, hostNetwork/node traffic, DNAT và tạo connection mới sau khi enforcement hoàn tất.

### Bài 29 — Vì sao ngừng scrape không xóa secrets đã nằm trong labels?

**Đáp án:** Labels có thể còn trong local TSDB, remote stores, snapshots và backups; cần incident response, rotate secret và xử lý retention/deletion có quyền.

### Bài 30 — Nghiệm thu deny-all thành công cần chứng cứ gì?

**Đáp án:** **Positive tests** từ approved caller vẫn scrape/query/notify được, **negative tests** từ unauthorized caller bị chặn, CNI flow logs xác nhận, DNS/API SD khỏe, không có target/series gaps ngoài SLO.

## 64. Checklist nghiệm thu giới hạn mạng cho hệ thống Prometheus

### Inventory và trust boundaries

1. Đã xác định **ai là exporter, ai là scraper, ai là query client, ai là ingest sender**?
2. Có sơ đồ source → destination → TCP/UDP port/HTTP path cho tất cả luồng thật?
3. Có chủ sở hữu và lý do nghiệp vụ cho mỗi allow rule?
4. Đã phân biệt response của scrape với kết nối outbound chủ động?
5. Có inventory exporters dùng Pod network khác với `hostNetwork`/host port?
6. Đã liệt kê Grafana, Alertmanager, DNS, Kubernetes API, Remote Write, OTLP, sidecars?
7. Có phân loại metadata trong metrics là public/internal/confidential?
8. Có hạn chế truy cập tới `/metrics`/`/debug/pprof`/Prometheus UI/API?
9. Có thay thế network allow rộng bằng source/target identities cụ thể?
10. Có change review/expiry/owner cho ngoại lệ firewall?

### Kubernetes NetworkPolicy

11. CNI hiện tại **thực thi** NetworkPolicy, không chỉ chấp nhận API object?
12. Đã ghi rõ default-deny theo namespace/Pod scope trước rollout?
13. Có hiểu mặc định non-isolated khi policy không chọn Pod/chiều?
14. Có hiểu nhiều policies **union allow**, không có explicit deny priority?
15. `spec.podSelector` match **Pods cần bảo vệ**, không match nhầm?
16. `namespaceSelector` match **namespace labels thực tế**, không suy đoán từ Pod labels?
17. `namespaceSelector` + `podSelector` nằm trong **cùng element** khi muốn AND?
18. Có loại bỏ các OR peers vô tình mở quá rộng?
19. Khi isolate hai phía, đã allow **source egress + destination ingress**?
20. Không mở `namespaceSelector: {}` cho mọi namespace nếu không cần?
21. DNS UDP/TCP 53 đã được allow tới đúng resolver/NodeLocal implementation?
22. Kubernetes API/Service discovery egress đã được kiểm với endpoint thực?
23. Không suy rằng mở TCP 443 tương đương có Kubernetes API RBAC?
24. Có kiểm Service IP/Pod IP/NodePort/DNAT behavior theo CNI?
25. Có xem ngoại lệ node traffic, kubelet và `hostNetwork`?
26. Có phối hợp host firewall/cloud SG/CNI host policies cho node exporter?
27. Có kiểm cả ingress query gateway và direct Pod-IP bypass?
28. Có lưu kết quả positive **và** negative tests từ Pods/mạng khác nhau?
29. Các tests tạo **kết nối mới** sau khi policy được enforce?
30. Có đọc CNI flow logs/observability thay vì chỉ nhìn YAML?

### TLS, credentials và L7 authorization

31. Prometheus web listener có auth/TLS hoặc nằm sau private gateway phù hợp?
32. Basic Auth (nếu dùng) chạy qua HTTPS, mật khẩu lưu dưới dạng bcrypt hash?
33. `promtool check web-config` và `promtool check config` đã được kiểm riêng?
34. TLS CA/certificate SAN/server name/mTLS identity được verify đúng?
35. Không để `insecure_skip_verify: true` trong production config?
36. Secrets/tokens/client certificates chỉ được mount cho ServiceAccounts cần thiết?
37. Query, ingest và admin đã có **phân quyền riêng** theo path/method/identity?
38. Direct bypass vào Prometheus web port đã được chặn?
39. `--web.enable-admin-api` tắt khi không cần?
40. `--web.enable-lifecycle` tắt hoặc chỉ controller có quyền truy cập?
41. Query clients có giới hạn request concurrency/time/rate theo SLO?
42. HTTP proxy có bảo vệ `Authorization` headers và không ghi credentials vào logs?

### Exporters và ingestion

43. Application `/metrics` chỉ nhận trusted scrapers, không công khai Internet?
44. Node exporter TCP 9100/hostNetwork được bảo vệ bằng đúng host/network layer?
45. Kube-state-metrics RBAC và HTTP access không lộ topology ngoài ý muốn?
46. Blackbox exporter inbound được giới hạn và egress target list có kiểm soát?
47. SNMP exporter không thể probe thiết bị ngoài management inventory?
48. Pushgateway writers/readers có rights khác nhau ở L7?
49. `honor_labels: true` chỉ dùng với source trusted và có lý do?
50. Federation `/federate` chỉ phục vụ trusted parent queries, có cardinality budget?
51. Remote Write receiver `/api/v1/write` mặc định tắt nếu không cần?
52. OTLP receiver `/api/v1/otlp/v1/metrics` mặc định tắt nếu không cần?
53. Sender allowlist/mTLS/tokens/quotas/rate limits đã kiểm cho ingest?
54. Không đồng nhất OTLP/HTTP với OTLP/gRPC hoặc Prometheus Remote Write?
55. `sample_limit`, `body_size_limit`, `label_limit` có được sizing từ workload thực?
56. Đã kiểm nguy cơ dynamic `__address__`/SD metadata điều khiển scrape destinations?
57. Không đưa secrets, request ID, raw user identifiers vào metric labels?
58. Đã có incident procedure nếu dữ liệu nhạy cảm xuất hiện trong TSDB/backups?

### Operational readiness và nghiệm thu

59. CNI/DNS/Kubernetes API, scrape `up`, Alertmanager delivery và remote queue đều được monitor?
60. Có monitor độc lập khi chính Prometheus/network đường giám sát bị hỏng?
61. Có runbook cho DNS timeout, 401/403, 404, node/hostNetwork bypass, public exporter?
62. Có runbook Blackbox/Pushgateway/OTLP/Remote Write/Alertmanager failures?
63. Change plan có canary, positive/negative tests và source-of-truth rollback?
64. Rollback có được kiểm mà **không xóa dữ liệu hoặc secrets**?
65. Đã quan sát nhiều chu kỳ scrape và data freshness sau thay đổi?
66. Đã đo series cardinality, TSDB WAL/disk và query load sau khi mở ingest?
67. Alerting/recording rules không mất input series do NetworkPolicy?
68. Có kiểm privacy của labels trên Grafana, API, remote stores, snapshots?
69. Các ngoại lệ mạng tạm thời có owner, lý do và thời hạn thu hồi?
70. Chỉ nghiệm thu khi **kết nối được phép vẫn khỏe và kết nối trái phép bị chặn**?

## 65. Tổng kết: bảo vệ toàn bộ đường metrics mà không làm mù monitoring

**Giới hạn mạng tới endpoint metrics, exporters và các điểm tiếp nhận dữ liệu** là bài toán về cả **đường kết nối lẫn quyền sử dụng endpoint**:

```text
Trusted Prometheus
   -> approved exporter /metrics                (pull, read)
   -> Kubernetes API / DNS                      (discovery/control)
   -> Alertmanager                              (notification/control)
   -> remote storage                            (push, write)

Approved SDK/Collector
   -> ingest gateway -> OTLP/Remote Write       (push, write)

Approved Grafana/SRE
   -> query gateway -> Prometheus API           (query, read)

Untrusted workloads / external networks
   -X-> exporter /metrics
   -X-> Blackbox/SNMP probe target selection
   -X-> Pushgateway write API
   -X-> Prometheus admin/lifecycle APIs
   -X-> OTLP/Remote Write ingest
```

Ba nguyên tắc phải giữ:

1. **Đúng người, đúng đường, đúng quyền:** NetworkPolicy/host firewall giới hạn nguồn, đích và port; TLS/mTLS xác minh kênh; L7 gateway xác thực, phân quyền path/method, rate limits. Không có lớp nào thay thế toàn bộ các lớp khác.
2. **Chặn có kiểm chứng:** Kubernetes NetworkPolicy là **allow-list cộng dồn**, có ngoại lệ node/`hostNetwork` và phụ thuộc CNI. Luôn kiểm source egress + destination ingress, DNS/API discovery, Service DNAT và **negative tests** bên cạnh positive tests.
3. **Bảo vệ nhưng không làm mù giám sát:** Sau khi siết mạng, Prometheus phải vẫn scrape exporters, evaluate rules, gửi alerts, query qua Grafana và gửi dữ liệu tới backend nếu có. Theo dõi `up`, data freshness, network flow denies, TSDB series/churn và receiver queues. Có monitor độc lập khi hệ thống monitoring bị chặn.

Quy trình thành công kết thúc bằng bằng chứng: **approved clients vẫn được phục vụ đúng use case; unapproved clients không thể đọc/ghi hoặc tạo probes ngoài phạm vi; endpoints nhạy cảm không public; credentials được bảo vệ; và SLO observability vẫn được giữ**.

### Tài liệu chính thức để kiểm chứng

- [Prometheus — Security Model: Prometheus, exporters, Blackbox/SNMP, Pushgateway, Alertmanager](https://prometheus.io/docs/operating/security/)
- [Prometheus — HTTPS and Authentication: TLS, mTLS, web.config.file, Basic Auth](https://prometheus.io/docs/prometheus/latest/configuration/https/)
- [Prometheus — Basic Auth guide: bcrypt và promtool check web-config](https://prometheus.io/docs/guides/basic-auth/)
- [Prometheus — Configuration reference: scrape, authorization, tls_config, limits, relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — CLI reference: web listener, admin/lifecycle, OTLP, Remote Write flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — HTTP API: query, admin, OTLP, Remote Write receiver](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Using Prometheus as OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)
- [Prometheus — Federation: source permissions và honor_labels](https://prometheus.io/docs/prometheus/latest/federation/)
- [Prometheus — Query security and limits](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Remote Write tuning and risks](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Alertmanager HTTPS and Authentication](https://prometheus.io/docs/alerting/latest/https/)
- [Prometheus — Pushgateway best practices](https://prometheus.io/docs/practices/pushing/)
- [Prometheus — Blackbox exporter configuration](https://github.com/prometheus/blackbox_exporter)
- [Prometheus — SNMP exporter documentation](https://github.com/prometheus/snmp_exporter)
- [Kubernetes — Network Policies: default deny, selectors, stateful replies, hostNetwork và limitations](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Declare Network Policy tutorial](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Service networking and Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
