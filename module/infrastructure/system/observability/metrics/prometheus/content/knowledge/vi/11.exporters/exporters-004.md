# Blackbox Exporter để thăm dò khả năng truy cập từ bên ngoài

Một ứng dụng có thể báo **CPU, RAM, số request và lỗi nội bộ đều bình thường** nhưng người dùng vẫn không truy cập được vì DNS sai, chứng chỉ TLS hết hạn, reverse proxy trả 502, tường lửa chặn kết nối hoặc một tuyến mạng bên ngoài bị lỗi. Các metrics do ứng dụng tự xuất qua `/metrics` thường không nhìn thấy đầy đủ những sự cố ở **đường đi từ phía khách hàng**. **Prometheus Blackbox Exporter** bổ sung góc nhìn đó bằng cách chủ động thực hiện phép thử từ một vị trí mạng xác định rồi xuất kết quả dưới dạng metrics cho Prometheus.

Bài học thuộc chương **Exporter** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Trọng tâm là triển khai và vận hành Blackbox Exporter để kiểm tra HTTP/HTTPS, TCP, DNS và ICMP; kết nối Prometheus thông qua scrape, service discovery/relabeling; xây dựng truy vấn PromQL, recording/alerting rules, dashboard Grafana; đồng thời nhận biết giới hạn về mạng, bảo mật, cardinality và tỷ lệ thành công của probes.

**Cảnh báo về thuật ngữ “từ bên ngoài”:** Blackbox Exporter kiểm tra **từ nơi chính nó chạy**, không phải từ vị trí bất kỳ của người dùng. Nếu exporter cùng host/cùng VPC với backend, phép thử thường chỉ phản ánh đường truy cập nội bộ. Muốn giám sát từ Internet, hãy đặt **probe agent/exporter tại một mạng ngoài hạ tầng dịch vụ** hoặc nhiều vùng mạng độc lập, đồng thời bảo vệ giao diện `/probe` khỏi người không được phép truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mô hình **blackbox** và điểm khác biệt với whitebox monitoring qua metrics của ứng dụng.
2. Phân biệt `/metrics` của Blackbox Exporter và `/probe` chạy phép thăm dò tới target thực.
3. Viết `blackbox.yml` định nghĩa các `modules` cho HTTP/HTTPS, TCP, DNS và ICMP.
4. Cấu hình `prometheus.yml` với `metrics_path: /probe`, `params.module` và bộ ba relabel `__address__ → __param_target → instance` để theo dõi nhiều URL.
5. Đọc đúng `up`, `probe_success`, `probe_duration_seconds`, HTTP status, thời gian các giai đoạn và thời hạn chứng chỉ.
6. Xây dashboard, alert cho mất khả dụng, lỗi scrape exporter, chứng chỉ sắp hết hạn và tỷ lệ probe thành công.
7. Chẩn đoán lỗi DNS, TCP, TLS, HTTP, redirect, IPv4/IPv6, timeout, quyền ICMP và sai vị trí mạng của probe.
8. Thiết kế triển khai an toàn, tránh biến exporter thành công cụ gửi request tùy ý tới hệ thống nội bộ.

## 2. Blackbox và whitebox trả lời hai câu hỏi khác nhau

| Kiểu giám sát | Nguồn dữ liệu | Câu hỏi có thể trả lời |
|---|---|---|
| **Whitebox** | Ứng dụng, process, Node Exporter hoặc exporter chuyên biệt công bố metrics nội bộ | Request/s, error rate, memory, số job backlog, độ trễ xử lý trong service |
| **Blackbox** | Một probe gửi kết nối hoặc yêu cầu tới **địa chỉ được giám sát** | Từ điểm thăm dò này, HTTP có trả đúng trạng thái không? Kết nối TCP có mở không? DNS có trả lời đúng không? TLS còn hợp lệ không? |

**Ví dụ:** service checkout có `up{job="checkout"}=1` và error rate thấp, nhưng Blackbox HTTP từ một datacenter bên ngoài báo `probe_success=0` vì public DNS đang trỏ tới load balancer cũ. Hai quan sát không mâu thuẫn: Prometheus scrape thành công **endpoint metrics nội bộ**, trong khi người dùng có thể không vào được **public endpoint**.

Blackbox Exporter là **multi-target exporter**: một exporter duy nhất có thể thăm dò nhiều target. Nó khác Node Exporter vì **không cần cài trên chính server bị quan sát**. Prometheus yêu cầu exporter kiểm tra một URL/host cụ thể; exporter kết nối đến target, tổng hợp kết quả và trả về exposition metrics.

```mermaid
flowchart LR
    P["Prometheus Server"] -->|"GET /probe?module=http_2xx&target=..."| B["Blackbox Exporter<br/>đặt tại probe vantage"]
    B -->|"DNS, TCP, TLS, HTTP"| LB["Public DNS / CDN / LB"]
    LB --> APP["Ứng dụng checkout"]
    B -->|"probe_success, duration, status..."| P
    P --> T["TSDB + Rules"]
    T --> G["Grafana / Alertmanager"]
    P -->|"GET /metrics"| BM["Chính exporter<br/>runtime metrics"]
```

Đường `GET /metrics` cuối sơ đồ chỉ là scrape **metrics vận hành của exporter**. Đường `GET /probe` mới thực hiện phép kiểm tra bên ngoài. Trong thực tế, Prometheus có thể nằm ở mạng khác, còn Blackbox Exporter ở mạng công cộng; Prometheus vẫn cần truy cập an toàn được cổng HTTP của exporter.

## 3. “Bên ngoài” phải được định nghĩa theo đường mạng

Kết quả probe chịu ảnh hưởng của vị trí cài đặt, DNS resolver, tuyến mạng, egress IP, proxy, firewall, IPv4/IPv6 và điểm cuối được chọn sau DNS/CDN.

| Vị trí exporter | Điều quan sát được | Điều **không thể suy ra** |
|---|---|---|
| Cùng Pod/host với ứng dụng | Endpoint ngay trên host hoặc localhost | Người dùng Internet truy cập thành công |
| Cùng Kubernetes cluster/VPC | Mạng nội bộ, service DNS hoặc ingress nội bộ | Public DNS, Internet routing và edge certificate chắc chắn ổn |
| Một VM ở mạng/vùng khác | Đường từ VM đó qua các trung gian tới endpoint | Mọi ISP, mọi quốc gia hoặc cả IPv4 và IPv6 đều thành công |
| Nhiều probe agents ở các vùng/ISP khác nhau | Sự khác biệt theo từng vị trí, tuyến và DNS | Trải nghiệm đầy đủ của trình duyệt có JavaScript, cookie và phiên đăng nhập |

**Thiết kế thực tế:** với một API công cộng, nên giám sát ít nhất **một URL công khai thực sự**, ví dụ `https://shop.example.org/health/ready`, từ một địa điểm có đường mạng khác mạng backend. Khi cần phân biệt outage toàn cầu với outage cục bộ, triển khai **nhiều exporter ở các vùng độc lập**, gắn nhãn `probe_region`/`probe_site` được quản lý chặt, rồi tổng hợp theo vùng.

Blackbox HTTP thường kiểm tra giao thức và một số nội dung response; nó **không chạy cả trình duyệt, JavaScript hoặc luồng đăng nhập phức tạp**. Nếu cần synthetic user journey (đăng nhập, giỏ hàng, thanh toán), cần công cụ synthetic transaction phù hợp bên cạnh các probe cơ bản.

## 4. Các giao thức mà Blackbox Exporter hỗ trợ

| Prober | Target mẫu | Kiểm tra chính | Lưu ý |
|---|---|---|---|
| `http` (HTTP/HTTPS) | `https://shop.example.org/ready` | Kết nối, TLS, status code, redirect, header, nội dung body | Có thể bật điều kiện bắt buộc HTTPS hoặc kiểm body; mặc định status **2xx** được coi là hợp lệ |
| `tcp` | `db-gateway.example.org:5432` | Khả năng bắt tay TCP; tùy cấu hình có thể gửi/đọc bytes và TLS | TCP connect thành công **không chứng minh** ứng dụng phía sau xử lý truy vấn được |
| `dns` | `resolver.example.org:53` | Truy vấn DNS `query_name`/`query_type` tại DNS server đích | Phân biệt **DNS server** ở `target` và **tên muốn hỏi** trong module |
| `icmp` | `203.0.113.10` | Khả năng nhận ICMP Echo Reply | Cần quyền socket phù hợp; ICMP bị chặn không đồng nghĩa HTTPS hỏng |
| `grpc` | `grpc.example.org:443` | gRPC health checking theo giao thức tương ứng | Yêu cầu phía dịch vụ cung cấp health protocol |

Đây là các khả năng phổ biến; các phiên bản mới còn có prober khác như Unix socket/WebSocket. Không giả định mọi cài đặt, container hoặc hệ điều hành đều cho phép tất cả giao thức. Tham chiếu cấu hình của **đúng phiên bản** exporter trước khi bật module.

### Ví dụ giải thích một tình huống

- HTTP `probe_success=0` và TCP tới cùng host:443 thành công: có thể kết nối đến cổng nhưng TLS, HTTP status, redirect hoặc nội dung response không đạt điều kiện.
- DNS probe có `probe_success=0` nhưng HTTP vẫn thành công qua một IP: server DNS được chỉ định có thể lỗi trong khi cache/đường phân giải khác vẫn dùng được.
- ICMP probe thất bại nhưng HTTPS vẫn thành công: thiết bị đích có thể chặn echo, hoặc exporter thiếu quyền ICMP.

**Nguyên tắc:** một probe xác nhận **một điều kiện và một hướng kết nối cụ thể**; không dùng một tín hiệu duy nhất làm chứng minh “toàn hệ thống khỏe”.

## 5. Tạo `blackbox.yml` và định nghĩa modules

Blackbox Exporter đọc cấu hình modules từ file YAML riêng, ví dụ `/etc/blackbox_exporter/blackbox.yml`. Tên module là tên bạn gửi trong query parameter `module` khi scrape `/probe`.

```yaml
modules:
  http_2xx:
    prober: http
    timeout: 8s
    http:
      method: GET
      valid_status_codes: []
      follow_redirects: true
      preferred_ip_protocol: ip4
      ip_protocol_fallback: true

  https_strict_200:
    prober: http
    timeout: 8s
    http:
      method: GET
      valid_status_codes: [200]
      follow_redirects: false
      fail_if_not_ssl: true
      preferred_ip_protocol: ip4

  tcp_connect:
    prober: tcp
    timeout: 5s

  dns_a:
    prober: dns
    timeout: 5s
    dns:
      query_name: shop.example.org
      query_type: A
      valid_rcodes: [NOERROR]

  icmp:
    prober: icmp
    timeout: 5s
```

**Các giải thích quan trọng:**

- `valid_status_codes: []` với `http` nghĩa là chấp nhận **mọi HTTP 2xx** theo mặc định, không có nghĩa chấp nhận mọi status. `valid_status_codes: [200]` yêu cầu chính xác 200.
- `follow_redirects: true` cho phép theo chuỗi redirect; một HTTP 301/302 ban đầu có thể dẫn đến 200 cuối và thành công. `follow_redirects: false` dùng khi cần quan sát redirect là sự kiện riêng, kết hợp `valid_status_codes` tương ứng.
- `fail_if_not_ssl: true` yêu cầu kết nối HTTPS/TLS, nhưng không thay thế kiểm tra certificate chain, hostname và kết quả HTTP. Không bật `tls_config.insecure_skip_verify: true` để che lỗi chứng chỉ.
- `preferred_ip_protocol: ip4` với `ip_protocol_fallback: true` ưu tiên IPv4 nhưng vẫn có thể thử họ địa chỉ khác theo logic của exporter. Khi cần **kiểm tra IPv4 và IPv6 riêng biệt**, tạo modules/targets tách biệt với `ip_protocol_fallback: false`.
- `timeout` ở module giới hạn thời gian cho phép thực hiện probe; giới hạn thực tế còn bị ảnh hưởng bởi `scrape_timeout` của Prometheus và overhead mạng.
- `dns.query_name` là **tên miền sẽ truy vấn**; đối với module `dns_a`, query được gửi đến DNS server do `target` cung cấp.
- `icmp` cần quyền vận hành hệ thống phù hợp. Nếu pod/container không có quyền ICMP, việc cấu hình đúng YAML vẫn có thể thất bại.

Đây là **tập module do bạn tự định nghĩa**. Tên `http_2xx`, `https_strict_200`, `tcp_connect`, `dns_a` không phải các keyword bắt buộc của exporter; `prober` và nội dung từng module mới xác định hành vi. Nếu dùng cấu hình mặc định đóng gói cùng binary/container, hãy xem các modules hiện có trước khi tham chiếu tên.

### Module HTTP có thể kiểm tra nội dung

Một status `200` không đảm bảo ứng dụng hoạt động đúng: reverse proxy có thể trả trang lỗi tĩnh kèm 200. Module sau kiểm tra cả một chuỗi ổn định do endpoint health của ứng dụng trả:

```yaml
modules:
  checkout_ready:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: [200]
      fail_if_body_not_matches_regexp:
        - '"status":"ok"'
```

Chỉ dùng ví dụ khi response chứa chính xác chuỗi JSON `"status":"ok"` theo định dạng không đổi. Nếu server format JSON có khoảng trắng hoặc khác thứ tự, regex có thể báo fail sai; cần viết điều kiện phù hợp hoặc dùng JSON/CEL validation khi phiên bản exporter hỗ trợ. Hãy chọn endpoint health có contract rõ, response nhỏ, không chứa dữ liệu cá nhân hoặc secrets.

## 6. Chạy exporter và kiểm tra thủ công trước khi nối Prometheus

Tải binary phù hợp với OS/kiến trúc từ trang phát hành chính thức của dự án. Ghi lại phiên bản và xác minh checksum, sau đó chạy trên lab:

```bash
./blackbox_exporter --version
./blackbox_exporter \
  --config.file=./blackbox.yml \
  --web.listen-address=127.0.0.1:9115
```

Địa chỉ `127.0.0.1:9115` chỉ phục vụ trên máy thử nghiệm; nếu Prometheus chạy trên máy khác, cần bố trí kết nối bảo mật hoặc cấu hình listener thích hợp. **Không mở `/probe` công khai ra Internet**, vì exporter có thể được yêu cầu gửi kết nối đến địa chỉ bất kỳ mà người dùng cung cấp.

### Kiểm tra hai endpoint hoàn toàn khác nhau

```bash
# Whitebox: xem metrics nội bộ của chính Blackbox Exporter.
curl --fail --silent --show-error \
  http://127.0.0.1:9115/metrics

# Blackbox: yêu cầu exporter thực hiện HTTP probe tới URL khác.
curl --fail --silent --show-error --get \
  --data-urlencode 'module=http_2xx' \
  --data-urlencode 'target=https://shop.example.org/ready' \
  'http://127.0.0.1:9115/probe'
```

`shop.example.org` là hostname minh họa; cần thay bằng **endpoint được phép kiểm tra** có tồn tại trong lab. `curl --data-urlencode` tự encode URL đích; đừng tự encode `https://...` rồi encode lần nữa.

Kết quả `/probe` xuất dạng metrics, ví dụ:

```text
# TYPE probe_success gauge
probe_success 1
# TYPE probe_duration_seconds gauge
probe_duration_seconds 0.142
# TYPE probe_http_status_code gauge
probe_http_status_code 200
```

Giá trị chỉ là ví dụ, không phải bảo đảm. Một probe **thất bại** có thể vẫn trả response HTTP 200 từ exporter, với `probe_success 0`. Chỉ dựa vào HTTP status của `GET /probe` để kết luận URL đích thành công là **sai**; phải đọc `probe_success` và metrics chi tiết.

### Bật thông tin debug khi probe gặp lỗi

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'module=http_2xx' \
  --data-urlencode 'target=https://shop.example.org/ready' \
  --data-urlencode 'debug=true' \
  'http://127.0.0.1:9115/probe'
```

`debug=true` trả thêm log/chi tiết từng bước probe trong response để điều tra DNS, kết nối, TLS, redirects và HTTP status. Chỉ dùng khi được phép và bảo vệ truy cập, vì URL, headers hoặc thông tin đích có thể lộ trong output debug. Log ứng dụng exporter cũng hữu ích, nhưng không phải mọi thông tin lỗi probe đều nằm trong log vận hành mặc định.

## 7. Cấu hình `prometheus.yml` với multi-target relabeling

Để Prometheus thăm dò nhiều URL qua **một** Blackbox Exporter, sử dụng mẫu chính thức:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  # Metrics về tiến trình và hoạt động của chính Blackbox Exporter.
  - job_name: blackbox_exporter
    metrics_path: /metrics
    static_configs:
      - targets: ["blackbox-exporter:9115"]

  # Kết quả probe của các URL cần giám sát.
  - job_name: public_http_probe
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://shop.example.org/ready
          - https://api.example.org/health
        labels:
          probe_site: external-vm-1

    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

**Giả định:** `blackbox-exporter:9115` là hostname/port **từ góc nhìn mạng của Prometheus**; exporter chạy ở vị trí đã được chọn làm external vantage. Hai URL đích là placeholder, phải thay bằng endpoint được giám sát thật. `probe_site` là nhãn hữu hạn do người vận hành đặt và phải phản ánh chính xác vị trí exporter, không chỉ tên ngẫu nhiên.

### Vì sao lại có full URL trong targets?

Trong job Blackbox, giá trị ban đầu ở `static_configs.targets` là **URL cần kiểm tra**, nhưng nó sẽ **được biến thành query parameter** trước khi Prometheus thực hiện HTTP scrape:

| Thời điểm | `__address__` | `__param_target` | `instance` |
|---|---|---|---|
| Sau static discovery | `https://shop.example.org/ready` | Chưa có | Chưa có (nếu không tự khai báo) |
| Sau rule thứ nhất | URL đích ban đầu | URL đích ban đầu | Chưa có |
| Sau rule thứ hai | URL đích ban đầu | URL đích ban đầu | URL đích ban đầu |
| Sau rule thứ ba | `blackbox-exporter:9115` | URL đích ban đầu | URL đích ban đầu |

URL Prometheus **thực sự scrape** có dạng:

```text
http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fshop.example.org%2Fready
```

Ở đây **Prometheus → Blackbox Exporter** là HTTP (theo `scheme` của scrape job), còn **Blackbox Exporter → website** là HTTPS (theo `target`). Đừng nhầm hai kết nối hoặc cho rằng đặt `scheme: https` ở Prometheus sẽ đổi giao thức probe tới website. Nếu exporter có TLS cho giao diện `/probe` thì riêng scrape job có thể cần `scheme: https` và auth/TLS phù hợp.

### Tại sao phải đặt nhãn instance trước khi rewrite?

Nếu bỏ rule sao chép `__param_target` thành `instance`, Prometheus có thể mặc định đặt `instance` theo **địa chỉ exporter**. Khi đó các URL khác nhau khó phân biệt trong query hoặc thậm chí va chạm danh tính series nếu tập nhãn còn lại giống nhau. Đặt `instance` là URL cần giám sát giúp:

- Mỗi URL có series riêng, chẳng hạn `probe_success{job="public_http_probe",instance="https://shop.example.org/ready"}`.
- Dashboard và alert chỉ rõ endpoint hỏng.
- Không phụ thuộc nhãn nội bộ `__param_target` vì nhãn bắt đầu bằng `__` không được giữ làm labels công khai sau target relabeling.

Tuy nhiên, **URL là một nhãn có thể biến động**. Nếu danh sách chứa URL có user ID, request ID hoặc token, cardinality và rủi ro rò rỉ tăng rất mạnh. Chỉ dùng tập endpoint kiểm tra **hữu hạn, được duyệt và có tên ổn định**; có thể đặt nhãn `target_name`/`service` riêng để dashboard dễ đọc.

## 8. Nhiều giao thức hoặc modules: một job hay nhiều job?

Để kiểm tra HTTP và TCP có các điều kiện khác nhau, có hai phương án:

1. **Tách job**, mỗi job có `metrics_path: /probe` và `params.module` riêng. Cách này đơn giản, dễ áp dụng timeout và nhãn.
2. **Một job, nhiều nhóm static_configs** với nhãn `probe_module` và rule tạo `__param_module`; phù hợp khi cần quản lý nhiều loại probe trong cùng mô hình discovery.

Ví dụ dùng một job cho HTTP và ICMP:

```yaml
scrape_configs:
  - job_name: blackbox_mixed
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - https://shop.example.org/ready
        labels:
          probe_module: http_2xx
      - targets:
          - 203.0.113.10
        labels:
          probe_module: icmp

    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - source_labels: [probe_module]
        target_label: __param_module
      - target_label: __address__
        replacement: blackbox-exporter:9115
```

`203.0.113.10` là IP thuộc dải tài liệu (không phải đích cần probe ngoài đời); thay bằng địa chỉ **được phép kiểm tra**. Tên `probe_module` là nhãn thông thường, giúp người vận hành giữ thông tin module trên các samples. `__param_module` là nhãn nội bộ để tạo query `module=icmp` hoặc `module=http_2xx`.

**Bảo đảm phân biệt danh tính:** nếu bạn probe **cùng một URL bằng hai modules** trong cùng job, cần giữ một label phân biệt modules (ví dụ `probe_module`) trên samples; nếu không, các series `probe_success` của hai phép đo có thể có cùng `job`/`instance`, gây va chạm hoặc kết quả không xác định.

## 9. Các metric quan trọng và cách đọc đúng

| Metric | Loại | Ý nghĩa và giới hạn |
|---|---|---|
| `up{job="public_http_probe"}` | Gauge do Prometheus tạo | Có scrape **Blackbox Exporter /probe** thành công không; không trực tiếp nói đích website đạt điều kiện |
| `probe_success` | Gauge | `1` nếu probe đạt điều kiện module; `0` nếu thất bại |
| `probe_duration_seconds` | Gauge | Thời gian **một lần probe** của exporter tính bằng giây |
| `probe_http_status_code` | Gauge | HTTP status quan sát được nếu đã nhận response; không phải tỷ lệ lỗi |
| `probe_http_redirects` | Gauge | Số redirect mà probe theo, nếu áp dụng |
| `probe_http_duration_seconds{phase="..."}` | Gauge theo pha | Đo các pha HTTP như DNS resolve, TCP connect, TLS, processing/transfer tùy phiên bản |
| `probe_ssl_earliest_cert_expiry` | Gauge Unix timestamp | Thời điểm hết hạn sớm nhất của chứng chỉ TLS quan sát được; thường dùng để cảnh báo sắp hết hạn |
| `probe_ip_protocol` | Gauge | Phản ánh họ địa chỉ được chọn, giúp điều tra IPv4/IPv6 |
| `probe_dns_lookup_time_seconds` | Gauge | Thời gian phân giải DNS của probe, nếu prober có xuất metric |

**Một cặp dễ nhầm:**

```text
up{job="public_http_probe",instance="https://shop.example.org/ready"} 1
probe_success{job="public_http_probe",instance="https://shop.example.org/ready"} 0
```

Điều này có nghĩa Prometheus **vẫn lấy được response metrics từ Blackbox Exporter**, nhưng exporter **không kiểm tra thành công URL đích**. Ví dụ DNS NXDOMAIN, TLS certificate lỗi, HTTP 500 hoặc điều kiện body không khớp đều có thể tạo kết quả như vậy.

Nếu `up=0`, scrape không thành công nên `probe_success` cho lần đó có thể **không có sample mới**. Một alert chỉ dựa trên `probe_success==0` có thể **không phát hiện** lỗi exporter/network giữa Prometheus và exporter. Cần theo dõi cả `up` và việc thiếu target.

### Phân tích thời gian probe

`probe_duration_seconds` là giá trị **của lần probe gần nhất**, không phải Counter tăng tích lũy; không dùng `rate(probe_duration_seconds[5m])` để gọi là latency/s. Cần quan sát phân phối qua các lượt probe bằng `avg_over_time` và `max_over_time`:

```promql
avg_over_time(probe_duration_seconds{job="public_http_probe"}[15m])
```

```promql
max_over_time(probe_duration_seconds{job="public_http_probe"}[1h])
```

Những thống kê này dựa trên **các lần probe đã được scrape**, không phải từng request của người dùng. Khi tải người dùng tăng, phải đo latency ứng dụng qua Histogram tại service nếu muốn p95 trải nghiệm request thực; trung bình/max synthetic probes không thay thế phân phối latency production.

## 10. Truy vấn PromQL cho dashboard Grafana

### 10.1. Tình trạng endpoint theo vị trí probe

```promql
probe_success{job="public_http_probe"}
```

Khi có nhiều `probe_site`:

```promql
min by (instance) (
  probe_success{job="public_http_probe"}
)
```

`min` trả `0` nếu **bất kỳ site nào đang có sample `0`**, nhưng **bỏ qua site thiếu dữ liệu** vì không có sample để tổng hợp. Đừng dùng phép tính đó làm bằng chứng tất cả các site đều khỏe; cần kiểm tra expected inventory và `up` của từng probe site.

### 10.2. Tỷ lệ probe thành công trong cửa sổ

```promql
100 * avg_over_time(
  probe_success{job="public_http_probe"}[1h]
)
```

Giả sử scrape đều đặn mỗi 30 giây và mọi lần đều có `probe_success`, phép tính này gần với **phần trăm lần probe thành công** trong một giờ. Nó **không phải uptime tuyệt đối của người dùng**: các lần scrape bị thiếu, exporter mất kết nối và khoảng thời gian không được lấy mẫu có thể làm mẫu số không còn phản ánh toàn bộ kỳ vọng. Nếu đưa vào SLO, phải nêu rõ mẫu số, chính sách xử lý missing data và vùng vantage được tính.

### 10.3. Độ trễ và HTTP status

```promql
probe_duration_seconds{job="public_http_probe"}
```

```promql
probe_http_status_code{job="public_http_probe"}
```

Có thể vẽ `probe_http_duration_seconds` theo `phase` nếu phiên bản exporter cung cấp nhãn đó, để xác định thời gian cao ở DNS, connect, TLS hay response. Không kết luận các pha cộng lại **chính xác tuyệt đối** bằng tổng duration; phải đối chiếu ngữ nghĩa từng phase và overhead.

### 10.4. Chứng chỉ TLS còn bao nhiêu ngày?

```promql
(probe_ssl_earliest_cert_expiry{job="public_http_probe"} - time())
/
86400
```

`time()` trả Unix timestamp tính bằng giây, nên kết quả là số ngày đến thời điểm hết hạn được exporter quan sát. Phép đo này chỉ có khi probe thực hiện TLS và exporter có đủ thông tin chứng chỉ. Nếu probe không đến được giai đoạn TLS, series expiry có thể không có hoặc không được cập nhật; cần alert riêng cho `probe_success` và scrape missing.

## 11. Alerting rules: tách lỗi website và lỗi exporter

Ví dụ rules Prometheus (ngưỡng chỉ minh họa, thay theo SLA/SLO thực tế):

```yaml
groups:
  - name: public-endpoint-probes
    interval: 30s
    rules:
      - alert: PublicEndpointProbeFailed
        expr: probe_success{job="public_http_probe"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Probe thất bại: {{ $labels.instance }}"
          description: "Probe từ {{ $labels.probe_site }} không đạt điều kiện."

      - alert: BlackboxExporterScrapeFailed
        expr: up{job="public_http_probe"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được Blackbox Exporter cho {{ $labels.instance }}"

      - alert: PublicEndpointCertificateExpiresSoon
        expr: |
          (probe_ssl_earliest_cert_expiry{job="public_http_probe"} - time())
          < 14 * 24 * 3600
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Chứng chỉ của {{ $labels.instance }} còn dưới 14 ngày"
```

**Đọc đúng logic:**

- `PublicEndpointProbeFailed` phát hiện exporter đã trả metrics nhưng điều kiện kiểm tra endpoint **không đạt**.
- `BlackboxExporterScrapeFailed` phát hiện đường **Prometheus → exporter** không lấy được metrics; sự cố này có thể không tạo `probe_success=0`.
- `PublicEndpointCertificateExpiresSoon` có thể không có dữ liệu khi TLS handshake thất bại, một target bị xóa khỏi cấu hình hoặc exporter không xuất metric TLS. Đây là lý do phải ghép cảnh báo expiry với probe status, scrape status và kiểm soát inventory.
- `for: 2m` cần đủ nhiều lần probe để giảm báo động do mạng chập chờn; không đặt quá dài nếu yêu cầu phát hiện outage nhanh.
- Với nhiều vị trí probe, có thể chọn cảnh báo theo từng site hoặc chỉ page khi nhiều site đồng thời lỗi. Phải kiểm soát việc **thiếu dữ liệu của một site** trước khi tổng hợp `min()`/`sum()`.

Một target **biến mất khỏi service discovery hoặc bị target relabeling loại bỏ** sẽ không còn series `up` hiện hành; `up==0` không tự phát hiện trường hợp đó. Có thể dùng `absent(up{job="public_http_probe"})` để phát hiện **toàn bộ job không còn series**, nhưng muốn phát hiện thiếu riêng một endpoint/site phải có danh sách target kỳ vọng hoặc hệ thống kiểm kê độc lập.

Kiểm tra cú pháp rules:

```bash
promtool check rules blackbox-alerts.yml
```

`promtool` không thể xác nhận ngưỡng là phù hợp hoặc series thật tồn tại. Trước khi kích hoạt alert page, thử queries với các tình huống probe thành công, HTTP lỗi, exporter không reachable, mất một target và mất cả job.

## 12. Chẩn đoán lỗi: từ DNS đến HTTP

| Tín hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `up=0` với job `public_http_probe` | Prometheus không kết nối được exporter, path/module sai, exporter lỗi | Kiểm tra `/targets`, `scrapeUrl`, mạng từ Prometheus tới port 9115, log exporter |
| `up=1`, `probe_success=0`, không có status code | DNS/TCP/TLS thất bại trước khi nhận HTTP response | Chạy `debug=true`, xem log và phase metrics |
| HTTP `401/403` | Auth/ACL/identity hoặc WAF/CDN chặn vantage | Dùng health endpoint được cấp quyền; không đưa token lên URL |
| HTTP `404` | Sai path, ingress/rewrite rule, app không cung cấp route | Xem URL thực tế và route tại reverse proxy |
| HTTP `500/502/503` | Backend, load balancer, reverse proxy hoặc upstream lỗi | Đối chiếu logs/whitebox metrics và trace của service |
| Chứng chỉ lỗi, certificate expired | Cert hết hạn, CA không tin cậy, SNI/SAN mismatch, chain lỗi | Thử từ máy exporter, xác minh chain/hostname, không tắt verify |
| HTTP 301/302 nhưng probe vẫn thành công | Module mặc định theo redirects tới response 2xx | Xem `probe_http_redirects`, dùng module không theo redirect nếu muốn kiểm tra canonical URL |
| IPv4 hoạt động, IPv6 lỗi thất thường | DNS dual-stack, đường IPv6, IP family được chọn | Dùng modules tách IPv4/IPv6, `ip_protocol_fallback: false` |
| ICMP `probe_success=0` trong container | Thiếu quyền raw socket/ping socket hoặc mạng chặn ICMP | Kiểm tra quyền/kernel capability, policy mạng; đừng chạy root nếu chưa cần |
| DNS probe thất bại | DNS server tại `target` không truy cập được, query_name/type hoặc answer sai | Xác định DNS server và câu hỏi cụ thể; kiểm tra UDP/TCP port 53 |
| TCP `probe_success=1` nhưng ứng dụng lỗi | Chỉ bắt tay TCP thành công; application layer hỏng | Thêm probe HTTP/gRPC phù hợp và metrics từ ứng dụng |
| Probe duration cao | Resolver chậm, TCP connect, TLS, server processing hoặc redirect | Phân tích phase metrics và request từ cùng vantage |
| Cả một vùng probe lỗi, vùng khác bình thường | Egress/ISP/route/DNS của vantage, geofencing | So kết quả theo `probe_site`, nguồn DNS/egress IP và log mạng |

### Một quy trình debug ngắn

1. **Kiểm tra đúng URL/target:** xem `/api/v1/targets?state=active` của Prometheus, trường `scrapeUrl` phải trỏ tới exporter `/probe` với đủ `target` và `module`.
2. **Kiểm tra exporter:** `curl http://exporter:9115/metrics` từ môi trường Prometheus và xem `up{job="blackbox_exporter"}`.
3. **Probe thủ công:** `curl --get --data-urlencode ... /probe`, thêm `debug=true` để xem lý do thất bại.
4. **Kiểm tra từ đúng vantage:** thử DNS, `curl` hoặc `openssl s_client` **trên máy/container exporter**, không chỉ trên laptop hoặc server ứng dụng.
5. **Đối chiếu layers:** status code, timeouts, TLS, redirect, DNS lookup, HTTP body condition; xác minh module thực sự được nạp.
6. **Kiểm tra PromQL:** `probe_success`, `up`, duration, `probe_ssl_earliest_cert_expiry` và presence của các label `instance`/`probe_site`.
7. **Đánh giá phạm vi:** một URL, một site, một ISP hay tất cả; so với whitebox metrics để xác định root cause.

## 13. IPv4, IPv6, DNS và “một probe không phải toàn bộ Internet”

Blackbox Exporter giải tên host mỗi lần thực hiện probe theo resolver của môi trường nó chạy. Khi DNS trả nhiều địa chỉ IPv4/IPv6, một probe chọn **một địa chỉ** theo logic `preferred_ip_protocol` và `ip_protocol_fallback`; nó không có chiến lược đua nhiều kết nối “happy eyeballs” như một số browser.

Ví dụ kiểm tra độc lập hai họ địa chỉ:

```yaml
modules:
  http_ipv4:
    prober: http
    http:
      preferred_ip_protocol: ip4
      ip_protocol_fallback: false

  http_ipv6:
    prober: http
    http:
      preferred_ip_protocol: ip6
      ip_protocol_fallback: false
```

Thực thi hai probes trên cùng URL, nhưng **đặt label `probe_module` khác nhau** để không va chạm series khi Prometheus scrape. Nếu DNS không có AAAA hoặc vantage không có đường IPv6, module IPv6 thất bại như dự kiến; điều này có thể phản ánh mức độ sẵn sàng của IPv6 mà người dùng ở mạng IPv4 không gặp.

Các hệ thống có CDN hoặc geo-routing có thể trả IP khác nhau theo vị trí DNS resolver. Kiểm tra nhiều vantage giúp phát hiện sự cố theo vùng, nhưng mỗi lần probe vẫn chỉ là **một quan sát rời rạc**; không được suy ra 100% Internet đã hoạt động từ một `probe_success=1`.

## 14. Bảo mật: không biến exporter thành một proxy tùy ý

Blackbox Exporter có khả năng gửi request tới **bất kỳ target nào người gọi cung cấp** trong `/probe`. Nếu công khai cổng 9115, kẻ không có quyền có thể yêu cầu nó probe địa chỉ nội bộ, metadata service hoặc hệ thống khác. Đây là rủi ro kiểu **server-side request forgery (SSRF)**.

Áp dụng các biện pháp:

1. **Không expose `/probe` ra Internet công khai.** Đặt trong mạng giám sát, giới hạn nguồn truy cập bằng firewall/security group/network policy.
2. Nếu cần truy cập xuyên mạng, dùng mTLS/TLS hoặc xác thực HTTP qua `--web.config.file` theo exporter-toolkit, hay reverse proxy có auth; bảo đảm bảo vệ cả `/probe` và `/metrics`.
3. **Hạn chế egress** của máy/container exporter tới những destination cần probe; cân nhắc DNS, private CIDR, metadata IP và port nhạy cảm. Giới hạn ở ứng dụng/gateway khi có khả năng.
4. Dùng service account không có đặc quyền; với ICMP cấp **quyền tối thiểu** theo kernel (ping group range hoặc `CAP_NET_RAW` khi cần), không chạy toàn bộ exporter bằng root mặc định.
5. Không đặt URL có password/token trong `static_configs.targets`, `__param_target` hoặc metric labels; chúng có thể xuất hiện ở Prometheus UI, query, log và cảnh báo.
6. Kiểm soát số probes, timeout, response body limit, kích thước danh sách target và số modules để tránh exporter/đích bị quá tải.
7. Ghi lại ai sở hữu mỗi endpoint, tần suất probe được phép và ngưỡng cảnh báo. Không dùng Blackbox làm công cụ scan ngẫu nhiên hệ thống không được phê duyệt.

**Phân biệt hai mặt TLS:** kết nối **Prometheus → exporter `/probe`** có chính sách TLS/auth riêng, còn kết nối **exporter → URL đích** sử dụng cấu hình `http.tls_config` và mục tiêu HTTPS của module. Bảo vệ một phía không tự bảo vệ phía còn lại.

## 15. Năng lực, cardinality và thiết kế multi-region

Mỗi probe cần một khoảng thời gian truy cập mạng, đôi khi có DNS, TLS và HTTP redirects. Tần suất quá dày hoặc quá nhiều target có thể làm tăng CPU, số kết nối và thời gian chờ:

\[
\text{Probes/giây trung bình}
\approx
\frac{\text{Số target} \times \text{Số cấu hình module cho mỗi target}}
{\text{scrape interval (giây)}}
\]

Ví dụ **200 endpoint × 2 modules / 30 giây ≈ 13,3 probes/s** trên toàn hệ thống scrape. Đây chỉ là **trung bình**, không mô tả mức đồng thời trong một thời điểm; khi lịch scrape trùng nhau, nhiều probes có thể chạy song song. Đặt timeout hợp lý và đo exporter/egress thực tế.

Về cardinality, mỗi `probe_success` là một series cho mỗi tổ hợp nhãn `job`, `instance`, `probe_site`, `probe_module` (và các labels khác). Nếu mỗi lần probe dùng URL có ID/timestamp động, số series có thể tăng nhanh. Dùng **tập endpoint ổn định** và chỉ mở rộng số vantage khi có giá trị chẩn đoán rõ ràng.

### Thiết kế nhiều vantage

```text
Prometheus trung tâm
  ├─ Blackbox SG (probe_site="sg")
  │     └─ HTTPS public endpoint qua egress Singapore
  ├─ Blackbox EU (probe_site="eu")
  │     └─ HTTPS public endpoint qua egress châu Âu
  └─ Blackbox VN (probe_site="vn")
        └─ HTTPS public endpoint qua egress Việt Nam
```

Không nhất thiết dùng một Prometheus trung tâm truy cập trực tiếp mọi exporter; có thể dùng Prometheus ở từng vùng và gửi kết quả đến remote storage. Khi đó cần thống nhất nhãn `probe_site`/`instance` để Grafana và alert aggregation không trộn kết quả giữa các vùng hoặc đếm trùng từ cặp collector HA.

**Lưu ý:** nếu exporter chạy phía sau egress proxy hoặc NAT ở vùng khác, nhãn `probe_site` phải phản ánh **đường egress thực**, không chỉ vùng đặt VM. Đây là điểm cần xác nhận khi một vùng có probe thành công nhưng người dùng tại vùng đó vẫn báo lỗi.

## 16. Bài thực hành: quan sát hai URL từ một probe vantage

### Chuẩn bị

Một máy Linux/macOS/VM có Blackbox Exporter, Prometheus Server để truy vấn, `curl` và `promtool`. Dùng endpoint **của lab hoặc endpoint mà bạn sở hữu và cho phép probe**, không bắn số lượng lớn request tới website không được phép. Các URL `shop.example.org` và `api.example.org` trong ví dụ chỉ là chỗ điền.

### Phần A — Chạy exporter

1. Tạo file `blackbox.yml` với `http_2xx` và `https_strict_200` như mục 5.
2. Chạy `./blackbox_exporter --config.file=./blackbox.yml --web.listen-address=127.0.0.1:9115` và kiểm tra log khởi động.
3. Gửi `curl http://127.0.0.1:9115/metrics`, xác nhận exporter công bố metrics nội bộ.
4. Gửi request `/probe` bằng `--data-urlencode 'module=http_2xx'` và `--data-urlencode 'target=https://...'` tới một endpoint được phép thử.
5. Ghi lại `probe_success`, `probe_duration_seconds`, `probe_http_status_code`; thử `debug=true` nếu thất bại.

**Dự kiến:** với endpoint HTTPS khỏe và trả 2xx, `probe_success` bằng `1`. Nếu endpoint lỗi, exporter có thể vẫn trả HTTP 200 cho `/probe` nhưng `probe_success` bằng `0`.

### Phần B — Nối Prometheus bằng relabeling

1. Tạo `prometheus.yml` với hai jobs `blackbox_exporter` và `public_http_probe` như mục 7. Thay `blackbox-exporter:9115` bằng hostname/địa chỉ mà **Prometheus kết nối tới exporter**.
2. Chạy `promtool check config prometheus.yml`.
3. Reload Prometheus, xác nhận `prometheus_config_last_reload_successful == 1`.
4. Mở **Status → Targets**, xác nhận `scrapeUrl` của job probe có dạng `/probe?module=http_2xx&target=...`, host là exporter.
5. Query `up{job="public_http_probe"}` và `probe_success{job="public_http_probe"}`; so nhãn `instance` có bằng URL cần giám sát không.
6. Vẽ panel Grafana cho probe success, probe duration và certificate expiry; không hiển thị `probe_ssl_earliest_cert_expiry` như một độ dài giây chưa đổi mà không trừ `time()`.

### Phần C — Gây lỗi có kiểm soát

1. Dùng một URL lab trả HTTP 503: mong đợi `up=1`, `probe_success=0` (với module `http_2xx`), `probe_http_status_code=503` nếu response tới được exporter.
2. Tạm ngừng Blackbox Exporter: mong đợi `up=0` cho job probe; `probe_success` không nhất thiết có giá trị mới bằng 0.
3. Khởi động exporter lại, xác nhận hai series hồi phục và không mất nhãn `instance`.
4. Nếu có quyền thực hành, tạo endpoint HTTP 302 dẫn tới 200: so module `follow_redirects: true` với `false`; giải thích vì sao kết quả khác.
5. Thử một endpoint có certificate sắp hết hạn **trong lab** và xem số ngày từ `probe_ssl_earliest_cert_expiry - time()`; không dùng site production để tạo lỗi chứng chỉ.

### Phần D — Bổ sung vantage thứ hai

Nếu có thêm VM ở vùng mạng độc lập:

1. Triển khai exporter tương tự, đặt nhãn `probe_site` khác và đảm bảo API chỉ Prometheus được phép truy cập.
2. Probe **cùng một URL** từ hai vị trí, so sánh `probe_success` và `probe_duration_seconds`.
3. Giải thích khi hai vùng khác nhau: DNS, CDN, ISP/egress IP, proxy, IPv4/IPv6 và firewall.
4. Kiểm tra query tổng hợp: không để một site mất dữ liệu nhưng dashboard vẫn báo “100% toàn cầu” chỉ vì site còn lại thành công.

### Câu hỏi tự kiểm tra

1. **`up=1` nhưng `probe_success=0` có mâu thuẫn không?** Không; exporter trả metrics được nhưng phép thăm dò URL đích thất bại.
2. **Đặt Blackbox trên cùng backend có coi là thăm dò Internet từ người dùng không?** Không; cần vantage nằm trên đường truy cập đại diện.
3. **`GET /metrics` có thực hiện HTTP probe tới `shop.example.org` không?** Không; nó xuất metrics nội bộ exporter. Phép probe dùng `GET /probe`.
4. **Vì sao dùng `__param_target`?** Để biến địa chỉ URL đầu vào thành query parameter `target`, trong khi `__address__` được thay bằng host của exporter.
5. **Một probe `probe_success=1` có chứng minh trang web hoạt động cho mọi ISP không?** Không; chỉ một phép kiểm tra từ một vantage tới một đích được chọn.
6. **Nếu module HTTP cho phép redirect, 301→200 có thể thành công không?** Có; tùy config `follow_redirects` và điều kiện status cuối.
7. **Blackbox exporter có nên public `/probe` cho người dùng tự gửi URL không?** Không; có nguy cơ bị lạm dụng gửi request tới địa chỉ bất kỳ.
8. **`avg_over_time(probe_success[1h])` có phải tỷ lệ uptime tuyệt đối không?** Không; nó phụ thuộc samples thu được, có thể bỏ qua các lần probe/scrape thiếu dữ liệu.

## 17. Checklist vận hành production

| Hạng mục | Tiêu chí |
|---|---|
| Mục tiêu probe | URL, SLO, code/header/body condition và protocol được xác định rõ |
| Vantage | Đặt ở mạng đại diện, nhãn `probe_site` đúng vị trí/egress |
| Module | Chỉ dùng module đã kiểm tra tương thích với exporter phiên bản đang chạy |
| Network | Exporter có DNS/TCP/TLS/ICMP cần thiết; Prometheus truy cập được exporter |
| Relabeling | `__param_target` lưu URL đích, `instance` phân biệt endpoint, `__address__` trỏ tới exporter |
| Scrape | `/metrics` và `/probe` là hai jobs/mục tiêu khác nhau, `up` được hiểu đúng |
| Availability | `probe_success` có alert riêng; scrape lỗi và thiếu target có alert/kiểm kê riêng |
| TLS | Không tắt xác minh certificate; có cảnh báo hết hạn và xử lý khi metric expiry thiếu |
| Security | Không public `/probe`, auth/ACL và egress policy, không lộ secrets trong URLs |
| Capacity | Scrape interval/timeout hợp lý, theo dõi CPU/RAM, số probe/s và cardinality labels |
| HA / multi-region | Truy vấn theo site, xử lý missing data và trùng lặp từ collectors |
| Thực hành xử lý sự cố | Có runbook kiểm tra `scrapeUrl`, `debug=true`, DNS/TLS/route từ vantage |

## 18. Tài liệu tham khảo chính thức

- [Prometheus Blackbox Exporter — README](https://github.com/prometheus/blackbox_exporter): giao thức hỗ trợ, `/probe`, `/metrics`, cơ chế timeout, quyền ICMP và khuyến cáo bảo mật.
- [Blackbox Exporter — Configuration](https://github.com/prometheus/blackbox_exporter/blob/master/CONFIGURATION.md): modules, HTTP/TCP/DNS/ICMP probers, redirect, status, TLS và IP protocol.
- [Blackbox Exporter — Example configuration](https://github.com/prometheus/blackbox_exporter/blob/master/example.yml): các ví dụ YAML chính thức cho modules.
- [Prometheus — Multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): `__address__`, `__param_target`, `instance` và cấu hình Prometheus scrape Blackbox.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `params`, `metrics_path`, `relabel_configs` và `scrape_timeout`.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, `job`, `instance` và metrics tự sinh khi scrape.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `avg_over_time()`, `max_over_time()` và `time()`.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels và annotations cho các điều kiện probe.

**Ghi nhớ:** Blackbox Exporter bổ sung **góc nhìn từ một điểm truy cập bên ngoài ứng dụng**, không thay thế metrics nội bộ. Prometheus scrape `/probe` của exporter, exporter mới truy cập URL đích; `up` cho biết scrape exporter có thành công không, còn `probe_success` cho biết **phép kiểm tra target** có đạt điều kiện không. Muốn kết luận gần trải nghiệm người dùng, phải chọn **vantage phù hợp, module đúng, kiểm soát missing data và bảo vệ `/probe` khỏi lạm dụng**.
