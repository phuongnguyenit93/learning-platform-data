# Đích hiển thị DOWN do mạng, xác thực, đường dẫn hoặc thời gian chờ

## 1. Tình huống: exporter vẫn chạy nhưng Prometheus báo DOWN

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, người học đã làm quen với mô hình thu thập metrics dạng chuỗi thời gian, scrape, service discovery, relabeling, PromQL, recording/alerting rules, TSDB, Grafana và các giới hạn hiệu năng/cardinality. Ở chương **Xử lý sự cố**, vấn đề rất thường gặp là một target xuất hiện màu đỏ **DOWN** trên trang **Status → Targets** của Prometheus.

Hãy hình dung dịch vụ Checkout đang chạy trên Kubernetes:

```text
Ứng dụng:             checkout-api
Namespace:            shop
Service metrics:      checkout-api-metrics:8080
Exporter endpoint:    /actuator/prometheus
Prometheus scrape:    mỗi 30s, timeout 10s
Target trên trang UI: DOWN
```

Khi đó không nên vội kết luận “Checkout đã chết”. Một ứng dụng vẫn xử lý request bình thường trong khi Prometheus không đọc được metrics vì:

- Prometheus không phân giải được tên DNS hoặc không kết nối TCP đến Pod/Service.
- Một firewall/NetworkPolicy, service mesh, mTLS hoặc proxy chặn kết nối.
- Prometheus gọi HTTP trong khi exporter chỉ phục vụ HTTPS, hoặc chứng chỉ TLS không được tin cậy.
- Exporter yêu cầu Basic/Bearer/OAuth2 và Prometheus không gửi credential đúng.
- Đường dẫn thực là `/actuator/prometheus` nhưng Prometheus đang GET `/metrics`.
- Endpoint trả HTTP 200 nhưng body không hợp định dạng metrics.
- Response quá chậm, vượt `scrape_timeout` hoặc bị giới hạn samples/body/labels.

Đồng thời, có tình huống ngược: **target không xuất hiện trong danh sách Active Targets** vì discovery hoặc target relabeling đã loại nó. Đây **không phải một target Active nhưng DOWN**, và cần hướng xử lý khác.

> **Thông điệp chính:** kiểm tra **vị trí và loại lỗi** trước khi chỉnh cấu hình. Với target Active DOWN, ưu tiên bằng chứng `scrapeUrl`, `lastError`, `lastScrape` và thời lượng scrape trên Targets API; với target vắng, ưu tiên **discovery → target relabeling → chọn monitors/jobs**.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác ý nghĩa `up=0`, `up=1` và chuỗi `up` **không tồn tại**.
2. Dùng trang Targets và HTTP API để xác định một target đang Active, Dropped, hoặc chưa được discover.
3. Phân loại `lastError` theo DNS, TCP, TLS, HTTP status/auth, path, redirect, scrape timeout, parser và limits.
4. Thực hiện phép thử kết nối từ **cùng network vantage point với Prometheus**, tránh kết luận sai từ laptop hoặc container khác.
5. Xác minh `scheme`, `metrics_path`, query params, port, relabeling `__address__`/`__scheme__`/`__metrics_path__`.
6. Kiểm tra Basic/Bearer/OAuth2 và TLS/CA/SNI/mTLS mà **không lộ credentials hoặc tắt verify TLS trong production**.
7. Phân tích `scrape_interval`/`scrape_timeout`, exporter chậm, response size và limits.
8. Xử lý tương tác giữa ServiceMonitor, PodMonitor, Service port, Endpoints/EndpointSlice, NetworkPolicy và Prometheus Operator.
9. Viết PromQL/alert để phân biệt target scrape lỗi với target mất khỏi discovery, và không biến missing thành zero.
10. Hoàn thành lab read-only, runbook, case study, bài tập có đáp án và checklist khôi phục.

**Phạm vi:** mọi hostname, Pod name, namespace, địa chỉ và giá trị trong bài đều là **fixture minh họa**, không chứng minh có một hệ thống thật đang lỗi. Các lệnh chỉ nên chạy trên hệ thống bạn có quyền quan sát. Không dùng quét mạng diện rộng hoặc thử bypass xác thực để “test target”.

## 2. Đầu tiên, phân biệt DOWN, UP và ABSENT

### 2.1. `up` là metric do Prometheus tạo cho mỗi lần scrape

Với một target đang được scrape:

```promql
up{job="checkout-api",instance="checkout-1:8080"}
```

Trong các điều kiện thông thường:

| Giá trị | Nghĩa của Prometheus | Không chứng minh được |
| --- | --- | --- |
| `up=1` | Lần scrape gần nhất được coi là thành công | Không đảm bảo ứng dụng xử lý nghiệp vụ tốt hay tất cả metrics đã xuất |
| `up=0` | Lần scrape thất bại | Không chứng minh process/app chết; có thể do path/auth/TLS/timeout/parse/limits |
| Không có `up` series | Không có chuỗi matching ở thời điểm query | Không tự là `up=0`; có thể target mất khỏi discovery, job không tồn tại, labels đổi, lookback/stale |

Đặc biệt, **DOWN trên trang Targets** thường là mục tiêu đang Active nhưng scrape hiện tại thất bại. Nếu target bị drop bởi relabeling hoặc không được discover, trang Active Targets có thể **không có dòng nào** cho target ấy.

### 2.2. Một target có thể DOWN dù app health-check báo OK

```text
GET /health         → 200 OK
GET /ready          → 200 OK
GET /metrics        → 401 Unauthorized
Prometheus up       → 0
```

Lý do: Prometheus đang lấy **metrics endpoint**, không gọi endpoint health. Auth policy khác nhau giữa các paths là bình thường; cần cấu hình bảo mật đúng cho scrape.

### 2.3. Một exporter có thể UP dù dịch vụ phía sau DOWN

Với Blackbox Exporter, Prometheus có thể scrape được endpoint `/probe` của exporter và ghi:

```promql
up{job="blackbox-http",instance="https://checkout.example.invalid"} == 1
```

nhưng:

```promql
probe_success{job="blackbox-http",instance="https://checkout.example.invalid"} == 0
```

Nghĩa là **Prometheus → Blackbox Exporter scrape thành công**, còn **Blackbox Exporter → website được probe thất bại**. Hai đường mạng khác nhau, hai kết luận khác nhau. Với SNMP/multi-target exporters cũng cần phân biệt exporter availability và remote device health.

### 2.4. Không biến mất dữ liệu thành giá trị 0

Một dashboard có thể dùng:

```promql
up{job="checkout-api"} or vector(0)
```

Biểu thức này có thể thêm một chuỗi **không có labels** mang số 0 khi không match dữ liệu, làm người xem tưởng target cụ thể DOWN. Nó không tự khôi phục identity của target đã mất. Khi cần giám sát **expected targets**, phải có inventory hoặc label/selector đủ rõ để phát hiện một instance biến mất.

### 2.5. Dữ liệu có độ trễ và lookback

`up` được đánh giá theo chu kỳ scrape và có semantics staleness. Tại một khoảng rất gần khi thay config, targets vừa được tạo, hoặc target vừa bị drop, PromQL instant query có thể chưa phản ánh trạng thái bạn tưởng tượng.

Khi đối chiếu:

- Ghi thời điểm `lastScrape` và time zone (UTC/local).
- So `scrape_interval` với khoảng chờ bạn quan sát.
- Xem range query có gaps/staleness thay vì chỉ lấy một sample.
- Dùng Targets API để biết target có đang Active hay không.
- Không suy từ một ảnh Grafana “No data” rằng scrape chắc chắn DOWN.

## 3. Bước điều tra nhanh: Targets UI, API và PromQL

### 3.1. Mở Targets UI và ghi bằng chứng

Trong một Prometheus được phép truy cập, vào **Status → Targets** (vị trí menu thay đổi theo phiên bản UI). Với mỗi target nghi vấn, ghi:

```text
Job / scrape pool:
Target labels (job, instance, cluster, namespace, service):
Scrape URL:
State / health:
Last scrape time:
Last scrape duration:
Last error:
Configured scrape interval / timeout:
```

**Ưu tiên `scrapeUrl` thực tế**, không tự tạo URL từ tên ServiceMonitor hay phỏng đoán exporter dùng cổng nào.

### 3.2. HTTP API lấy toàn bộ Active Targets

```http
GET /api/v1/targets?state=active
```

Ví dụ **read-only trên localhost lab**:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] |
      {scrapePool, labels, discoveredLabels, scrapeUrl,
       health, lastError, lastScrape, lastScrapeDuration,
       scrapeInterval, scrapeTimeout}'
```

Kết quả mô phỏng:

```json
{
  "scrapePool": "checkout-api",
  "labels": {
    "job": "checkout-api",
    "instance": "10.42.7.21:8080"
  },
  "scrapeUrl": "http://10.42.7.21:8080/metrics",
  "health": "down",
  "lastError": "server returned HTTP status 404 Not Found",
  "lastScrapeDuration": 0.043,
  "scrapeInterval": "30s",
  "scrapeTimeout": "10s"
}
```

Đây là fixture, không phải API response đã quan sát. Các thông báo `lastError` cụ thể thay đổi theo Go runtime/Prometheus version, TLS library và exporter.

### 3.3. Các trường quan trọng và cách diễn giải

| Field | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `activeTargets` | Targets Prometheus dự định scrape | Target DOWN có thể nằm ở đây |
| `droppedTargets` | Targets bị target relabeling drop, trong phạm vi được giữ | Target ở đây **không** phải Active DOWN |
| `discoveredLabels` | Metadata trước relabeling | Tìm `__address__`/Kubernetes meta labels nguồn |
| `labels` | Label set sau relabeling | Hiểu `job/instance` thực dùng trong PromQL |
| `scrapeUrl` | URL Prometheus thực gửi HTTP request | Xác minh scheme, host:port, path và params |
| `lastError` | Lỗi lần scrape cuối | Định hướng DNS/TCP/TLS/auth/404/timeout/parse |
| `lastScrape` | Thời điểm lần scrape gần nhất | Đối chiếu timeline sự cố/deploy |
| `lastScrapeDuration` | Thời gian lần scrape gần nhất | So gần `scrapeTimeout` hay không |
| `scrapeInterval`/`scrapeTimeout` | Chu kỳ và deadline hiệu lực | Đừng dựa vào giá trị global nếu job override |

`discoveredLabels` có thể chứa metadata hạ tầng và các label nội bộ; không dán toàn bộ API response (đặc biệt URLs chứa query parameters) vào ticket công khai.

### 3.4. Lọc theo scrape pool và trạng thái

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active&scrapePool=checkout-api' \
  | jq '.data.activeTargets[] |
      {scrapeUrl, health, lastError}'
```

Nếu trả `activeTargets: []`, **đừng lập tức thử tăng `scrape_timeout`**. Cần xác nhận tên `scrapePool`/job được sinh ra, selectors và discovery, hoặc target bị drop.

### 3.5. Tìm targets bị drop

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=dropped' \
  | jq '.data.droppedTargets[] |
      {scrapePool, discoveredLabels}'
```

Các dropped targets có thể bị giới hạn bởi `keep_dropped_targets`, nên list rỗng **không chứng minh** không có target từng bị drop. Xem config relabeling và actual discovery nếu thiếu bằng chứng.

### 3.6. Query quan sát scrape state

```promql
up{job="checkout-api"}
```

```promql
up{job="checkout-api"} == 0
```

```promql
scrape_duration_seconds{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Các `scrape_*` này do Prometheus tạo về lần scrape, không phải business metrics từ exporter. Trên một số lỗi/phiên bản, cách chúng được ghi ở lần scrape fail khác nhau; luôn phối hợp với `lastError` và logs.

### 3.7. Một số câu hỏi chẩn đoán nhanh

1. **Có Active target không?** Nếu không, đi đến discovery/relabel/Operator (mục 13).
2. **`scrapeUrl` đúng không?** Nếu sai path/scheme/host/port, đi mục 6–8.
3. **`lastError` nói gì?** Phân nhóm trước khi gửi request thử.
4. **Lỗi xảy ra trên tất cả replicas hay chỉ một Pod/zone/node?** Xem network/DNS/NetworkPolicy và instance identity.
5. **Sự cố bắt đầu sau deploy nào?** So cấu hình, cert/Secret rotation, ingress/Service/Pod labels, exporter version.
6. **Prometheus gần memory/CPU/disk limit không?** Có thể timeout do tải thay vì network thực sự hỏng.

## 4. Đọc `lastError` như một bảng định tuyến điều tra

Các chuỗi dưới đây là **mẫu thông báo điển hình**, không phải ABI/contract bất biến:

| Nhóm | `lastError` hoặc dấu hiệu thường gặp | Hướng kiểm tra ưu tiên |
| --- | --- | --- |
| DNS | `lookup checkout...: no such host` | DNS record/Service name/ns, resolver từ Prometheus Pod |
| DNS timeout | `lookup ... i/o timeout` | CoreDNS, network policy DNS UDP/TCP 53, resolver |
| TCP refused | `dial tcp ...: connect: connection refused` | App/exporter chưa listen, sai port, Pod readiness/Endpoints |
| TCP timeout | `dial tcp ...: i/o timeout` | Firewall/CNI/NetworkPolicy/routing, blackholed host |
| No route | `network is unreachable` / `no route to host` | IP family, route/overlay/CNI/node |
| TLS CA | `x509: certificate signed by unknown authority` | CA bundle và `tls_config.ca_file`, cert chain |
| TLS hostname | `x509: certificate is valid for X, not Y` | SAN/SNI, DNS name, `server_name` có chủ đích |
| TLS version/protocol | `http: server gave HTTP response to HTTPS client` | `scheme: https` tới cổng HTTP |
| Auth 401 | `server returned HTTP status 401 Unauthorized` | Credential thiếu/sai/expired, auth scheme |
| Auth 403 | `server returned HTTP status 403 Forbidden` | Quyền truy cập/allowlist/mTLS/policy |
| Path 404 | `server returned HTTP status 404 Not Found` | `metrics_path`, actuator/prometheus, ingress rewrite |
| HTTP 301/302 | Redirect chain, login page, `too many redirects` | Proxy/SSO, scheme/host/path, `follow_redirects` |
| HTTP 5xx | `server returned HTTP status 503 Service Unavailable` | Exporter/app/proxy unhealthy, overloaded |
| Deadline | `context deadline exceeded` | `scrape_timeout`, exporter latency, DNS/TLS/network |
| Read timeout | `Client.Timeout exceeded while awaiting headers` | Server chậm trước first byte, proxy |
| Parse error | `text format parsing error` / unexpected token | Body không phải Prometheus exposition/OpenMetrics |
| Sample limit | `sample limit exceeded` | Cardinality tăng, `sample_limit` |
| Body/label limit | Response/label limit errors | `body_size_limit`, `label_limit`, lengths |

Một lỗi `context deadline exceeded` **không đủ để kết luận nguyên nhân là scrape_timeout đặt quá thấp**; nó có thể là DNS bị nghẽn, TCP SYN mất, TLS handshake kéo dài, proxy chờ upstream hoặc exporter CPU bão hòa. Phân rã theo tầng để sửa đúng chỗ.

### 4.1. Không suy từ HTTP status đơn lẻ

- HTTP `401`: thường chưa xác thực thành công.
- HTTP `403`: đã nhận request nhưng bị từ chối theo policy/quyền; đôi khi proxy trả 403 trước khi xác thực.
- HTTP `404`: URL tới đúng một HTTP server nhưng route không tồn tại; vẫn cần xác minh **server có phải exporter mong muốn** không.
- HTTP `200`: server trả OK, **chưa chứng minh body là metrics hợp lệ**.
- TCP `connection refused`: kết nối đến địa chỉ/port bị từ chối; không tương đương DNS fail.

### 4.2. Tách triệu chứng và nguyên nhân gốc

Ví dụ:

```text
Symptom: up=0
LastError: context deadline exceeded
Immediate stage: request did not finish within 10s
Possible causes:
  - DNS resolution took 8s
  - TCP connection retries
  - TLS handshake blocked
  - exporter generating 50MB of metrics
  - reverse proxy overloaded
Corrective action: locate slow phase first, then fix
```

Một runbook tốt không dừng ở “tăng timeout lên 30 giây” khi chưa biết tại sao request bị chậm.

## 5. Điểm quan sát quan trọng: thử từ nơi Prometheus thật sự chạy

### 5.1. Vì sao `curl` trên laptop thành công chưa đủ?

Giả sử:

```text
Developer laptop → https://checkout.example.org/metrics → 200
Prometheus Pod   → http://10.42.7.21:8080/metrics   → timeout
```

Hai đường đi có thể khác **DNS, địa chỉ đích, giao thức, proxy, TLS trust store, network routes, ServiceAccount và credentials**. Kết quả laptop chứng minh endpoint có thể truy cập *từ laptop*, không chứng minh Prometheus Pod có cùng điều kiện.

Ngược lại, nếu laptop fail vì endpoint private, không suy Prometheus cũng fail. Luôn ghi:

```text
Source network namespace:
Source Pod/node and namespace:
Destination IP or DNS name:
Scheme/port/path:
Proxy and Service Mesh sidecars:
Authentication and trust configuration:
Test timestamp:
Result and time breakdown:
```

### 5.2. Thử read-only từ môi trường tương đương

Khi Prometheus chạy trên Kubernetes, cách kiểm tra hiệu quả nhất là một trong những lựa chọn **đã được phê duyệt**:

1. Dùng công cụ sẵn có trong container Prometheus/sidecar và quyền exec phù hợp.
2. Dùng diagnostic container đã được tổ chức cho phép, chia sẻ network namespace/cùng Pod để sát đường đi thực tế.
3. Dùng Pod lab có cùng namespace/network labels/service mesh policy, biết rõ **không chắc có cùng egress ACL** nếu labels/ServiceAccount khác.
4. Đọc logs/Targets API và nhờ network owner chạy kiểm tra từ đúng vantage point nếu không có quyền exec.

Không tự tạo privileged Pod, `hostNetwork` container hoặc bypass Kubernetes NetworkPolicy chỉ để “chứng minh endpoint sống”. Nếu image Prometheus tối giản không có shell/curl, đó không phải lỗi; dùng phương pháp chẩn đoán khác với quyền tối thiểu.

### 5.3. Test GET đúng phương thức và đường dẫn

Trên một terminal debug **được phép**, với URL từ `scrapeUrl`:

```bash
curl -sS \
  --connect-timeout 3 \
  --max-time 10 \
  -o /dev/null \
  -w 'HTTP=%{http_code} DNS=%{time_namelookup} TCP=%{time_connect} TLS=%{time_appconnect} TTFB=%{time_starttransfer} TOTAL=%{time_total}\n' \
  'http://checkout-api-metrics.shop.svc.cluster.local:8080/metrics'
```

Phân tích:

- `time_namelookup`: thời gian đến khi phân giải hostname.
- `time_connect`: thời gian tính từ bắt đầu request tới TCP connect.
- `time_appconnect`: thời gian tới hoàn tất TLS handshake (thường 0 cho HTTP).
- `time_starttransfer` (TTFB): thời gian tới byte đầu response.
- `time_total`: tổng thời gian.

Các trường time của `curl` đa số là **mốc cộng dồn từ đầu request**, không phải các khoảng độc lập để cộng lại. Nếu muốn thời gian riêng cho phase, lấy hiệu thích hợp và chú ý redirects/proxies/connection reuse.

**Tại sao không dùng `curl -I`?** `-I` gửi HEAD; exporter có thể chỉ hỗ trợ GET. Prometheus thực hiện GET, nên dùng GET rồi discard body để giữ phép thử gần thực tế.

### 5.4. HTTP 200 vẫn cần xem một phần body

Nếu request GET trả 200 nhưng `lastError` báo parsing error, quan sát response nhỏ và headers:

```bash
curl -sS \
  --connect-timeout 3 \
  --max-time 10 \
  -D - \
  'http://checkout-api-metrics.shop.svc.cluster.local:8080/metrics' \
  | head -n 25
```

**Cẩn trọng:** `head` có thể đóng pipe sớm khiến `curl` báo “Failure writing output”; điều đó không có nghĩa exporter fail. Hơn nữa output metrics có thể chứa labels nhạy cảm. Chỉ chạy trên lab, không gửi body tới log/ticket public; với production có thể dùng một công cụ redaction và giới hạn thu thập. Không dùng kết quả `head` làm bài test đầy đủ của exposition.

### 5.5. Đặt giới hạn thời gian rõ ràng cho phép thử

Không tạo hàng trăm requests liên tiếp tới exporter vốn đang chậm. Một phép thử GET có `--max-time`, có owner và ghi mốc thời gian thường đủ để xác định ban đầu. Nếu cần thử tải/benchmark, phải làm riêng trên staging và theo capacity policy.

## 6. Đường mạng: DNS, TCP, firewall, NetworkPolicy và service mesh

### 6.1. Chuỗi nối mạng căn bản

```mermaid
flowchart LR
    P["Prometheus process / Pod"] --> DNS["DNS resolve<br/>Service name"]
    DNS --> ROUTE["Routing / CNI / firewall<br/>NetworkPolicy"]
    ROUTE --> TCP["TCP connect<br/>destination:port"]
    TCP --> TLS["TLS handshake nếu https"]
    TLS --> HTTP["HTTP GET metrics path"]
    HTTP --> BODY["Metrics exposition"]
```

Một lỗi ở tầng trước sẽ khiến tầng sau **chưa được kiểm thử**. Ví dụ DNS fail thì không biết endpoint có thể trả 401 hay không; TCP refused thì chưa biết path `/metrics` có đúng không.

### 6.2. DNS: “no such host” khác “timeout”

Ví dụ:

```text
lookup checkout-api-metrics.shop.svc.cluster.local: no such host
```

Khả năng:

- Sai tên Kubernetes Service/namespace/cluster domain.
- Service bị xóa hoặc rename.
- Target relabeling thay `__address__` thành hostname sai.
- Headless Service/Endpoint DNS behavior khác dự kiến.
- DNS search suffix hoặc `ndots` làm truy vấn khác khi dùng tên ngắn.

Trong môi trường Linux debug có quyền:

```bash
getent ahosts checkout-api-metrics.shop.svc.cluster.local
```

hoặc khi có công cụ:

```bash
nslookup checkout-api-metrics.shop.svc.cluster.local
```

Không dùng kết quả DNS từ workstation để kết luận chính xác DNS của Prometheus Pod.

Nếu lỗi `i/o timeout` khi lookup:

- Kiểm tra CoreDNS Service/Pods và logs qua owner.
- Kiểm tra egress DNS (UDP/TCP port 53), network policies, resolver config.
- Kiểm tra node/CNI packet loss và DNS cache overload.
- So xem chỉ một Prometheus Pod/node bị ảnh hưởng hay toàn cluster.

### 6.3. TCP refused: đúng hostname chưa chắc đúng port

Lỗi:

```text
dial tcp 10.42.7.21:8080: connect: connection refused
```

Gợi ý:

- Exporter chỉ listen `127.0.0.1:8080` trong container, không listen trên Pod IP.
- Port thật là `9090`, `9100`, `9404` hoặc port khác.
- Service `targetPort` trỏ sai container port.
- Process vừa restart/chưa ready hoặc TCP listener đã đóng.
- Prometheus đang scrape một IP stale do Pod terminate.

Phải so **Pod container args/env/listener**, Kubernetes Service port→targetPort và actual Endpoints/EndpointSlice. Không mở port rộng ra public internet để sửa một internal scrape.

### 6.4. TCP timeout: đường đi bị chặn hoặc mất packet

Lỗi:

```text
dial tcp 10.42.7.21:8080: i/o timeout
```

Khả năng:

- Kubernetes NetworkPolicy ingress của exporter không cho Prometheus Pod.
- Prometheus namespace egress policy chặn kết nối.
- Firewall/nodes/CNI/overlay route lỗi.
- Traffic đi sai IP family (IPv4/IPv6), NAT hoặc DNS split-horizon.
- Service mesh outbound policy yêu cầu mTLS/ServiceEntry.
- Target IP/Pod đã terminate và route cache chưa cập nhật.

Một kết nối bị **refused** thường báo lỗi nhanh từ TCP stack, còn **timeout** thường biểu hiện thiếu response từ nhiều giai đoạn; nhưng proxy/service mesh có thể thay đổi dấu hiệu. Không khẳng định loại lỗi chỉ dựa trên một string.

### 6.5. Kubernetes NetworkPolicy phải xét cả hai phía

Một policy có thể giới hạn:

1. **Egress** từ Prometheus Pod tới exporter.
2. **Ingress** vào exporter Pod từ Prometheus.

Ví dụ **minh họa ingress** chỉ cho Prometheus có label `app=prometheus` trong namespace được gắn `name=monitoring`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-prometheus-metrics
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: monitoring
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 8080
```

Chú ý:

- `namespaceSelector` và `podSelector` nằm **trong cùng một mục `from:`** mang nghĩa **AND** (Pod match trong namespace match); tách thành hai mục riêng sẽ có nghĩa OR rộng hơn.
- Label `name=monitoring` phải **thật sự có trên namespace**; nhiều clusters dùng `kubernetes.io/metadata.name=monitoring`.
- Policy trên không tự cho phép egress nếu Prometheus Pod cũng chịu một egress-isolating policy; cần rule egress tương ứng theo platform policy.
- CNI phải hỗ trợ NetworkPolicy; security groups, meshes và firewalls khác vẫn có thể chặn.
- Đây là **manifest để giải thích**, không được apply lên cluster ngoài scope.

### 6.6. Service mesh và mTLS có thể khiến TCP OK nhưng HTTP fail

Với Istio/Linkerd hoặc mesh khác, hãy kiểm tra:

- Prometheus Pod có sidecar không?
- Exporter Pod inbound có bắt buộc STRICT mTLS không?
- Prometheus có hỗ trợ đường metrics plaintext exception/sidecar rewrite được Operator xử lý không?
- PeerAuthentication/AuthorizationPolicy/ServiceEntry/sidecar interception có match không?
- Proxy trả 403/503 hay reset TCP do chính sách?

**Không giảm toàn bộ mesh sang PERMISSIVE** để sửa một metrics endpoint. Chọn mTLS client cert hoặc metrics-specific policy được phê duyệt, và test bằng network identity tương đương Prometheus.

### 6.7. DNS và TCP cần cùng thời điểm

Một exporter scale/restart liên tục có thể gây lỗi chập chờn:

```text
11:01 target 10.42.7.21:8080 DOWN / connection refused
11:02 old Pod terminated, new Pod 10.42.8.14 Ready
11:03 Service EndpointSlice updated
11:04 scrape new target UP
```

Đối chiếu `lastScrape`, Pod conditions, Endpoints/EndpointSlice updates và deployment rollout timestamps. Một lần query DNS thành công lúc 11:05 không chứng minh đường mạng không hỏng lúc 11:01.

## 7. Sai địa chỉ/port do discovery và target relabeling

### 7.1. Prometheus scrape theo target cuối cùng sau relabeling

Một target trong service discovery có thể có:

```text
__address__      = 10.42.7.21:8080
__scheme__       = http
__metrics_path__ = /metrics
```

Target relabeling có thể thay các nhãn đặc biệt này:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_ip]
    target_label: __address__
    replacement: '$1:9090'
```

Nếu cổng exporter thực là 8080, rule này làm Prometheus scrape 9090 → TCP refused/timeout. **Đừng chỉ nhìn ServiceMonitor port**; hãy xem **`scrapeUrl` sau relabeling**.

### 7.2. Mỗi internal label có vai trò riêng

| Nhãn nội bộ | Tác dụng trong scrape request | Lỗi khi gán sai |
| --- | --- | --- |
| `__address__` | Host:port target | Scrape sai instance/port, TCP lỗi |
| `__scheme__` | HTTP hay HTTPS | TLS/plaintext mismatch |
| `__metrics_path__` | Đường dẫn URL | 404, redirect/login |
| `__param_<name>` | Query parameter | Blackbox/Exporter probe sai target/module |
| `job` | Identity của scrape job | Query/filter/alert sai nếu bị đổi |
| `instance` | Identity target trong output | Mất khả năng khớp target nếu đổi không kiểm soát |

Các nhãn bắt đầu bằng `__` phần lớn là nhãn xử lý nội bộ, bị loại khỏi sample labels cuối sau target relabeling. Dùng `discoveredLabels` và `scrapeUrl` để hiểu quá trình biến đổi.

### 7.3. Phân biệt `relabel_configs` và `metric_relabel_configs`

- `relabel_configs` tác động **target trước khi scrape**, có thể tạo URL sai hoặc loại target.
- `metric_relabel_configs` tác động **samples sau khi tải và parse**, không sửa URL/path/port của lần scrape.

Một target có lỗi 404 không thể được “chữa” bằng `metric_relabel_configs`. Ngược lại, nếu target `up=1` nhưng business metric bị drop qua metric relabeling, đó không phải lỗi HTTP reachability.

### 7.4. Kiểm tra job labels thực trong PromQL

Một ServiceMonitor có tên `checkout-api` không bảo đảm nhãn metric `job="checkout-api"`. Operator/label relabeling/honorLabels có thể đặt khác.

```promql
up{namespace="shop"}
```

hoặc xem Target API `labels.job`/`labels.instance`. Không viết:

```promql
up{job="checkout-api"} == 0
```

rồi kết luận “không có target DOWN” nếu nhãn job thực là `shop/checkout-api` hoặc tên scrape pool do Operator sinh.

### 7.5. Target không có mặt không phải target DOWN

Với `action: drop` hoặc `keep` regex không match:

```yaml
relabel_configs:
  - source_labels: [namespace]
    regex: monitoring
    action: keep
```

Một target `namespace=shop` có thể bị loại **trước khi HTTP request**. Nó sẽ không tạo `up=0` của target Active mới. Hãy xác minh nhãn đầu vào và expression regex; một label `namespace` không tồn tại có thể trở thành chuỗi rỗng trong relabeling.

## 8. Sai `metrics_path`, HTTP status, redirects và proxy

### 8.1. Một endpoint metrics không mặc định ở `/metrics`

Nhiều exporter Prometheus sử dụng `/metrics`, nhưng ứng dụng Spring Boot Actuator/Micrometer có thể dùng:

```text
/actuator/prometheus
```

Tùy cấu hình Spring Boot, management server port, base path và actuator exposure, endpoint có thể khác. Nếu Prometheus GET `/metrics` nhưng endpoint thật ở `/actuator/prometheus`, kết quả phổ biến là HTTP **404**, hoặc một response HTML của proxy.

Job config thích hợp:

```yaml
scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - checkout-api-metrics.shop.svc.cluster.local:8080
```

Khi Prometheus scrape **Pod IP** từ ServiceMonitor, địa chỉ và port có thể khác Service DNS minh họa trên; nguyên tắc vẫn là **path sau relabeling phải khớp actual exporter endpoint**.

### 8.2. HTTP 404 không tự chứng minh exporter thiếu route

Với một scrape URL:

```text
https://edge.example.org/metrics
```

nguyên nhân 404 còn có:

- Ingress rewrite từ `/metrics` sang `/`.
- Reverse proxy virtual host không match `Host`.
- Metrics nằm trên management port chứ không phải app port.
- Sidecar routing tới container khác trong cùng Pod.
- Path có prefix `/checkout/metrics` mà scrape URL thiếu.
- Proxy trả trang 404 riêng, dù backend exporter hoạt động.

Luôn đối chiếu **HTTP route chain**, không chỉ sửa một string trên ServiceMonitor.

### 8.3. Test GET với headers/status và không dump toàn bộ dữ liệu

```bash
curl -sS \
  --connect-timeout 3 \
  --max-time 10 \
  -o /dev/null \
  -w '%{http_code} %{content_type} %{redirect_url}\n' \
  'http://checkout-api-metrics.shop.svc.cluster.local:8080/actuator/prometheus'
```

Đặt từ vị trí network tương đương Prometheus. `curl` có thể dùng HTTP/2 hoặc negotiation khác theo flags; để tái lập scrape, xem actual Content-Type và `Accept` headers, và đừng suy 200 từ HEAD thay GET.

### 8.4. Redirect có thể che giấu lỗi authentication/path

Prometheus HTTP scrape config hiện hành có:

```yaml
follow_redirects: true
```

mặc định cho phép follow redirects. Một exporter không có session có thể trả:

```text
GET /metrics       → 302 Location: /login
GET /login         → 200 text/html
Prometheus scrape  → fail do body không phải metrics
```

Nếu dùng `curl -L`, request có thể theo redirect và trả cuối 200. Điều đó **không chứng minh** exporter xuất metrics. Phải xem final URL, Content-Type và body format, và chính sách redirects/auth của scrape.

### 8.5. Scheme mismatch

Ví dụ:

```text
scheme: https → port thực chỉ phục vụ HTTP
lastError: http: server gave HTTP response to HTTPS client
```

hoặc:

```text
scheme: http → server yêu cầu TLS
lastError: unexpected EOF / connection reset / malformed HTTP response
```

Đối chiếu TLS termination ở **Ingress, Envoy/sidecar, Service, Pod**, tránh suy scheme từ public URL của ứng dụng. Scrape nội bộ có thể dùng plaintext nếu được phép và có network controls; nếu policy yêu cầu TLS, phải cấu hình đúng CA/cert.

### 8.6. Proxy có thể khiến traffic đi đường không ngờ

Prometheus scrape HTTP config có các lựa chọn như:

```yaml
proxy_url: http://proxy.internal.example.org:3128
```

hoặc `proxy_from_environment`/`no_proxy` theo phiên bản. Một proxy sai hoặc không cho private cluster domains có thể trả 403/502, chuyển hướng tới login hoặc làm timeout.

Kiểm tra:

- Prometheus **có thực sự dùng proxy** cho target này không?
- `HTTP_PROXY/HTTPS_PROXY/NO_PROXY` được process đọc và áp dụng chưa?
- DNS resolution do proxy hay client thực hiện?
- Proxy auth/CONNECT/tunneling có match scheme?
- Có được phép cho request tới private targets đi qua proxy không?

Đừng thêm proxy credentials vào query parameters hoặc log; dùng secret/config files theo chính sách.

## 9. HTTP 401/403: xác thực đúng cho Prometheus scrape

### 9.1. Phân biệt `401 Unauthorized` và `403 Forbidden`

Một target có thể trả:

```text
GET /actuator/prometheus HTTP/1.1
Host: checkout-api-metrics.shop.svc.cluster.local
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="metrics"
```

Ý nghĩa điển hình: endpoint yêu cầu credentials mà request scrape chưa cung cấp, không đúng scheme hoặc token hết hạn.

Nếu trả `403 Forbidden`, có thể:

- Tài khoản/token được nhận nhưng không được cấp quyền đọc metrics.
- Proxy/API gateway áp ACL/allowlist theo IP, service identity hoặc namespace.
- Mesh authorization policy từ chối principal (vẫn có thể là mTLS-related).
- Quyền mTLS client cert được xác minh nhưng client không có role thích hợp.
- Application policy cấm metrics endpoint cho Prometheus.

**Không suy tuyệt đối:** một số gateways trả 403 ngay cả khi chưa được xác thực, hoặc trả 404 để che route. Xem gateway/sidecar logs và policy thực tại nơi trả response.

### 9.2. Basic Auth: ưu tiên file bí mật thay vì plaintext

Ví dụ Prometheus scrape job:

```yaml
scrape_configs:
  - job_name: checkout-secure
    scheme: https
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-api-metrics.shop.svc.cluster.local:8443
    basic_auth:
      username: prometheus-reader
      password_file: /etc/prometheus/secrets/checkout/password
    tls_config:
      ca_file: /etc/prometheus/certs/shop-ca.crt
```

Ở đây:

- `username` là principal kỹ thuật chỉ đọc metrics.
- `password_file` là **đường dẫn bên trong filesystem của Prometheus process/Pod**, không phải file ở workstation.
- File secret phải tồn tại, Prometheus có quyền đọc, dữ liệu đúng và được rotate theo policy.
- HTTPS bảo vệ credentials khi truyền.
- Cấu hình trên mang tính **minh họa** và không có file secrets thật được tạo trong bài.

Không hard-code mật khẩu trong Git hoặc đưa `password` trực tiếp vào một code snippet được copy vào production.

### 9.3. Bearer token qua `authorization`

Với metrics endpoint yêu cầu:

```http
Authorization: Bearer <token>
```

Prometheus config hiện hành:

```yaml
scrape_configs:
  - job_name: checkout-bearer
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api-metrics.shop.svc.cluster.local:8443
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/checkout/token
    tls_config:
      ca_file: /etc/prometheus/certs/shop-ca.crt
```

Đừng nhầm token của **Prometheus scrape client** với token truy cập Prometheus HTTP API do Grafana dùng, và không dùng một token có quyền admin chỉ để GET `/metrics`. Các trường `basic_auth`, `authorization` và `oauth2` có các ràng buộc mutual exclusion theo schema; chọn **đúng một phương thức theo endpoint**.

### 9.4. Token expired hoặc rotate nhưng Pod chưa dùng token mới

Triệu chứng:

```text
Trước 10:00: up=1
10:00 Secret rotated
10:01: up=0, HTTP 401
```

Điều tra:

1. Secret được rotate ở **namespace đúng** và key đúng chưa?
2. Prometheus Pod có mount phiên bản secret mới không?
3. Config dùng `credentials_file` hay token inline được render bởi Operator?
4. Quyền filesystem/ServiceAccount có cho process đọc file không?
5. Token audience/issuer/expiry có phù hợp endpoint và clock skew không?
6. Exporter/gateway có cache token cũ hoặc thay policy không?

**Không** dán token hoặc decode Secret rồi đưa vào ticket. Có thể nhờ secret owner đối chiếu metadata/version/hash theo quy trình; khi cần test authenticated GET, dùng credential file của môi trường được phép và tránh in header ra stdout.

### 9.5. OAuth2 là một đường riêng

Ví dụ ý tưởng Prometheus scrape HTTP config:

```yaml
oauth2:
  client_id: prometheus-metrics-client
  client_secret_file: /etc/prometheus/secrets/oauth/client-secret
  token_url: https://identity.example.invalid/oauth/token
  scopes:
    - metrics.read
```

Nếu endpoint dùng OAuth2, Prometheus phải lấy được token từ token endpoint **và** gửi token tới exporter. Lỗi có thể nằm ở DNS/TLS/auth tới token endpoint, khác với đường tới metrics target. Phải xem logs/config của client tương ứng và không thử tự động brute-force credentials.

Một hệ thống production tốt thường cấp **machine identity có quyền tối thiểu**, rotation có quan sát và không dùng session cookie của người dùng trong scrape.

### 9.6. Auth proxy có thể trả HTML login thay vì 401

Một request:

```text
GET /metrics       → 302 /login
GET /login         → 200 text/html
Prometheus parser  → unexpected "<html>"
```

Đây là **lỗi auth/routing**, dù response cuối là HTTP 200. Cần kiểm tra final URL/Content-Type và cấu hình machine-to-machine auth cho exporter. Không cố biến HTML thành Prometheus metrics bằng parser workaround.

### 9.7. ServiceMonitor cần tham chiếu Secret đúng nơi

Trong Prometheus Operator, khi một `ServiceMonitor` ở namespace `shop` tham chiếu:

```yaml
spec:
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      scheme: https
      authorization:
        type: Bearer
        credentials:
          name: checkout-metrics-token
          key: token
```

đây là **snippet**, không phải manifest đầy đủ. Secret reference thường thuộc **namespace chứa ServiceMonitor**, theo contract của Operator; Prometheus controller phải được phép đọc/mount/sử dụng Secret theo cơ chế của phiên bản đang vận hành.

Sai namespace/key/labels hoặc quyền truy cập Secret có thể khiến Operator không generate đúng scrape config hay target trả 401. Xem Operator events/logs và generated config, không đoán chỉ từ manifest. Các field `bearerTokenSecret` cũ có thể tồn tại nhưng cần rà soát deprecation/version; ưu tiên `authorization` khi bản Operator hỗ trợ.

### 9.8. Bảng xử lý khi gặp auth status

| Dấu hiệu | Kiểm tra | Sửa có kiểm soát |
| --- | --- | --- |
| 401 sau đổi exporter version | Auth scheme mới? | Cập nhật credentials đúng policy và test staging |
| 401 sau Secret rotation | Pod mount/token expiry | Sửa Secret sync/volume/reader permissions |
| 403 chỉ một namespace | Network/mesh principal/ACL | Cấp quyền đúng Prometheus identity |
| 403 từ API gateway | Host/path/IP allowlist | Cập nhật allowlist/route theo change review |
| 302 /login → 200 HTML | SSO interactive auth trước metrics | Cấp machine-to-machine scrape path có bảo vệ |
| 401 trên `/metrics` nhưng 200 trên `/health` | Auth policy khác path | Không dựa vào health thay scrape |

## 10. HTTPS/TLS: CA, tên máy, SNI và mTLS

### 10.1. TLS handshake là một bước trước HTTP metrics

```mermaid
flowchart TD
    TCP["TCP connect thành công"] --> HS["TLS handshake"]
    HS --> TRUST{"Certificate trusted<br/>và SAN match hostname?"}
    TRUST -->|Không| ERR["Scrape fail: x509 / TLS error"]
    TRUST -->|Có| AUTH{"Client cert / auth policy?"}
    AUTH -->|Từ chối| DENY["TLS alert, reset,<br/>HTTP 401/403 tùy layer"]
    AUTH -->|Cho phép| GET["GET /metrics hoặc /actuator/prometheus"]
    GET --> BODY["Parse metrics exposition"]
```

Prometheus không nên chấp nhận một chứng chỉ bất kỳ chỉ vì target nội bộ. TLS giúp bảo vệ metrics và credentials, nhất là môi trường nhiều namespaces/tenants.

### 10.2. Self-signed/CA nội bộ

Lỗi:

```text
x509: certificate signed by unknown authority
```

Giải pháp là cấu hình **CA đúng** hoặc CA chain do tổ chức phát hành:

```yaml
scrape_configs:
  - job_name: checkout-https
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api-metrics.shop.svc.cluster.local:8443
    tls_config:
      ca_file: /etc/prometheus/certs/shop-ca.crt
```

Trước khi sửa, xác định CA root/intermediate và chain thực của exporter. Nếu CA rotation, check thời gian hiệu lực của cert, trust store và secret mounts của Prometheus Pod.

**Không dùng `insecure_skip_verify: true` như giải pháp production**: nó làm yếu xác thực server, che giấu MITM/SAN/CA issues và có thể vi phạm policy. Nếu dùng tạm trong sandbox để **khoanh vùng** vấn đề, phải có quyền, ghi nhận rủi ro và khôi phục verify đầy đủ trước nghiệm thu.

### 10.3. Hostname verification và SNI

Lỗi:

```text
x509: certificate is valid for checkout-api.shop.svc.cluster.local,
not 10.42.7.21
```

Prometheus đang scrape **Pod IP**, nhưng certificate chỉ có SAN DNS name. Có hai hướng được quản trị:

- Cấp cert đúng cho identity thực mà Prometheus kết nối/verify, ví dụ DNS target hợp lệ.
- Khi thật sự cần scrape IP nhưng cert định danh bằng DNS, cấu hình `tls_config.server_name` phù hợp **và xác minh routing/SNI**.

Ví dụ:

```yaml
tls_config:
  ca_file: /etc/prometheus/certs/shop-ca.crt
  server_name: checkout-api.shop.svc.cluster.local
```

`server_name` có tác dụng với TLS server name/SNI và hostname verification; nó **không tự đổi TCP destination IP, HTTP Host header, Service routing hay quyền cấp chứng chỉ**. Không dùng server_name tùy tiện để ép verify một cert của **server khác**.

### 10.4. Chứng chỉ hết hạn/chưa có hiệu lực

Khả năng:

- Leaf cert expired.
- Cert `Not Before` chưa đến do đồng hồ/node skew.
- Intermediate CA thiếu hoặc expired.
- Cert rotation đã xong ở Secret nhưng Pod chưa mount/reload.
- Prometheus reconnect tới một backend replica dùng cert cũ.

Một cluster có nhiều replicas có thể scrape UP/DOWN xen kẽ theo backend vì **cert bundle không đồng bộ**, hoặc lỗi chỉ xảy ra với một hostname/SNI. So mốc thời gian và backend identity.

### 10.5. Mutual TLS: Prometheus cũng cần chứng chỉ client

Nếu exporter bắt buộc mTLS, Prometheus phải cung cấp cert/key client được CA của exporter tin cậy:

```yaml
scrape_configs:
  - job_name: checkout-mtls
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api-metrics.shop.svc.cluster.local:8443
    tls_config:
      ca_file: /etc/prometheus/certs/shop-ca.crt
      cert_file: /etc/prometheus/certs/prometheus-client.crt
      key_file: /etc/prometheus/secrets/prometheus-client.key
      server_name: checkout-api-metrics.shop.svc.cluster.local
```

Cần test:

- Client cert đúng EKU/client identity và chưa hết hạn.
- Private key khớp cert, permissions không quá rộng.
- Exporter/mesh trust client CA và policy cấp quyền metrics.
- Cả hai phía có SNI/protocol/cipher suite hợp lệ.
- Secret rotation không phá symlinks/permission.

Trong Operator, dùng `ServiceMonitor.endpoints[].tlsConfig` với Secret/ConfigMap selectors tương ứng và CRD version hỗ trợ. Đừng nhét private key vào Git config hoặc lệnh `curl -v` dễ lộ.

### 10.6. Test TLS bằng `curl` nhưng giữ nguyên security checks

Trên sandbox được phép và có **CA trust file của lab**:

```bash
curl -sS \
  --cacert /etc/prometheus/certs/shop-ca.crt \
  --connect-timeout 3 \
  --max-time 10 \
  -o /dev/null \
  -w 'HTTP=%{http_code} TLS=%{time_appconnect} TOTAL=%{time_total}\n' \
  'https://checkout-api-metrics.shop.svc.cluster.local:8443/metrics'
```

Nếu cần mTLS, chỉ sử dụng cert/key client trong môi trường debug được cấp quyền; không copy từ Pod sản xuất ra laptop không được phép. Test từ một client không có cert sẽ fail **đúng theo security policy**, không có nghĩa exporter bị hỏng.

### 10.7. Bảng TLS: dấu hiệu và nguyên nhân

| Error/dấu hiệu | Nguyên nhân thường gặp | Hành động |
| --- | --- | --- |
| Unknown authority | Sai/thiếu CA | Cung cấp CA chain đúng |
| Valid for X, not Y | SAN/hostname mismatch | Chọn identity đúng, cấu hình server_name khi cần |
| Certificate expired | Rotation quá hạn | Rotate cert, xác minh mount và revalidation |
| Certificate not yet valid | Clock skew/sai thời gian | Sửa clock/cert issuance; không tắt verify |
| TLS: first record does not look like handshake | Gọi HTTPS đến cổng HTTP | Sửa scheme/port |
| Bad certificate / handshake failure | mTLS client identity/cert/key | Kiểm tra cert/key/CA/policy |
| 403 từ mesh sau TLS OK | Authorization policy | Sửa quyền/identity thay vì TLS bypass |

## 11. `scrape_timeout`: ngưỡng không tự giải thích nguyên nhân chậm

### 11.1. Phân biệt `scrape_interval` và `scrape_timeout`

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
```

- `scrape_interval`: thời gian giữa các lần Prometheus lên lịch scrape target.
- `scrape_timeout`: deadline cho một lần scrape, bao gồm các phần như DNS/connect/TLS/HTTP response/reading body trong phạm vi client.
- `scrape_timeout` phải **≤ scrape_interval hiệu lực**; cấu hình không hợp lệ sẽ bị Prometheus/promtool từ chối.

Job có thể ghi đè:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    scrape_timeout: 8s
    static_configs:
      - targets:
          - checkout-api-metrics.shop.svc.cluster.local:8080
```

Nếu global 30s/10s nhưng job 15s/8s, **target job dùng 15s/8s**, không phải mặc định global.

### 11.2. Một request chậm có nhiều đoạn

```text
Time budget: 10s
DNS resolve:         0.4s
TCP connect:         0.2s
TLS handshake:       1.0s
Wait server headers: 5.6s
Read response body:  4.3s
Total ~11.5s → scrape timeout
```

Các con số là fixture độc lập theo phase (không phải giá trị cộng dồn của `curl -w`). Nếu có proxy/redirect, mỗi đoạn có thể tăng hoặc lặp. Cần đo **phase nào chiếm chi phí** thay vì tăng timeout tức thời.

### 11.3. Dấu hiệu exporter generation quá chậm

Exporter có thể mất nhiều thời gian để:

- Quét filesystem/OS kernel APIs.
- Query database sâu khi xuất metrics (custom exporter query chậm).
- Collect JVM threads/GC/process metrics.
- Enumerate nhiều Pods/containers và phân nhóm labels.
- Gọi bên thứ ba trong exporter handler.
- Render hàng trăm nghìn histogram bucket series.

Kết quả: kết nối TCP nhanh nhưng `time_starttransfer` hoặc `time_total` lớn, exporter CPU cao và timeout xảy ra khi tải cao.

Hướng sửa:

1. Đo từng collector/exporter subcomponent nếu có metrics riêng.
2. Loại metric queries quá chậm hoặc caching có TTL hợp lý.
3. Giảm labels/cardinality/response bytes tại nguồn.
4. Tách exporter collectors có runtime khác nhau hoặc điều chỉnh scrape cadence theo SLO.
5. Bảo đảm resource requests/limits hợp lý.
6. Chỉ tăng timeout nếu workload hợp lệ và vẫn dưới interval.

### 11.4. Body rất lớn không đồng nghĩa chỉ là timeout

```yaml
scrape_configs:
  - job_name: checkout
    body_size_limit: 10MB
    sample_limit: 10000
    static_configs:
      - targets:
          - checkout-api-metrics.shop.svc.cluster.local:8080
```

- `body_size_limit` (có tính experimental theo tài liệu) giới hạn **uncompressed scrape response body**; vượt làm **scrape fail**.
- `sample_limit` giới hạn **samples sau metric relabeling**; vượt làm **toàn bộ scrape fail**.

Khi `lastError` báo giới hạn body/samples, tăng `scrape_timeout` **không giải quyết được**. Cần giảm data tại exporter hoặc điều chỉnh policy có baseline/capacity review.

### 11.5. Timeout do saturation của Prometheus

Nếu nhiều targets fail cùng lúc và Prometheus Pod:

- CPU throttling cao.
- Memory pressure/GC nhiều.
- Disk/WAL I/O cao.
- Quá nhiều scrape targets/mẫu/remote write queues.

thì request scheduling/reading/parsing có thể bị trễ dù exporter vẫn khỏe. Xem metrics self-monitoring Prometheus và container/cgroup limits; không quy mọi timeout cho exporter hoặc network.

### 11.6. Đừng tăng timeout vượt interval

Ví dụ sai:

```yaml
scrape_interval: 15s
scrape_timeout: 30s
```

Đây là config không hợp lệ. Nếu exporter thật cần 20s mà business SLO cho phép dữ liệu mỗi 60s, có thể xem:

```yaml
scrape_interval: 60s
scrape_timeout: 25s
```

nhưng phải review ảnh hưởng tới:

- `rate()/increase()` range windows và số samples.
- Alert evaluation cadence/freshness.
- SLO query time resolution.
- Recording rules dependencies.
- Lookback/staleness.
- Query/load trên exporter.

Con số 60/25 là ví dụ, không phải khuyến nghị cho mọi exporter. Tối ưu exporter vẫn là ưu tiên khi độ trễ vốn bất thường.

### 11.7. Khác biệt scrape timeout và query timeout

| Timeout | Điều gì bị giới hạn? | Cấu hình |
| --- | --- | --- |
| Scrape | HTTP GET + đọc metrics từ target | `scrape_timeout` global/job/monitor endpoint |
| PromQL query | Thực thi query trên TSDB | `--query.timeout` hoặc query-cost limits khi bật |
| Exporter internal | Operation nội bộ để sinh metrics | Config của exporter/SDK |
| Reverse proxy | Read/connect/idle/upstream timeout | Gateway/Ingress/service mesh |
| Client cURL | Phép thử từ diagnostic terminal | `--connect-timeout`, `--max-time` |

Đổi `--query.timeout` không làm Prometheus scrape một exporter chậm lâu hơn. Đổi `scrape_timeout` cũng không tăng thời gian của một PromQL query.

## 12. HTTP 200 nhưng scrape vẫn DOWN: parser, content type và giới hạn dữ liệu

### 12.1. Một response thành công phải chứa metrics hợp lệ

Ví dụ exposition Prometheus text:

```text
# HELP checkout_requests_total Number of requests
# TYPE checkout_requests_total counter
checkout_requests_total{result="ok"} 120
checkout_requests_total{result="error"} 3
```

Nếu endpoint trả:

```html
<html>
  <title>Login</title>
</html>
```

với HTTP 200, Prometheus có thể fail parsing bởi nó không phải Prometheus/OpenMetrics exposition. Kiểm tra Content-Type và nội dung thực; không đánh giá scraper bằng HTTP status đơn lẻ.

### 12.2. Những lỗi thường làm parser reject

- Metrics có tên/label syntax không được server/negotiated format chấp nhận.
- Hai labels cùng tên trong một sample.
- Dòng malformed do exporter crash khi đang stream.
- `# TYPE`/`# HELP` không hợp lệ hoặc các samples trái metadata.
- Mismatched OpenMetrics end marker hoặc Content-Type negotiation.
- Duplicate series/sample trong một lần scrape.
- Payload HTML/JSON/stack trace thay vì exposition.
- Encoding lỗi hoặc ký tự không hợp lệ theo format negotiated.

Prometheus 3.x có hỗ trợ UTF-8 metric/label names nhưng **cách escaping/Content-Type negotiation vẫn quan trọng**. Một tên có dấu chấm không tự là lỗi trên mọi phiên bản; xem actual format, response headers và server version.

### 12.3. Promtool giúp kiểm tra exposition nhưng không thay scraper runtime

Trên một **file fixture lab** có text metrics, hoặc một endpoint đã được phép đọc:

```bash
cat checkout.prom | promtool check metrics
```

Nếu đọc trực tiếp:

```bash
set -o pipefail
curl -fsS --max-time 10 \
  'http://checkout-api-metrics.shop.svc.cluster.local:8080/metrics' \
  | promtool check metrics
```

Lưu ý:

- `set -o pipefail` là cú pháp Bash (không phải PowerShell mặc định); mục đích để lỗi `curl` không bị che bởi lệnh cuối pipe.
- `promtool check metrics` kiểm tra text exposition theo parser/lint của version cài đặt; Prometheus thực còn có content negotiation, sample limits và scrape behavior riêng.
- Đừng gửi toàn bộ output/raw metrics chứa labels nhạy cảm cho bên không được phép.

### 12.4. `metric_relabel_configs` không sửa được HTTP 404

Pipeline logic:

```text
Service discovery
    → target relabeling
    → HTTP GET scrapeUrl
    → HTTP status / TLS / response body
    → parse metrics
    → metric_relabel_configs
    → sample/label limits
    → append TSDB
```

Nếu target trả HTTP 404, chưa có samples để metric relabel. Nếu target `up=1` nhưng metric `checkout_requests_total` bị drop do:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'checkout_.*'
    action: drop
```

thì đây là vấn đề **không có business metric** dù scrape thành công; không phải target DOWN.

### 12.5. Sample/body/label limit gây DOWN không liên quan xác thực

Một exporter thay schema, từ 8.000 thành 50.000 samples:

```yaml
sample_limit: 10000
```

Sau metric relabeling còn 45.000 samples → cả lần scrape có thể bị coi là thất bại. Trang Targets hiển thị DOWN, dù HTTP trả 200 và không có lỗi DNS/TLS/auth/path.

Phải kiểm tra `lastError`, số samples, byte size và sự thay đổi labels; **không tăng mọi limits để qua lỗi** nếu nguyên nhân là request_id hoặc URL thô tạo cardinality.

### 12.6. Empty response có thể là exporter defect

Nếu exporter trả status 200 nhưng body rỗng, nó có thể sinh **0 business samples** mà HTTP scrape vẫn technically successful tùy format/path. Không suy “UP chắc chắn có các metrics Checkout cần”. Kiểm tra:

```promql
up{job="checkout-api"}
```

và riêng:

```promql
checkout_requests_total{job="checkout-api"}
```

cũng như `scrape_samples_scraped`. Cần phân biệt **không có dữ liệu nghiệp vụ** với **scrape fail**.

## 13. Kubernetes và Prometheus Operator: target DOWN hay target chưa được chọn?

Một nguyên nhân rất phổ biến là nhầm lẫn giữa:

1. **Prometheus CR chọn một ServiceMonitor/PodMonitor object**.
2. **ServiceMonitor/PodMonitor chọn Service/Pod**.
3. **Service/Pod ánh xạ tới endpoint IP:port/path**.
4. **Prometheus scrape URL cuối cùng**.

Mỗi tầng có selectors, namespaces và port semantics khác nhau.

### 13.1. Sơ đồ chọn đối tượng

```mermaid
flowchart TD
    P["Prometheus CR<br/>namespace monitoring"] --> S["serviceMonitorSelector<br/>serviceMonitorNamespaceSelector"]
    S --> SM["ServiceMonitor checkout-api<br/>namespace monitoring"]
    SM --> SEL["spec.selector + namespaceSelector"]
    SEL --> SERVICE["Kubernetes Service checkout-metrics<br/>namespace shop"]
    SERVICE --> EP["EndpointSlice / Pods / ports"]
    EP --> T["Scrape target PodIP:port<br/>metrics path / scheme"]
    T --> HTTP["Network + TLS + auth + HTTP"]
    HTTP --> TSDB["Prometheus up and exporter metrics"]
```

Nếu tầng chọn đối tượng thất bại, target có thể **không được tạo**; nếu tầng HTTP thất bại, target được tạo nhưng **DOWN**.

### 13.2. Service và ServiceMonitor mẫu có chủ đích

Giả định Checkout Pod listen trên port 8080, endpoint thật `/actuator/prometheus`.

**Kubernetes Service:**

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: shop
  labels:
    app: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - name: metrics
      port: 8080
      targetPort: 8080
      protocol: TCP
```

**ServiceMonitor:**

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: monitoring
  labels:
    release: observability
spec:
  namespaceSelector:
    matchNames:
      - shop
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      scheme: http
      interval: 30s
      scrapeTimeout: 10s
```

**Điều kiện để nó tạo target đúng:**

- Prometheus CR phải chọn ServiceMonitor ở namespace `monitoring` có label `release=observability`.
- ServiceMonitor chọn **Service** ở namespace `shop` có label `app=checkout-api`.
- Service phải có port **tên `metrics`**; `endpoints[].port` của ServiceMonitor là **Service port name**, không phải một path hay arbitrary container port.
- Service selector phải match Pods; Endpoints/EndpointSlices phải có địa chỉ/port hợp lệ, và các điều kiện readiness phải phù hợp.
- Pod/container exporter phải listen trên port thực tế.
- Prometheus Pod phải đi được tới endpoint IP:port và có auth/TLS thích hợp.

Manifest trên chỉ là **ví dụ bài học**, không có yêu cầu apply vào cluster thật.

### 13.3. Phân biệt `port` với `targetPort` trong ServiceMonitor

Theo API reference Prometheus Operator:

| Field | Chọn cái gì? | Trường hợp lỗi |
| --- | --- | --- |
| `endpoints[].port` | **Tên Service port** (`Service.spec.ports[].name`) | Service port không có tên đó → không tạo đúng target |
| `endpoints[].targetPort` | Tên hoặc số container port khai báo trên **Pod**, sử dụng Pod metadata | Pod thiếu declared port hoặc không backed bởi Pod → không match |
| `Service.spec.ports[].targetPort` | Port đích của Service tới Pod | Service trỏ nhầm backend port → connection refused/timeout |
| `endpoints[].path` | HTTP metrics path | 404/redirect/parser error |
| `endpoints[].scheme` | HTTP hoặc HTTPS | TLS/protocol mismatch |
| `endpoints[].scrapeTimeout` | Deadline scrape | Timeout hoặc Operator reject nếu lớn hơn interval |

Khi có Service để scrape, ưu tiên `ServiceMonitor.endpoints[].port` theo **named Service port** để tránh ambiguity. Đừng sửa `targetPort: 8080` thành `port: "8080"` nếu Service port tên là `metrics`.

### 13.4. PodMonitor không đi qua cùng Service selector

Ví dụ PodMonitor:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout-pods
  namespace: monitoring
  labels:
    release: observability
spec:
  namespaceSelector:
    matchNames:
      - shop
  selector:
    matchLabels:
      app: checkout-api
  podMetricsEndpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 30s
      scrapeTimeout: 10s
```

Ở đây `podMetricsEndpoints[].port` thường là **tên container port của Pod**, không phải Service port. Nếu Pod container không khai:

```yaml
ports:
  - name: metrics
    containerPort: 8080
```

thì một PodMonitor selector dựa trên tên port đó có thể không tạo target mong đợi, dù process thực tế listen 8080. Phải xem Pod spec và generated config/Targets API. Một số fields/port resolution behavior có điều kiện theo Operator version; xác minh CRD hiện hành.

### 13.5. Chuỗi kiểm tra Kubernetes read-only

Khi có quyền truy cập cluster/namespace phù hợp:

```bash
kubectl -n monitoring get prometheus observability -o yaml
kubectl -n monitoring get servicemonitor checkout-api -o yaml
kubectl -n shop get svc checkout-metrics -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=checkout-metrics
kubectl -n shop get pods -l app=checkout-api -o wide
```

Nếu đang dùng PodMonitor, thay bằng `kubectl get podmonitor ...` và xem Pod port declarations. Những lệnh trên chỉ đọc; tuy nhiên outputs có metadata nhạy cảm, không đưa toàn bộ manifest/Secret contents vào ticket không được phép.

### 13.6. EndpointSlice trống hoặc stale

Nếu Service có selector `app=checkout-api` nhưng Pods mang `app=checkout-backend`, EndpointSlice không có endpoints đúng. Prometheus **có thể không tạo target active nào** hoặc drop endpoints theo conditions, thay vì tạo target DOWN.

Kiểm tra:

- Service selector match Pod labels không?
- Pod có Ready không? EndpointSlice conditions `ready`/`serving`/`terminating`?
- Service port mapping đúng không?
- Namespace có đúng không?
- Có rollout/xóa Pods làm endpoints thay đổi?

Nếu target vẫn còn Active nhưng IP Pod vừa terminate, có thể tạm thời DOWN; phân biệt **transition ngắn trong rollout** với misconfiguration kéo dài.

### 13.7. Prometheus CR selectors có ba điểm dễ nhầm

Ví dụ:

```yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      release: observability
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring: enabled
```

Đây là **mảnh spec của Prometheus CR**, không phải ServiceMonitor. Nó chọn:

- ServiceMonitor objects có metadata label `release=observability`.
- **Namespaces chứa ServiceMonitor** có metadata label `monitoring=enabled`.

Nó **không** trực tiếp chọn Services ở namespace `shop`. ServiceMonitor's `spec.namespaceSelector` mới xác định namespaces nơi tìm Service. Trộn hai selectors sẽ khiến ServiceMonitor tồn tại mà Prometheus không pick up.

Ngoài ra, các trường nil/empty selectors có semantics phụ thuộc Operator API/version và có thể khiến "không chọn gì" hoặc "chọn tất cả" trong vài tổ hợp; xem **actual CRD/API reference và generated config**, không suy một YAML trống luôn cùng nghĩa.

### 13.8. Kiểm tra Operator reconciliation và generated config

Một `ServiceMonitor` hợp lệ đã apply **không đảm bảo** có job trong Prometheus. Xác minh:

1. Object có đúng namespace/metadata labels để CR chọn?
2. Operator có quyền watch namespace, RBAC/ServiceAccount phù hợp?
3. CRD schema/status/operator logs có báo lỗi generate config?
4. Prometheus configuration đã được reload/reconciled?
5. Trên HTTP API, có scrape pool tương ứng trong `/api/v1/targets` hay không?

HTTP APIs:

```http
GET /api/v1/status/config
GET /api/v1/targets?state=active
GET /api/v1/targets?state=dropped
```

Không sửa generated Secret hoặc StatefulSet args trực tiếp trên production rồi bỏ qua source GitOps/Operator; reconciliation có thể ghi đè và làm khó rollback.

### 13.9. HTTPS/authorization trong ServiceMonitor có schema riêng

Trong CRD:

```yaml
endpoints:
  - port: metrics
    scheme: https
    path: /actuator/prometheus
    authorization:
      type: Bearer
      credentials:
        name: checkout-metrics-token
        key: token
```

Không copy nguyên Prometheus `authorization.credentials_file` vào `ServiceMonitor.endpoints[].authorization` như thể chúng là cùng schema. Operator tạo config và xử lý secrets dựa trên CRD; target vẫn có thể DOWN nếu Secret sai hoặc cert không match.

### 13.10. Kubernetes probe readiness không phải Prometheus scrape

Một Pod có:

```yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
```

Pod Ready không chứng minh `/actuator/prometheus` tồn tại hoặc credentials/TLS đúng. Ngược lại metrics endpoint có thể trả 200 trong khi readiness fail vì business dependencies; kết luận tùy mục đích probe.

### 13.11. Các dạng lỗi rất giống nhau nhưng ở hai tầng khác nhau

| Hiện tượng | Nghi vấn ưu tiên | Bằng chứng |
| --- | --- | --- |
| Không thấy ServiceMonitor trong generated config | CR selectors/namespace/RBAC | Prometheus CR + Operator logs + status/config |
| Có scrape job nhưng không có targets | Service/Pod selector, Endpoints/EndpointSlice, target relabel drop | SD/targets dropped |
| Target Active DOWN, 404 | Path/Ingress rewrite/host | `scrapeUrl` + GET từ Prometheus vantage |
| Target Active DOWN, connection refused | Service targetPort/Pod listener | `scrapeUrl`, Pod port, endpoints |
| Target Active DOWN, 401 | Secret/auth config | `authorization` + Secret key/rotation |
| Target Active DOWN, x509 | TLS SAN/CA/SNI | `tlsConfig` và cert chain |
| Chỉ một Pod Down | Node/IP/Pod readiness/cert/mesh lệch | Target instance/Pod/node timeline |

## 14. Blackbox/SNMP/multi-target exporter: đừng nhầm exporter DOWN với đích được probe DOWN

### 14.1. Hai bước mạng tách biệt

```mermaid
flowchart LR
    P["Prometheus"] -->|GET /probe?target=...| E["Blackbox Exporter"]
    E -->|HTTP/DNS/TCP/ICMP probe| T["Checkout external endpoint"]
    E -->|Metrics probe_success| P
```

**Trường hợp A:**

```promql
up{job="blackbox-http"} == 0
```

Prometheus **không scrape được exporter** — kiểm tra Prometheus↔Blackbox Exporter: network/auth/path/timeout/parse.

**Trường hợp B:**

```promql
up{job="blackbox-http"} == 1
```

nhưng:

```promql
probe_success{job="blackbox-http"} == 0
```

Prometheus đã nhận kết quả probe hợp lệ nhưng **Blackbox Exporter không probe được destination** theo module yêu cầu. Kiểm tra DNS/TLS/auth/firewall **từ Blackbox Exporter**, không mặc định từ Prometheus.

### 14.2. Cấu hình target và exporter có thể khác nhau qua relabeling

Ví dụ:

```yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://checkout.example.invalid/health
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc.cluster.local:9115
```

Prometheus thực scrape:

```text
http://blackbox-exporter.monitoring.svc.cluster.local:9115/probe
  ?module=http_2xx
  &target=https://checkout.example.invalid/health
```

Nhãn `instance` có thể là URL được probe, không phải địa chỉ exporter. Nếu `__address__` không được rewrite đúng, Prometheus có thể tìm cách scrape website bằng path `/probe` thay vì exporter.

### 14.3. Probe timeout khác scrape timeout

Blackbox Exporter có timeout của module/probe, đồng thời Prometheus có `scrape_timeout`. Khi `scrape_timeout` quá thấp so với probe duration hợp lệ, Prometheus có thể chấm target `up=0` dù Blackbox Exporter đang probe tốt nhưng chưa trả kết quả.

Nếu probe trả kết quả trước scrape deadline nhưng website unreachable, `up=1` và `probe_success=0`. So `probe_duration_seconds`, `scrape_duration_seconds` và config module.

### 14.4. Không dùng `probe_success` thay cho `up` của application exporter

Exporter thông thường như Node Exporter/JMX/Spring Actuator không nhất thiết có `probe_success`. Alert của chúng thường cần `up`; Blackbox Exporter cần cả `up` và `probe_success`, với cách diễn giải riêng. Không viết một alert chung rồi gán ý nghĩa business availability cho mọi exporter.

## 15. PromQL và alerting: phát hiện scrape DOWN, không che giấu target biến mất

### 15.1. Alert cơ bản khi target đang Active nhưng scrape fail

```yaml
groups:
  - name: checkout-scrape-health
    interval: 30s
    rules:
      - alert: CheckoutMetricsScrapeDown
        expr: up{job="checkout-api"} == 0
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Prometheus scrape DOWN: {{ $labels.job }} / {{ $labels.instance }}'
          description: 'Kiểm tra Targets lastError và scrapeUrl; không mặc định ứng dụng đã chết.'
```

Các biểu thức `{{ $labels.job }}` và `{{ $labels.instance }}` trong annotation được Prometheus render từ labels của alert. Alert này:

- Chỉ firing khi có chuỗi `up=0` liên tục đủ `for: 3m`.
- Giảm nhiễu từ restart ngắn, nhưng **không bắt mọi sự kiện ngắn**.
- Không tự alert cho target đã **mất khỏi service discovery** (không còn series).
- Không chứng minh nghiệp vụ Checkout unavailable.

Khi áp dụng, đặt đúng `job` thực từ Targets API, tránh dashboard/team tự suy tên job.

### 15.2. Đánh giá tỷ lệ scrape thành công

```promql
avg_over_time(up{job="checkout-api"}[1h])
```

Trên một series có các mẫu 0/1, biểu thức cho **tỷ lệ các lần scrape có mẫu ghi nhận thành công** trong cửa sổ, không trực tiếp là “uptime ứng dụng” theo thời gian thực. Nếu target biến mất/gap/stale, mẫu số không còn đại diện cho các lần scrape đáng lẽ phải xảy ra. So target inventory và quan sát missing series.

### 15.3. Quan sát các lần scrape lỗi

```promql
sum by (job) (
  count_over_time((up{job="checkout-api"} == 0)[1h:30s])
)
```

Đây là **subquery-based snapshot** minh họa, mỗi evaluation step chọn các series khi `up==0`; sample count phụ thuộc subquery step và không nhất thiết bằng số lần scrape hỏng khi scrape interval khác 30 giây. Để xem đơn giản có lỗi trong 1 giờ:

```promql
min_over_time(up{job="checkout-api"}[1h]) == 0
```

Nó trả các series có **ít nhất một mẫu up=0** trong khoảng quan sát; nếu series hoàn toàn vắng, biểu thức không tạo ra series. Một vài truy vấn giám sát nên đơn giản, tránh subquery quá đắt cho chính Prometheus đang gặp sự cố.

### 15.4. Phát hiện *toàn bộ job* biến mất

```promql
absent(up{job="checkout-api"})
```

Khi không có series matching, `absent()` sinh một mẫu giá trị 1 với nhãn suy ra từ matchers trong các trường hợp phù hợp; khi còn ít nhất một target, kết quả thường rỗng.

**Không dùng `absent(up{job=...})` để chứng minh một Pod đã biến mất** nếu các Pods khác cùng job còn. Per-instance missing detection cần known expected targets/desired replicas hoặc đối chiếu với một independent source như Kubernetes workload inventory, không phải `up==0` đơn thuần.

### 15.5. Không trộn dữ liệu scrape với app availability

Một cảnh báo:

```promql
up{job="checkout-api"} == 0
```

nên có ý nghĩa **Prometheus không thu được metrics từ target**. Cảnh báo business SLO có thể dựa vào:

- HTTP success/error rates.
- Service synthetic probing.
- Request latency histograms.
- Queue backlog hoặc customer-impact metrics.

Nhưng nếu scrape đã DOWN, business metrics có thể stale/thiếu, nên alert SLO có thể im lặng dù service lỗi. Cần **đường giám sát độc lập** cho scrape health và synthetic availability ở nơi phù hợp.

### 15.6. Alerting rules cũng phải khỏe

Nếu rule đánh giá bị lỗi (timeout/query max-samples/TSDB pressure), cả alert scrape DOWN cũng có thể không được tính. Monitor:

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Hai metric này cần được scrape từ Prometheus self-monitoring và giải thích theo version; vector rỗng không tự bằng 0 failures. Với hệ thống ưu tiên cao, cân nhắc một Prometheus/Blackbox checker độc lập để phát hiện Prometheus chính bị mất.

### 15.7. Khắc phục false alert khi label job thay đổi

Trước đổi Operator config:

```text
up{job="checkout-api",instance="10.42.7.21:8080"} 1
```

Sau đổi:

```text
up{job="monitoring/checkout-api",instance="10.42.7.21:8080"} 1
```

Rule lọc `job="checkout-api"` trở thành rỗng. Điều đó **không** nhất thiết là target DOWN. Xem Targets API `labels.job`, update rule/recording/dashboard contract có version control, không đổi labels tùy tiện làm trùng series identities.

### 15.8. Tách severity cho hai lỗi khác nhau

Một hệ thống có thể chọn:

| Alert | Ý nghĩa | Ưu tiên |
| --- | --- | --- |
| `CheckoutMetricsScrapeDown` | Target Active scrape fail trong 3m | Chuyển observability/platform trước |
| `CheckoutMetricsJobAbsent` | Job dự kiến không còn target | Platform/Operator/discovery review |
| `CheckoutProbeFailed` | Synthetic probe không truy cập được website | Owner của dịch vụ/call path |
| `PrometheusRuleEvaluationFailed` | Rules không đánh giá đáng tin | Monitoring platform |

**Severity cụ thể phải tùy policy on-call**. Không đánh đồng mất monitoring với outage khách hàng, nhưng cũng không coi mất monitoring là cảnh báo không quan trọng.

## 16. Theo dõi bằng metrics, log và timeline để chứng minh sửa đúng nguyên nhân

### 16.1. Các metric quan sát scrape

| Metric | Tác dụng | Cảnh báo khi diễn giải |
| --- | --- | --- |
| `up` | Scrape cuối thành công/thất bại | Target vắng → không có `up=0` |
| `scrape_duration_seconds` | Duration của scrape gần nhất | So với timeout hiệu lực, không tự chỉ rõ slow phase |
| `scrape_samples_scraped` | Số samples exporter trả | Cần xem cả post-relabel và target failures |
| `scrape_samples_post_metric_relabeling` | Số samples sau metric relabeling | Vượt sample limit làm scrape fail |
| `scrape_series_added` | Ước lượng series mới ở scrape | Tăng nhanh có thể báo cardinality churn |
| `scrape_timeout_seconds` | Timeout cấu hình, khi metric/feature có | Không mặc định xuất ở mọi bản/flags |
| `scrape_body_size_bytes` | Size body scrape, khi extra-scrape-metrics bật | Có behavior đặc biệt khi body-limit fail |
| `prometheus_tsdb_head_series` | Active Head series | Không trực tiếp xác định target nào lỗi |
| `prometheus_config_last_reload_successful` | Config reload thành công | Không chứng minh exporter scrape thành công |

Theo docs “Jobs and instances”, các metric bổ sung như `scrape_timeout_seconds` và `scrape_body_size_bytes` yêu cầu **extra-scrape-metrics** feature ở những phiên bản được mô tả. Không lấy việc metric không tồn tại làm bằng chứng target không có timeout.

### 16.2. Đo timeout headroom khi có metrics phù hợp

```promql
scrape_duration_seconds{job="checkout-api"}
```

Nếu target timeout 10 giây mà scrape đang mất 9,8 giây gần như mọi lần, nó sắp chạm ngưỡng. Nếu extra-scrape-metrics có:

```promql
scrape_duration_seconds{job="checkout-api"}
/
scrape_timeout_seconds{job="checkout-api"}
```

Kết quả 0–1 trong trường hợp metric hợp lệ cho biết tỷ lệ timeout budget đã dùng. Không mặc định ratio nhỏ chứng minh network khỏe; lỗi DNS/TCP refused có thể fail rất nhanh.

### 16.3. Debug scrape failures qua log và config

Prometheus configuration hiện hành có trường `scrape_failure_log_file` ở phạm vi được hỗ trợ (global/job). Khi bật theo policy, Prometheus ghi các lỗi scrape vào file để phân tích.

Ví dụ:

```yaml
global:
  scrape_failure_log_file: /var/log/prometheus/scrape-failures.log
```

**Cần kiểm tra version/schema của Prometheus trước khi dùng.** Một số deployments không mount thư mục writable; chỉ bật khi logging/retention/rotation policy cho phép. Các log này có thể chứa hostname/path/labels nhạy cảm. Không bật vào vị trí disk/PVC nhỏ khiến logging tự gây disk pressure.

### 16.4. Runtime config và reload

HTTP API:

```http
GET /api/v1/status/config
GET /api/v1/status/flags
```

Nếu đã sửa `metrics_path` trong Git nhưng `/api/v1/status/config` vẫn cũ, thay đổi **chưa có hiệu lực** hoặc Operator chưa reconcile/reload. Một `promtool check config` pass trên laptop không áp dụng thay đổi lên server.

### 16.5. Timeline là bằng chứng chính

Một biên bản tốt:

```text
11:02:30  checkout-api release v2.7.1 deployed
11:03:00  Target lastError first seen: 401 Unauthorized
11:03:10  Operator Secret reference inspected
11:05:00  Secret key corrected in GitOps staging
11:05:30  Prometheus config reload succeeded
11:06:00  Target lastError="", health="up"
11:06:30  Business metrics samples queryable again
11:10:00  Alert resolved; no auth secrets copied to incident
```

Đây là timeline **giả định**. Nó minh họa cần liên hệ change event ↔ failure ↔ fix ↔ scrape recovery, thay vì chỉ chụp một screenshot “UP”.

### 16.6. Không coi `lastError=""` là bằng chứng toàn bộ mục tiêu đã đạt

Sau khi target trở lại UP, vẫn phải xác minh:

- Prometheus scrape đúng exporter chứ không nhầm HTTP endpoint trả một metric bất kỳ.
- Business metric names/labels vẫn có dữ liệu và không bị metric relabel drop.
- Recording/alerting rules dựa trên metrics đó đã đánh giá thành công.
- Dashboard Grafana dùng đúng datasource/labels/time range.
- Mức tăng sample/cardinality có nằm trong budget.
- Credentials/TLS/NetworkPolicy sửa lỗi không mở quyền quá rộng.

Đích đến là **monitoring hữu ích và an toàn**, không chỉ là một đèn xanh trong UI.

## 17. Runbook thống nhất: đi từ Target DOWN tới khôi phục scrape

### 17.1. Cây quyết định

```mermaid
flowchart TD
    A["Dashboard No Data / Alert up==0"] --> B{"Target nằm trong<br/>Active Targets?"}
    B -->|Không| C["Discovery → relabeling →<br/>ServiceMonitor/PodMonitor/CR selectors"]
    B -->|Có| D["Ghi scrapeUrl, lastError,<br/>interval, timeout và timestamp"]
    D --> E{"lastError thuộc nhóm nào?"}
    E -->|DNS| F["Resolver/CoreDNS<br/>hostname/namespace"]
    E -->|TCP| G["Port/listener/Endpoints<br/>NetworkPolicy/CNI/firewall"]
    E -->|TLS/x509| H["scheme, CA, SAN/SNI,<br/>cert dates/mTLS"]
    E -->|401/403| I["Basic/Bearer/OAuth2,<br/>Secret, RBAC/mesh policy"]
    E -->|404/3xx| J["metrics_path, management port,<br/>ingress/proxy/redirect"]
    E -->|Timeout| K["DNS/TCP/TLS/TTFB/body,<br/>exporter CPU + scrape_timeout"]
    E -->|Parse/limit| L["Content-Type, exposition,<br/>sample/body/label limits"]
    F --> M["Một GET được phép từ<br/>network tương đương Prometheus"]
    G --> M
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    C --> N["Cập nhật cấu hình/infra<br/>qua owner/GitOps, có rollback"]
    M --> N
    N --> O["Xác minh runtime config,<br/>Targets health và lastError"]
    O --> P["PromQL business metrics,<br/>rules, dashboards, alerts"]
```

### 17.2. Bước 0 — Khóa phạm vi và đánh giá mức độ ảnh hưởng

Trước khi sửa:

- Một target hay toàn bộ scrape job?
- Tất cả Prometheus replicas hay chỉ một?
- Một namespace/zone/node/region hay nhiều nơi?
- Mất dữ liệu monitoring hay đã có tín hiệu business outage độc lập?
- Error bắt đầu từ khi nào và thay đổi nào xảy ra gần đó?
- Có đang thiếu alert/recording-rule evaluations vì mất metrics không?

Nếu monitoring toàn production vừa biến mất, cần incident response và nguồn quan sát độc lập (logs, tracing, synthetic checks, platform dashboards); không chỉ tập trung vào một exporter.

### 17.3. Bước 1 — Kiểm tra target *có tồn tại* trong active scrape pool không

- **Có:** sử dụng `scrapeUrl` và `lastError` để phân loại lỗi lần scrape.
- **Không:** kiểm tra `droppedTargets`/discovery, CR selectors, Service/Endpoints, relabeling và generated config. Đừng tăng `scrape_timeout` cho một target thậm chí chưa được lên lịch.

Một target nằm trong droppedTargets có thể có `__address__`/Kubernetes metadata đầy đủ, nhưng không có `up=0` vì Prometheus **cố ý không scrape** nó.

### 17.4. Bước 2 — Tách network, auth, path, timeout dựa trên bằng chứng

| Ưu tiên | Nếu lỗi là… | Việc đầu tiên cần kiểm tra |
| --- | --- | --- |
| 1 | DNS no such host | Host/namespace/Service đúng hay không? |
| 2 | TCP refused | Có listener đúng port trên đúng Pod? |
| 3 | TCP timeout | NetworkPolicy/CNI/firewall/egress/mesh từ Prometheus? |
| 4 | TLS x509 | CA chain, hostname SAN/SNI, cert rotation? |
| 5 | HTTP 401/403 | Secret/key/token/cert identity/ACL đúng? |
| 6 | HTTP 404 | `metrics_path`, port, ingress rewrite? |
| 7 | HTTP 302/HTML | Login proxy/SSO, redirect target? |
| 8 | Context deadline | DNS/TCP/TLS/TTFB/body phase nào chậm? |
| 9 | Parsing/limit | Content-Type, sample/body/label limits? |

Không thử credential sai hàng chục lần hoặc scan ports trên một cluster không được phép; ưu tiên owner logs và một phép thử có phạm vi.

### 17.5. Bước 3 — Test từ nguồn mạng tương đương

Ghi đầy đủ URL và method. Nếu đã có quyền phù hợp, thử GET với deadline hữu hạn:

```bash
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'HTTP=%{http_code} TOTAL=%{time_total}\n' \
  'http://checkout-api-metrics.shop.svc.cluster.local:8080/actuator/prometheus'
```

Với endpoint HTTPS/auth, dùng cấu hình client/cert/token được phê duyệt. **Không** sửa mã nguồn để cho mọi người truy cập metrics không-auth chỉ vì một lỗi 401.

### 17.6. Bước 4 — Sửa nguyên nhân tại source-of-truth

Các thay đổi nên ở đúng nơi:

| Nguyên nhân | Nơi sửa đúng |
| --- | --- |
| `metrics_path` sai | Prometheus scrape job / ServiceMonitor / PodMonitor |
| Service target port sai | Kubernetes Service/Pod port declaration |
| `__address__` bị rewrite sai | Target relabeling |
| NetworkPolicy cấm Prometheus | NetworkPolicy ingress/egress và team ownership |
| Token sai/expired | Secret/rotation/authorization config |
| TLS SAN/CA không khớp | Certificate provisioning + scrape tlsConfig |
| Exporter chậm | Instrumentation/collector performance, CPU/RAM/timeout plan |
| Target không được chọn | Prometheus CR/ServiceMonitor selectors/namespace labels |
| Parser error | Exporter exposition/response format |

Với Operator/GitOps, không sửa generated Secret/StatefulSet/Pod trực tiếp rồi bỏ qua đối tượng quản lý; reconciliation sẽ ghi đè và khiến incident lặp lại.

### 17.7. Bước 5 — Kiểm chứng từng mức sau sửa

1. **Syntactic/config layer:** promtool/check schema trong staging và generated config đúng.
2. **Transport layer:** từ Prometheus vantage, DNS/TCP/TLS/GET thành công đúng path.
3. **Scrape layer:** Targets `health=up`, `lastError=""` sau lần scrape gần nhất.
4. **Data layer:** business metric names/labels/unit có mẫu mới và không bị drop.
5. **Query layer:** dashboard/recording rules/alerts trở lại đúng semantics.
6. **Security layer:** auth/TLS/NetworkPolicy vẫn giữ nguyên ranh giới tối thiểu.

Không đóng incident chỉ vì `curl 200` từ laptop hoặc vì `up=1` trước khi backend metrics thực dùng được.

### 17.8. Bước 6 — Quan sát ổn định theo thời gian

Một scrape UP ngay sau sửa chưa đủ để chứng minh lỗi không còn chập chờn. Theo dõi tối thiểu qua nhiều cycles ở các replicas/instances liên quan và ghi:

```text
T0 = deploy fix
T0 + 1 interval:  target health UP? lastError?
T0 + 3 intervals: success consistent across replicas?
T0 + 10 intervals: timeout/body/error metrics ổn định?
T0 + alert for-window: cảnh báo có resolved?
```

Số cycles là **kỹ thuật quan sát**, không thay thế SLO/incident policy. Khi lỗi chỉ xảy ra dưới peak load, cần đo đúng cửa sổ cao điểm trong một môi trường được phép.

### 17.9. Khi nào cần rollback?

Rollback/canary khi:

- Cấu hình auth/TLS mới làm toàn job DOWN.
- Một ServiceMonitor selector mới thêm nhầm hàng nghìn targets.
- Path mới trả metrics nhưng thiếu những series critical.
- Fix timeout làm scrape interval quá dài, gây stale/rate sai.
- NetworkPolicy mở rộng không được security owner phê duyệt.
- Operator reconcile lỗi, không có generated config đúng.

Phục hồi config bản gần nhất được biết là hoạt động, sau đó phân tích đổi schema và viết regression test. **Không xóa PVC/TSDB** như biện pháp đầu tiên cho một lỗi HTTP scrape.

## 18. Lab chẩn đoán an toàn: 15 bước với bằng chứng read-only

**Mục tiêu:** kiểm tra từ dữ liệu đã có của một Prometheus lab/staging và các Kubernetes objects mà bạn được phép xem. Không bật public endpoint, không thay policy hoặc gửi credential thật. Các tình huống fail được mô phỏng bằng dữ liệu trong bài thay vì cố tình làm production DOWN.

### 18.1. Fixture của lab

```text
Prometheus API:    http://127.0.0.1:9090
Job:               checkout-api
Namespace:         shop
Service:           checkout-metrics
Service port:      metrics / 8080
Expected path:     /actuator/prometheus
Scheme:            http
Scrape interval:   30s
Scrape timeout:    10s
Actual error:      HTTP 404 Not Found
```

Đây là **fixture giả định**. Nếu không có lab runtime, hoàn thành trên giấy và đánh dấu bước đó `NOT TESTED`. Không giả vờ một request đã chạy thành công.

### 18.2. Bước 1 — Ghi version và nguồn quyền truy cập

Đọc:

```http
GET /api/v1/status/buildinfo
```

và xác nhận có quyền xem Prometheus/Kubernetes lab. Ghi loại triển khai: native Prometheus config, Prometheus Operator/Helm hay backend managed. Version quan trọng cho semantics config, TLS và Targets API.

### 18.3. Bước 2 — Đọc Active Targets

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] |
      {scrapePool, scrapeUrl, labels,
       health, lastError, lastScrape, lastScrapeDuration}'
```

Tìm target Checkout, ghi nguyên văn (sau khi redact) `scrapeUrl` và `lastError`. Nếu không tìm được, không tiếp tục coi fixture là Active DOWN; chuyển sang bước 3 và discovery.

### 18.4. Bước 3 — Đọc Dropped Targets

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped' \
  | jq '.data.droppedTargets[] |
      {scrapePool, discoveredLabels}'
```

Xem các matches theo address/namespace. Nếu không có, vẫn phải kiểm tra configured jobs/Operator selectors vì droppedTargets list có thể bị giới hạn.

### 18.5. Bước 4 — Đối chiếu URL thực và URL mong đợi

Trong fixture:

```text
Actual scrapeUrl:   http://10.42.7.21:8080/metrics
Expected path:      /actuator/prometheus
```

Ghi ngay giả thuyết **path mismatch**. Không thay `metrics_path` trên production theo giả thuyết trước khi xem exporter/router configuration và owner xác minh endpoint.

### 18.6. Bước 5 — Kiểm tra query `up`

```promql
up{job="checkout-api"}
```

Nếu target có series `up=0`, đó là scrape failure. Nếu vector rỗng, xem nhãn `job` trên Targets API/Operator; có thể bạn chọn sai job hoặc target không còn trong discovery.

### 18.7. Bước 6 — Đọc các scrape metrics hiện có

```promql
scrape_duration_seconds{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Trong fixture 404, duration có thể ngắn và số samples không đại diện cho exporter mong muốn. Không đoán `sample_limit` chỉ từ `up=0` khi `lastError=404` đã rõ.

### 18.8. Bước 7 — Kiểm tra Kubernetes manifests (nếu áp dụng)

Các lệnh chỉ đọc khi được cấp quyền:

```bash
kubectl -n monitoring get servicemonitor checkout-api -o yaml
kubectl -n shop get svc checkout-metrics -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=checkout-metrics
kubectl -n shop get pods -l app=checkout-api -o wide
```

So ServiceMonitor path/port/scheme với Service named port và actual exporter management endpoint.

### 18.9. Bước 8 — Xác định vantage point phù hợp

Ghi rõ bạn có thể thử từ:

```text
[ ] Same Prometheus container/Pod network
[ ] Approved diagnostic Pod with equivalent policies
[ ] Read-only logs/API only
[ ] No authorized network test environment
```

Nếu không có quyền exec/debug, bỏ qua network probe và ghi `NOT TESTED`, nhờ owner chạy nếu cần. Không dùng laptop result để kết luận policy trong cluster.

### 18.10. Bước 9 — Thử GET một lần với deadline hữu hạn

Trong lab được phép:

```bash
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'HTTP=%{http_code} TOTAL=%{time_total}\n' \
  'http://checkout-api-metrics.shop.svc.cluster.local:8080/actuator/prometheus'
```

Nếu thành công và path `/metrics` fail 404, ta có bằng chứng mạnh về path mismatch. Nếu URL mới cũng fail DNS/TCP, phải giải quyết network trước, không chuyển ngay sang auth.

### 18.11. Bước 10 — Kiểm tra xác thực mà không xuất secrets

Xem ServiceMonitor authorization/basicAuth fields hoặc Prometheus generated config đã được redact. Ghi:

```text
Auth required by exporter? yes/no/unknown
Auth configured on scrape job? yes/no/unknown
Secret reference correct? yes/no/unknown
Current status? 401/403/200/other
Owner review required? yes/no
```

Không decode/print token/password trong lab logs.

### 18.12. Bước 11 — Kiểm tra TLS giả định

Nếu target dùng HTTPS, xác minh:

- `scheme=https` và port đúng.
- CA/SAN/SNI đúng certificate authority.
- Cert chưa expired.
- mTLS client cert/key đúng nếu endpoint yêu cầu.

Không dùng `insecure_skip_verify` để biến bài test thành PASS.

### 18.13. Bước 12 — Tính timeout budget

Fixture:

```text
scrape_timeout = 10.0s
DNS             0.2s
TCP             0.1s
TLS             0.0s
TTFB            8.5s
body transfer   2.4s
Total          11.2s
```

**Kết luận:** nếu đây là các phase durations không trùng nhau, request vượt timeout 10s. Tối ưu exporter response time/body trước; nếu muốn tăng timeout phải cân đối interval và SLO data freshness.

### 18.14. Bước 13 — Xác minh runtime config/rollout

Read-only:

```http
GET /api/v1/status/config
GET /api/v1/targets?state=active
```

```promql
prometheus_config_last_reload_successful
```

Kiểm tra `metrics_path` mong đợi có thực trong generated config không; nếu Git sửa rồi nhưng runtime vẫn cũ, đó là vấn đề sync/reload.

### 18.15. Bước 14 — Xác minh hồi phục đầy đủ

Sau khi người quản trị **trên staging** sửa path/Secret/TLS/network và reload theo workflow:

```promql
up{job="checkout-api"} == 1
```

```promql
checkout_requests_total{job="checkout-api"}
```

Kiểm tra các series có timestamps mới, expected labels và không bị filter. Nếu metric name thực khác, thay selector theo contract được kiểm chứng; không mặc định fixture sinh dữ liệu.

### 18.16. Bước 15 — Biên bản evidence

```text
Lab ID: TROUBLESHOOTING-002
Prometheus version/distribution:
Prometheus job/scrape pool:
Target instance/labels:
Target Active / Dropped / Absent:
Observed scrapeUrl:
lastError and lastScrape:
Expected endpoint/scheme/port/path:
Source network vantage:
DNS result:
TCP result:
TLS/CA/SNI result:
HTTP status and Content-Type:
Auth scheme/Secret reference:
Timing phases and timeout:
Exporter sample/body size:
K8s ServiceMonitor/PodMonitor selectors:
Change owner/config diff/rollback:
After-fix up/lastError:
Business metric and rule health:

DISCOVERY: PASS/FAIL/NOT TESTED
NETWORK: PASS/FAIL/NOT TESTED
AUTH: PASS/FAIL/N/A/NOT TESTED
PATH: PASS/FAIL/NOT TESTED
TLS: PASS/FAIL/N/A/NOT TESTED
TIMEOUT: PASS/FAIL/NOT TESTED
SCRAPE: PASS/FAIL/NOT TESTED
METRIC_DATA: PASS/FAIL/NOT TESTED
SECURITY_REVIEW: PASS/FAIL/NOT TESTED
```

Đừng ghi PASS cho các thao tác chưa chạy. Một lỗi 404 được phân tích trên giấy có thể trả lời đúng câu hỏi học thuật, nhưng không có nghĩa Prometheus thực đã phục hồi.

## 19. Case study đa tầng: năm sự cố giống nhau trên dashboard nhưng khác root cause

### 19.1. Case A — Spring Boot chuyển metrics sang Actuator management port

**Bối cảnh giả định:** Checkout được nâng cấp Spring Boot. Trước đây metrics có ở:

```text
http://checkout-api:8080/metrics
```

Nhưng sau thay cấu hình management endpoint:

```text
http://checkout-api:9091/actuator/prometheus
```

Prometheus vẫn dùng:

```yaml
scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-api:8080
```

**Quan sát:**

```text
Target active: yes
lastError: server returned HTTP status 404 Not Found
up: 0
App readiness: healthy
```

**Sai lầm dễ gặp:** tăng `scrape_timeout` lên 30 giây, mở firewall toàn bộ, hoặc restart Prometheus. Cả ba không sửa path/port mismatch.

**Kiểm tra đúng:**

1. Đọc `scrapeUrl` cuối: `http://checkout-api:8080/metrics`.
2. Đọc cấu hình application management port/base path thực.
3. Xác nhận Service/Pod expose port 9091 và Prometheus có thể truy cập nó.
4. Thử GET `/actuator/prometheus` từ network vantage tương đương.
5. Review policy auth/TLS cho port management.

**Sửa có kiểm soát:**

```yaml
scrape_configs:
  - job_name: checkout-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-api:9091
```

Trong Kubernetes/Operator, thay Service port/ServiceMonitor endpoint path theo manifest thực và security policy. Không bắt mọi deployment phải expose management port ngoài cluster.

**Nghiệm thu:** `lastError=""`, target UP qua nhiều cycles, business metrics mới xuất, recording rules không rỗng. Chỉ riêng HTTP 200 chưa đủ.

### 19.2. Case B — Token đổi sau rollout, target 401

**Bối cảnh giả định:** metrics endpoint đòi Bearer token, secret được rotate lúc 13:00. Prometheus Pod vẫn tham chiếu token cũ hoặc secret key đã rename.

```text
12:59  up=1
13:00  metrics token rotated
13:01  up=0
13:01  lastError="server returned HTTP status 401 Unauthorized"
13:02  App HTTP business traffic healthy
```

**Sai lầm:** thêm `insecure_skip_verify` (không liên quan đến Bearer), chuyển metrics endpoint thành public, hoặc in token trong logs để “so sánh cho nhanh”.

**Điều tra:**

- Prometheus/ServiceMonitor có đúng authorization scheme không?
- Secret name/namespace/key có còn đúng không?
- Pod mount secret đã được cập nhật chưa?
- Token có expiry/issuer/audience/scopes đúng không?
- Gateway có đổi policy yêu cầu role mới không?
- Cùng vấn đề ở mọi Prometheus replica hay chỉ một replica chưa sync?

**Sửa:** cập nhật secret reference hoặc rotation workflow, không đưa secret value vào Git/log; qua owner phê duyệt và reload nếu cần.

**Nghiệm thu:** authenticated GET hợp lệ từ Prometheus network identity, target UP và không mở rộng quyền vượt requirement. Đảm bảo secret rotation lần sau có cảnh báo trước hết hạn.

### 19.3. Case C — DNS resolve được nhưng NetworkPolicy chặn egress

**Bối cảnh giả định:** nhóm Platform thay Default Deny Egress tại namespace `monitoring`. Prometheus vẫn resolve Service DNS:

```text
checkout-api-metrics.shop.svc.cluster.local
  → 10.96.33.10
```

nhưng TCP tới endpoint bị timeout.

**Quan sát:**

```text
Target active: yes
scrapeUrl: http://10.42.7.21:8080/metrics
lastError: dial tcp 10.42.7.21:8080: i/o timeout
Other targets same namespace: also failing
DNS resolution: succeeds
```

**Giải thích:** DNS thành công chỉ chứng minh resolver trả địa chỉ, không chứng minh TCP tới exporter được phép. Có thể egress policy chặn Pod IP:port hoặc ingress policy của namespace `shop` không cho nguồn `monitoring`.

**Điều tra:**

1. Xác định Prometheus Pod labels/namespace/ServiceAccount thực.
2. Xem NetworkPolicy egress ở `monitoring`, ingress ở `shop`.
3. Xác minh CNI policy enforcement/mesh chính sách khác.
4. So lỗi các targets khác cùng port hoặc namespace để khoanh vùng.
5. Xin owner áp allow rule tối thiểu theo source/destination/port.

**Không sửa bằng cách:** bật `hostNetwork` hoặc tạo Pod privileged để bypass, mở toàn bộ traffic trong production hoặc đổi scrape từ HTTPS sang HTTP vô cớ.

**Nghiệm thu:** một probe TCP/GET từ network identity Prometheus được phép, target UP, policy vẫn least-privilege, không mở egress tùy ý tới mọi namespace.

### 19.4. Case D — Timeout vì exporter bị cardinality explosion

**Bối cảnh giả định:** sau release, Checkout thêm nhãn `order_id` vào histogram request duration. Trước đây exporter có 7.000 samples, sau deploy lên 80.000 samples.

```text
Before: scrape_duration_seconds ≈ 0.8s
After:  scrape_duration_seconds ≈ 9.9s
Config: scrape_timeout = 10s
Error:  context deadline exceeded (intermittent)
Exporter CPU: high during scrape
Scrape response body: much larger
```

**Nguyên nhân gốc:** exporter xử lý quá nhiều unique series; response tăng và có thể chạm `sample_limit`/`body_size_limit`, không đơn thuần network packet loss.

**Sai lầm:** nâng timeout lên 1 phút khi interval vẫn 15 giây, hay tắt toàn bộ scrape limits để thấy target UP.

**Hướng xử lý:**

- Loại `order_id`/request ID khỏi Prometheus labels; dùng trace/log liên kết theo policy.
- Chuyển HTTP raw paths sang route templates.
- Rà soát histogram buckets/method/status/route/cardinality budget.
- So `scrape_samples_scraped`/post-relabel count và body size sau sửa.
- Đảm bảo scrape interval/timeout và exporter CPU headroom hợp lệ.
- Có canary/rollback release gây tăng cardinality.

**Nghiệm thu:** exporter samples/response size về budget, scrape duration giảm ổn định, target UP và TSDB series churn không tiếp tục tăng.

### 19.5. Case E — Blackbox exporter UP nhưng probe destination thất bại

**Bối cảnh giả định:** một dashboard gom `up` của blackbox và `probe_success` vào cùng panel “Availability”. On-call thấy:

```promql
up{job="blackbox-http"} == 1
```

nhưng:

```promql
probe_success{job="blackbox-http"} == 0
```

**Diễn giải:** scrape tới Blackbox Exporter vẫn khỏe; destination website không đáp ứng điều kiện `http_2xx`, có thể do 503, TLS, DNS hoặc auth từ **Blackbox exporter**. Không thay Prometheus scrape path để sửa website.

**Điều tra:** inspect `probe_http_status_code`, `probe_duration_seconds`, module config, destination endpoint và network vantage exporter. Nếu 302 redirect tới login, module `http_2xx` có thể fail tùy policy; xem actual output thay vì suy từ `up`.

### 19.6. So sánh cuối case study

| Case | Target Active? | `up` | Dấu hiệu quyết định | Root cause |
| --- | --- | --- | --- | --- |
| A | Có | 0 | HTTP 404 tại `/metrics` | Sai port/path sau đổi app |
| B | Có | 0 | HTTP 401 sau Secret rotation | Auth token/reference |
| C | Có | 0 | DNS OK, TCP timeout | NetworkPolicy/egress |
| D | Có | 0 xen kẽ | Deadline và sample volume tăng | Exporter quá tải/cardinality |
| E | Có | 1 | `probe_success=0` | Destination probe fail, không phải scrape exporter |

Kết luận: **cùng một ô đỏ trong dashboard không có một cách sửa chung**. Khi xác định đúng lớp thất bại, thay đổi thường nhỏ hơn, an toàn hơn và dễ kiểm chứng hơn.

## 20. Bài tập vận dụng có đáp án

### Bài 1 — `up=0` và ứng dụng healthy

Ứng dụng Checkout trả `GET /ready → 200`, nhưng Prometheus có `up=0`.

**Đáp án:** Không mâu thuẫn. Readiness endpoint khác metrics endpoint; `up=0` chỉ chứng minh lần scrape Prometheus thất bại. Xem Targets `lastError`, `scrapeUrl` rồi điều tra network/auth/path/timeout/parser.

### Bài 2 — Target không xuất hiện trong Active Targets

Một Pod đã Ready và exporter hoạt động nhưng không có dòng tương ứng trong Active Targets.

**Đáp án:** Trước tiên kiểm tra service discovery, target relabeling, Operator selectors, Service/Pod labels và Endpoints/EndpointSlice. Không đặt lại `scrape_timeout` khi target chưa được lên lịch scrape.

### Bài 3 — `up=1` có nghĩa metrics ứng dụng đầy đủ?

Prometheus scrape một endpoint HTTP trả 200 nhưng chỉ có `go_gc_duration_seconds`, không có `checkout_requests_total`.

**Đáp án:** `up=1` xác nhận scrape thành công, không chứng minh business metric đã được instrument hay không bị relabel drop. Kiểm tra raw exposition, metric names, labels và `scrape_samples_scraped`.

### Bài 4 — Lỗi DNS `no such host`

Target URL trỏ tới `checkout-metrics.shopp.svc.cluster.local`, namespace thật là `shop`.

**Đáp án:** Sai DNS name/namespace. Đối chiếu `scrapeUrl`, Service metadata và DNS từ Prometheus network, sửa nguồn target/ServiceMonitor thay vì tăng timeout.

### Bài 5 — DNS lookup timeout

Mọi target theo tên DNS đều DOWN, nhưng scrape Pod IP đã biết có thể hoạt động.

**Đáp án:** Nghi vấn CoreDNS/resolver, egress DNS UDP/TCP 53, Node/CNI network hoặc DNS cache; không khẳng định từ đó rằng từng exporter đều down. Test từ Prometheus network identity và xem DNS service/policy.

### Bài 6 — TCP refused vs timeout

Lỗi A: `connect: connection refused`. Lỗi B: `dial tcp ...: i/o timeout`.

**Đáp án:** A ưu tiên kiểm tra process có listen/port mapping/Pod readiness; B ưu tiên policy/routing/firewall/CNI hoặc blackholed endpoint. Đây là định hướng, không phải kết luận tuyệt đối vì proxies/mesh có thể thay biểu hiện.

### Bài 7 — Exporter chỉ listen loopback

Ứng dụng listen `127.0.0.1:9100` trong Pod, Prometheus scrape Pod IP:9100 và bị refused.

**Đáp án:** TCP listener chỉ chấp nhận loopback của Pod/network namespace; Prometheus Pod khác không thể truy cập qua Pod IP. Sửa listener bind address theo security design, dùng Service/NetworkPolicy cho phép đúng nguồn, không mở public internet.

### Bài 8 — Dùng cổng sai

Service port named `metrics` forward vào targetPort 9090, exporter thật listen 8080.

**Đáp án:** Cấu hình Service targetPort hoặc container port sai. So Service/EndpointSlice/Pod listener và `scrapeUrl`. Sửa port mapping ở Kubernetes source-of-truth; check TCP từ Prometheus.

### Bài 9 — HTTP 404 trên `/metrics`

Spring Boot Actuator endpoint thật ở `/actuator/prometheus`.

**Đáp án:** Sửa `metrics_path`/ServiceMonitor `path` phù hợp (và management port nếu khác), kiểm tra generated URL và security policy. Tăng `scrape_timeout` không sửa 404.

### Bài 10 — HTTP 404 nhưng exporter có đúng path

Từ Pod trực tiếp `/metrics` trả 200, qua Ingress trả 404.

**Đáp án:** Nghi vấn Ingress/reverse-proxy host/path rewrite, routing hoặc virtual host. Prometheus phải scrape đúng endpoint và route. Không sửa instrumentation nếu raw Pod endpoint đã đúng.

### Bài 11 — Redirect đến SSO login

`GET /metrics → 302 /login → 200 text/html`. Prometheus báo parser error.

**Đáp án:** Response cuối không phải exposition; đây là auth/routing problem. Cấp machine-to-machine scrape auth/path có bảo vệ, không hiểu 200 là scrape success.

### Bài 12 — HTTP 401 sau token rotation

Trước rotation target UP, sau rotation HTTP 401.

**Đáp án:** Kiểm tra auth scheme, Secret name/namespace/key, token expiry/audience, mount/reloader và permissions. Không dán token ra logs hoặc chuyển endpoint thành public để “khắc phục”.

### Bài 13 — HTTP 403 khác 401?

Target trả 403 từ service mesh.

**Đáp án:** Có thể do AuthorizationPolicy/principal không được phép, kể cả sau TLS thành công. Xem mesh/gateway policy và identity Prometheus. Không mặc định 403 chắc chắn do password sai; có thể là network-aware ACL.

### Bài 14 — Basic Auth ở đâu?

Prometheus native scrape job cần username/password để gọi metrics.

**Đáp án:** Dùng `basic_auth.username` và secret-backed `basic_auth.password_file` trong `scrape_configs`, bảo vệ bằng HTTPS. Với ServiceMonitor Operator dùng `endpoints[].basicAuth` trỏ Secret selectors theo CRD, không copy `password_file` máy cá nhân vào CR.

### Bài 15 — TLS unknown authority

Prometheus tới HTTPS endpoint bị `x509: certificate signed by unknown authority`.

**Đáp án:** Cung cấp CA chain đáng tin qua `tls_config.ca_file`/Operator `tlsConfig` và xác minh certificate issuance. Không dùng `insecure_skip_verify: true` như bản sửa production.

### Bài 16 — TLS hostname mismatch

Scrape URL dùng `https://10.42.7.21:8443/metrics`, cert chỉ có SAN `checkout-api.shop.svc.cluster.local`.

**Đáp án:** Hostname verification mismatch. Xây một identity/cert SAN khớp endpoint, hoặc dùng `tls_config.server_name` có chủ đích khi scrape IP và server certificate đúng DNS identity. Phải đảm bảo server_name thực định danh **đúng server**, không dùng để bypass TLS validation.

### Bài 17 — mTLS client cert

Endpoint metrics yêu cầu mTLS, Prometheus chỉ có CA file xác minh server.

**Đáp án:** Server trust CA chưa đủ; Prometheus còn cần `tls_config.cert_file` và `key_file` với client certificate/key hợp lệ và được exporter/mesh cấp quyền. Kiểm tra expiration/EKU/client identity và Kubernetes secret mounts.

### Bài 18 — HTTP endpoint nhưng cấu hình HTTPS

`scrapeUrl=https://checkout-api:8080/metrics`, port 8080 chỉ phục vụ plaintext HTTP.

**Đáp án:** Sai `scheme`/port. Sửa theo TLS termination thực tế, không sửa secret/auth không liên quan. Nếu security yêu cầu TLS, cần phục vụ TLS đúng thay vì downgrade tùy tiện.

### Bài 19 — Scrape timeout và interval

`scrape_interval=15s`, `scrape_timeout=30s`.

**Đáp án:** Không hợp lệ, vì timeout lớn hơn interval. Chọn timeout ≤ 15s hoặc đổi interval theo use case có review. Xem `promtool check config`, Operator endpoint validation và nguồn cấu hình hiệu lực.

### Bài 20 — Tính timeout budget

DNS 0,3s, TCP 0,2s, TLS 1,1s, chờ header 5,8s, body 4,0s, scrape timeout 10s. Giả định các giai đoạn này **không chồng lắp**.

**Đáp án:** Tổng `0,3 + 0,2 + 1,1 + 5,8 + 4,0 = 11,4s`, vượt 10s. Phải tìm phase tốn thời gian nhất (ở đây chờ header và body) và tối ưu exporter/proxy/transfer, không chỉ tăng timeout.

### Bài 21 — HTTP 200, body HTML

Exporter path thực bị SSO chặn và trả 200 text/html.

**Đáp án:** Prometheus có thể fail parser vì không phải metrics exposition. Kiểm tra Content-Type/response body (đã redact) và auth redirect chain; không coi 200 là target khỏe.

### Bài 22 — Body size limit

Exporter response gzip 2MB nhưng sau giải nén 15MB; `body_size_limit: 10MB`.

**Đáp án:** Scrape có thể bị từ chối vì giới hạn áp lên **uncompressed body size**, không phải wire-compressed size. Không sửa bằng metric relabeling vì nó hoạt động sau khi response đã được tải/parse.

### Bài 23 — Sample limit

Sau metric relabeling còn 12.000 samples, `sample_limit: 10000`.

**Đáp án:** **Toàn bộ scrape fail** theo policy, không chấp nhận 10.000 samples đầu. Kiểm tra cardinality/source và budget; tăng timeout không khắc phục limit.

### Bài 24 — Vì sao `metric_relabel_configs` không sửa được 404?

Exporter trả `GET /metrics → 404`.

**Đáp án:** Metric relabeling chỉ chạy sau khi lấy/parse metrics thành công. Không có samples để relabel nếu HTTP failed. Sửa `metrics_path`/port/route/auth ở scrape target trước.

### Bài 25 — ServiceMonitor `port: metrics`

Service có port named `http-metrics`, còn ServiceMonitor dùng `endpoints[].port: metrics`.

**Đáp án:** Named Service port không match; target có thể không được tạo đúng. Đổi ServiceMonitor `port: http-metrics` hoặc chuẩn hóa Service port name theo source-of-truth. Đừng nhầm với Pod/container port number.

### Bài 26 — Prometheus CR không chọn ServiceMonitor

ServiceMonitor ở namespace `monitoring` có `release=checkout`, Prometheus CR `serviceMonitorSelector` chọn `release=observability`.

**Đáp án:** Monitor object không match selector; target có thể vắng hoàn toàn, **không tạo `up=0`**. Đối chiếu metadata labels, namespace selectors, generated config và Operator logs.

### Bài 27 — EndpointSlice trống

Kubernetes Service selector là `app=checkout-api` nhưng Pods dùng `app=checkout-backend`.

**Đáp án:** Service không chọn Pods, EndpointSlice không có endpoints phù hợp, Prometheus SD có thể không tạo target. Sửa selector/Pod labels có review, không chỉnh scrape timeout.

### Bài 28 — NetworkPolicy ingress và egress

Ingress ở namespace `shop` cho phép Prometheus nhưng Prometheus namespace `monitoring` có default-deny egress.

**Đáp án:** Một chiều ingress allow chưa đủ nếu egress của nguồn bị chặn. Cần kiểm tra cả egress/ingress, ports và selectors theo network identity thực, kèm mesh policy nếu có.

### Bài 29 — Blackbox `up=1`, `probe_success=0`

Trang Targets hiển thị Blackbox exporter UP, nhưng dashboard website DOWN.

**Đáp án:** Prometheus đã scrape exporter thành công, còn Blackbox Exporter không probe thành công website/destination theo module. Điều tra `probe_http_status_code`, `probe_duration_seconds`, module, DNS/TLS/network từ **Blackbox Exporter**, không mặc định từ Prometheus.

### Bài 30 — `absent(up{job="checkout-api"})` với một Pod mất

Job có ba Pods, một Pod bị xóa khỏi discovery, hai Pod còn UP.

**Đáp án:** `absent(up{job="checkout-api"})` thường rỗng vì vẫn còn hai series matching. Để phát hiện target riêng biến mất cần inventory/expected target source, hoặc giám sát desired-vs-ready replicas độc lập; `up==0` không tự bao phủ case này.

### Bài 31 — Query `up` rỗng sau đổi nhãn job

Sau rollout, `up{job="checkout-api"}` rỗng, nhưng Targets API cho biết `job="shop/checkout-api"`, health UP.

**Đáp án:** Sai selector/label contract, không phải target DOWN. Cập nhật PromQL/recording/alert rules theo identity thực và có migration/rollback; tránh thay đổi `job` tùy tiện gây xung đột hoặc mất phân biệt targets.

### Bài 32 — Một target phục hồi khi `lastError=""`

Một người muốn đóng incident ngay sau một lần scrape UP.

**Đáp án:** Chưa đủ. Cần kiểm tra nhiều scrape cycles, business metrics vẫn có mẫu mới, query/recording/alerts có dữ liệu, security controls còn đúng, và không có tái phát theo peak load. `up=1` chỉ nói về lần scrape đó.

### Bài 33 — Kết hợp bốn loại lỗi khác nhau

Một sự cố đồng thời có các quan sát:

```text
Target A: 404 /metrics
Target B: 401 Unauthorized
Target C: i/o timeout
Target D: up=1 but business metric absent
```

**Đáp án:**

1. **A:** kiểm tra `metrics_path`, management port, ingress rewrite/route.
2. **B:** kiểm tra credential/Secret/auth scheme/rotation/permissions.
3. **C:** tách DNS/TCP/TLS/TTFB và network policies/exporter delay.
4. **D:** scrape transport đã thành công; kiểm tra instrumentation, parser accepted metrics, metric relabeling, labels/PromQL selector.

Không áp một thay đổi `scrape_timeout=60s` cho tất cả bốn targets. Cách sửa đúng phải gắn với tầng lỗi và được nghiệm thu theo từng case.

### Bài 34 — Giới hạn quyền khi thử kết nối

Một kỹ sư muốn chạy `curl -k` và in `Authorization: Bearer ...` trong ticket để điều tra nhanh.

**Đáp án:** Không làm theo cách đó trên production. Tắt TLS verification làm mất chứng minh server identity; in token là tiết lộ credential. Sử dụng CA/cert đúng, secret-backed client được cấp quyền, redact logs/tickets và giữ một request test có deadline hữu hạn.

### Bài 35 — Tổng hợp giải quyết target DOWN

Hãy mô tả quy trình khi người dùng nói “Prometheus target DOWN” mà chưa có thông tin khác.

**Đáp án:** Ưu tiên:

1. Xác định target Active/Dropped/Absent.
2. Lấy `scrapeUrl`, `lastError`, timestamp, duration, labels, timeout.
3. Phân loại DNS/TCP/TLS/auth/HTTP path/redirect/timeout/parser/limits.
4. Kiểm tra đúng vantage point của Prometheus, không dựa vào laptop.
5. Đối chiếu source config/Operator selectors/Service/Endpoints/Secrets.
6. Sửa nguyên nhân gốc qua owner/GitOps, không bypass security.
7. Xác minh Target UP qua nhiều cycles, business metrics/rules/alerts hồi phục.
8. Ghi evidence, test regression và rollback plan.

Đây là quy trình có thể dùng trong trực vận hành mà không tự suy sai nguyên nhân từ một trạng thái màu đỏ.

## 21. Checklist production trước khi kết luận target đã phục hồi

| Hạng mục | Câu hỏi nghiệm thu | Bằng chứng |
| --- | --- | --- |
| **Chủ sở hữu target?** | Ai quản lý exporter, ServiceMonitor, auth và NetworkPolicy? | On-call/owner/contact |
| **Sự cố là scrape hay app?** | `up=0` hay business/Synthetic check fail độc lập? | Targets/API + SLO metrics |
| Active/Dropped/Absent? | Target nằm đúng trong Active Targets? | `/api/v1/targets` |
| Tên job/scrape pool thật? | `labels.job` có đúng selector PromQL? | Targets labels và configured job |
| `instance` đúng? | Prometheus trỏ đúng Pod IP:port/hostname? | `scrapeUrl` |
| Error được ghi? | `lastError` có được lưu nguyên văn (đã redact)? | Incident evidence |
| Error timestamp? | `lastScrape` và change timeline có liên hệ? | UTC timestamp/rollout history |
| Scrape timeout hiệu lực? | Dùng value ở target hay chỉ giả định global? | Targets API/status config |
| Scrape interval phù hợp? | Timeout ≤ interval, đủ mẫu cho rate/alerts? | Config/promtool |
| Source vantage phù hợp? | Đo từ Prometheus Pod/identity tương đương? | Diagnostic context |
| Không dựa vào laptop? | Kết quả laptop được ghi là vantage khác? | Test notes |
| DNS record đúng? | Service name/namespace/search suffix/cluster domain? | Resolver output |
| DNS reachable? | DNS UDP/TCP/policy/CoreDNS không lỗi? | DNS logs/policy |
| IP family đúng? | IPv4/IPv6, dual-stack và CNI routes phù hợp? | Network logs/resolver |
| TCP port đúng? | Listener thực mở trên Pod IP/port? | Endpoint/process evidence |
| Service port mapping đúng? | Named Service port và targetPort đúng? | Service/Pod specs |
| EndpointSlice có endpoints? | Pod selector, readiness, terminating conditions đúng? | EndpointSlice status |
| Ingress/egress NetworkPolicy? | Cả hai chiều và selectors cho phép traffic tối thiểu? | Policy review |
| Firewall/CNI route? | Chỉ node/zone nào lỗi? | Node/network telemetry |
| Service mesh policy? | mTLS/AuthorizationPolicy/sidecar rewrite đúng? | Proxy logs/mesh config |
| Scheme đúng? | HTTP vs HTTPS khớp TLS termination? | `scrapeUrl`/endpoint config |
| TLS CA đúng? | Cert chain được trust? | CA/config review |
| TLS SAN/SNI đúng? | Server name phù hợp actual identity? | Cert SAN/`tls_config.server_name` |
| Cert còn hiệu lực? | NotBefore/NotAfter và rotation? | Cert metadata/secret version |
| mTLS client cert đúng? | Client cert/key và identity được endpoint cho phép? | Security owner evidence |
| Không tắt TLS verify? | `insecure_skip_verify` không được dùng để che lỗi? | Config/security review |
| Metrics path đúng? | `/metrics` hay `/actuator/prometheus`? | URL/GET status |
| Management port đúng? | Endpoint nằm trên app port hay management port? | App config/Service port |
| HTTP Host/Ingress rewrite? | Proxy route đúng upstream? | Proxy/Ingress config |
| Redirect/login? | Final URL/Content-Type có còn metrics? | HTTP trace đã redact |
| Basic Auth đúng? | Username/password file hợp lệ, quyền tối thiểu? | Auth config/secret reference |
| Bearer/OAuth2 đúng? | Token file/expiry/audience/scopes? | Identity owner review |
| Secrets mounted? | Key/namespace/volume/permission đúng? | Pod/Operator events |
| Không lộ credentials? | Không dump Authorization/password/token trong logs/tickets? | Access/privacy review |
| Parser format hợp lệ? | Exposition/OpenMetrics Content-Type và body đúng? | promtool/output review |
| HTTP 200 có business metric? | Metric names/labels đúng schema? | PromQL raw series |
| `sample_limit` có vượt? | Samples sau metric relabeling nằm trong budget? | Scrape metrics/lastError |
| Body size có vượt? | Uncompressed response nằm trong budget? | Body limit/status |
| Label count/length hợp lệ? | Không có nhãn động/too long? | Metric lint/lastError |
| Exporter performance? | CPU/RAM, TTFB, body transfer có headroom? | Exporter/process telemetry |
| Prometheus performance? | Pod không CPU-throttle/OOM; TSDB Head/WAL khỏe? | Self-monitoring |
| ServiceMonitor selected? | Prometheus CR selectors/namespace labels match? | CR/generated config |
| PodMonitor port semantics? | Pod container port name match? | Pod spec/PodMonitor |
| Relabeling đúng? | `__address__`/`__metrics_path__`/`__scheme__` không bị rewrite sai? | Discovered vs target labels |
| Metric relabeling an toàn? | Không drop mất critical business metrics? | Scrape raw vs query output |
| Config đã reload? | Source GitOps và runtime config đồng nhất? | `/api/v1/status/config`/reload metric |
| Multi-target exporter đúng? | `up` và `probe_success` được đọc riêng? | Blackbox/SNMP metrics |
| Missing target được cảnh báo? | Có inventory/expected-target logic? | Alert review |
| `up==0` là scrape alert? | Không gắn nhãn tự động “business outage”? | Alert descriptions/runbook |
| Alerts còn chạy? | Rule evaluation failures/missed iterations không tăng? | Prometheus rule metrics |
| Business metrics hồi phục? | Có samples mới, đúng units/labels, không stale? | PromQL/Grafana |
| Các replicas đều hồi phục? | Không chỉ một Prometheus replica/zone UP? | Cross-replica targets |
| Không tái phát? | Theo dõi nhiều scrape cycles và giờ cao điểm cần thiết? | Timeline/duration trend |
| Fix có rollback? | Manifest/Secret/cert/policy được version/owner phê duyệt? | Change log/PR |
| Regression test? | Có test path/auth/TLS/timeout/SD phù hợp? | CI/staging evidence |
| Báo cáo chính xác? | Không đánh dấu PASS cho bước chưa chạy? | Incident report |

### 21.1. Ma trận ưu tiên sửa lỗi

| Bằng chứng có sẵn | Nguyên nhân có thể nhất | Việc **không** nên làm |
| --- | --- | --- |
| `lookup ... no such host` | DNS name/Service/namespace | Tăng query timeout |
| `dial tcp ... refused` | Wrong port/no listener | Mở public API |
| `dial tcp ... timeout` | Policy/routing/firewall | Bỏ NetworkPolicy toàn cluster |
| `x509 unknown authority` | CA/trust chain | Tắt TLS verification |
| `x509 valid for X not Y` | SAN/SNI | Đổi server_name sang identity khác tùy tiện |
| HTTP 401 | Thiếu/sai token/password | In token vào ticket |
| HTTP 403 | ACL/mesh/RBAC/identity | Cấp quyền admin cho Prometheus |
| HTTP 404 | Path/management port/proxy | Tăng scrape timeout |
| HTTP 302 → HTML | SSO/login redirect | Coi HTTP 200 là metrics hợp lệ |
| `context deadline exceeded` | Phase chậm, exporter/proxy/network/CPU | Tăng timeout vượt interval |
| Parser error | Bad metrics exposition | Sửa mỗi PromQL query |
| Sample/body limit exceeded | Exporter quá nhiều samples/bytes | Tắt mọi limits ngay |
| Active Targets rỗng | SD/Operator/relabel | Chẩn đoán “target Active DOWN” |
| Blackbox `up=1`, `probe_success=0` | Destination unreachable/probe fail | Restart Prometheus vô cớ |
| `up=1`, business metric vắng | Instrumentation/metric relabel/name | Coi endpoint là app healthy |

### 21.2. Mẫu biên bản trực vận hành

```text
Incident: OBS-PROM-TARGET-DOWN
Priority: <P0/P1/P2 per incident policy>
Service: checkout-api
Module: OBSERVABILITY_METRICS_PROMETHEUS
Chapter: Xử lý sự cố
Lesson: Đích hiển thị DOWN do mạng, xác thực, đường dẫn hoặc thời gian chờ

Start time (UTC):
Detected by:
Affected Prometheus replicas/shards:
Affected job/instances/namespace/region:
Source GitOps revision:
Last deploy/Secret rotation/Policy change:

Active / Dropped / Absent:
Actual scrapeUrl:
lastError, lastScrape, lastScrapeDuration:
Observed up value / query labels:
Network vantage used:
DNS / TCP / TLS / HTTP test:
Auth + Secret reference checked:
Timeout phases:
ServiceMonitor/PodMonitor/generated config:
Exporter samples/limits:
Business metrics independent verification:

Hypothesis:
Evidence for/against:
Root cause:
Fix owner:
Security review:
Config diff / rollback:
After-fix target health and lastError:
After-fix business metrics/rule health:
Stability observation:
Post-incident preventive action:

DISCOVERY_CHECK: PASS/FAIL/NOT TESTED
NETWORK_CHECK: PASS/FAIL/NOT TESTED
AUTH_CHECK: PASS/FAIL/N/A/NOT TESTED
TLS_CHECK: PASS/FAIL/N/A/NOT TESTED
PATH_CHECK: PASS/FAIL/NOT TESTED
TIMEOUT_CHECK: PASS/FAIL/NOT TESTED
SCRAPE_CHECK: PASS/FAIL/NOT TESTED
DATA_QUERY_CHECK: PASS/FAIL/NOT TESTED
SECURITY_CHECK: PASS/FAIL/NOT TESTED
```

## 22. Tổng kết và tài liệu tham khảo

### 22.1. Mô hình tóm tắt: lỗi nằm ở tầng nào?

```text
          PROMETHEUS TARGET SCRAPE
                     │
      ┌──────────────┴─────────────────┐
      ▼                                ▼
Target không được tạo             Target Active
      │                                │
  Prometheus CR                         ▼
  ServiceMonitor/PodMonitor       URL thực (scrapeUrl)
  SD/Service/EndpointSlice              │
  target relabeling                      ▼
                                     DNS lookup
                                         │
                                     TCP connect
                                         │
                                    TLS (nếu https)
                                         │
                                  Auth / proxy / route
                                         │
                                  HTTP GET đúng path
                                         │
                                Response và status code
                                         │
                              Parse exposition và limits
                                         │
                                      TSDB
                                         │
                            up + business metrics + rules
```

### 22.2. Bảy nguyên tắc cần nhớ

1. **`up=0` không tự nghĩa ứng dụng đã chết.** Nó nói về một lần Prometheus scrape thất bại. `up=1` cũng không đảm bảo business metrics đầy đủ.
2. **Target Active DOWN khác target biến mất.** Với Active DOWN, bắt đầu từ `scrapeUrl/lastError`; với absent/dropped, bắt đầu từ discovery/Operator selectors/target relabeling.
3. **Chẩn đoán từ vantage point của Prometheus.** Laptop, debug Pod khác namespace hoặc Blackbox Exporter có thể có DNS/network/proxy/auth khác.
4. **Sửa đúng tầng.** DNS/TCP/NetworkPolicy khác 401/403, TLS CA/SAN, path 404, redirects, deadline và parser/limits. Không dùng một flag timeout để sửa tất cả.
5. **Giữ an toàn khi sửa.** Không tắt TLS verification, mở public `/metrics`, cấp auth admin, in Secret, hoặc disable NetworkPolicy toàn cluster để chữa một target.
6. **Kubernetes có nhiều lớp chọn target.** Prometheus CR chọn Monitor; Monitor chọn Service/Pod; Service/EndpointSlice định địa chỉ; relabeling định `scrapeUrl` cuối. Thiếu ở một lớp có thể khiến target **không có mặt**.
7. **Nghiệm thu đầy đủ mới đóng sự cố.** Target UP qua nhiều cycles, business metrics có mẫu mới, rules/alerts/dashboards đúng và security controls không suy yếu.

### 22.3. Cách đánh giá “đã xử lý xong”

Một báo cáo hoàn tất nên có đủ:

- **Bằng chứng ban đầu:** target/URL/lastError và timeline.
- **Root cause xác định được:** network/auth/path/TLS/timeout/parser/SD, không chỉ gọi chung “Prometheus lỗi”.
- **Bản sửa có ownership:** source GitOps/Operator/cert/Secret/exporter với quyền phù hợp.
- **Kết quả runtime:** health UP, samples mới, data freshness và rules healthy.
- **Bảo mật không suy yếu:** CA verify, least privilege, network segmentation và no-secret exposure.
- **Khả năng ngăn tái phát:** regression test, observable limit, exporter schema/cardinality budget và rollback.

### Tài liệu tham khảo chính thức

- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): semantics `up`, `scrape_duration_seconds`, `scrape_samples_scraped`, metrics scrape bổ sung.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets`, `activeTargets/droppedTargets`, `scrapeUrl`, `lastError`, status/config APIs.
- [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `metrics_path`, `scheme`, `scrape_timeout`, `sample_limit`, TLS/auth/proxy, relabeling và discovery.
- [Prometheus — Scrape configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): HTTP scrape fields và giới hạn.
- [Prometheus — HTTP client configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#http_config): Basic/Auth/OAuth2, TLS, proxy, redirects.
- [Prometheus — Relabeling configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `__address__`, `__scheme__`, `__metrics_path__`, target relabeling.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label identity, lựa chọn labels và cardinality.
- [Prometheus — Multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): Blackbox/SNMP-style exporter và `up` vs `probe_success`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vectors, staleness và selector semantics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `avg_over_time`, `min_over_time`, window semantics.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels/annotations, alert evaluation states.
- [Prometheus — promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `check metrics` và service-discovery diagnostics.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): quyền truy cập endpoints, data exposure và network trust.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor`/`PodMonitor`, `port/targetPort`, `path/scheme/scrapeTimeout`, TLS/auth Secret selectors.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): chọn đối tượng, generated configuration và reconciliation.
- [Kubernetes — Services, load balancing, and networking](https://kubernetes.io/docs/concepts/services-networking/service/): Services, port/targetPort và endpoint routing.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): endpoint discovery, addresses, port và conditions.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress isolation, selectors và CNI behavior.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): namespace-qualified names, DNS records và search domains.
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/): Service selectors, Pod readiness/EndpointSlice và network diagnosis.
- [Spring Boot — Actuator Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus): đường công bố metrics từ Micrometer và management endpoint configuration.
