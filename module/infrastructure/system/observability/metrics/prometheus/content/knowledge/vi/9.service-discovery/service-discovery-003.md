# Khám phá bằng DNS và ảnh hưởng của địa chỉ hoặc bản ghi thay đổi

## 1. Tại sao Prometheus cần khám phá target bằng DNS?

Trong kiến trúc **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus chủ động gọi HTTP tới các endpoint `/metrics` theo chu kỳ `scrape_interval`. Nếu các ứng dụng có địa chỉ cố định, một danh sách `static_configs.targets` là đủ. Tuy nhiên, khi triển khai thêm replica, thay máy chủ, đổi địa chỉ IP hoặc cổng exporter, danh sách tĩnh nhanh chóng lỗi thời.

**DNS service discovery** (`dns_sd_configs`) cho phép Prometheus định kỳ truy vấn một hoặc nhiều tên DNS để xây dựng danh sách **scrape targets**. Khi kết quả tra cứu đổi, tập target được cập nhật mà người vận hành không cần sửa từng địa chỉ IP trong `prometheus.yml`.

Đây là cơ chế **khám phá nơi cần scrape**, không phải cơ chế ghi metrics, đồng bộ cấu hình giữa Prometheus và ứng dụng, hay tự động cân bằng tải cho request của người dùng. Sau discovery, Prometheus vẫn thực hiện target relabeling, scrape, metric relabeling và ghi các chuỗi thời gian vào TSDB.

```mermaid
flowchart LR
    DNS["DNS resolver<br/>A / AAAA / SRV"] -->|"Trả các địa chỉ/bản ghi"| SD["Prometheus DNS SD<br/>refresh_interval"]
    SD --> REL["Target relabeling<br/>__address__ và metadata"]
    REL --> SCR["Scrape /metrics<br/>scrape_interval"]
    SCR --> TSDB[("Prometheus TSDB<br/>series: metric + labels")]
    TSDB --> UI["PromQL / Grafana / Rules"]
    APP1["app-1 exporter"] -->|"HTTP response"| SCR
    APP2["app-2 exporter"] -->|"HTTP response"| SCR
```

Trong sơ đồ, mũi tên từ exporter tới bước scrape chỉ đường đi của **phản hồi HTTP**: chính Prometheus chủ động kết nối và lấy metrics. DNS cho Prometheus biết **target nào đang được công bố**; `up` và các metric thực tế mới cho biết target có scrape thành công hay không.

### Kết quả sau bài học

Người học có thể:

- Chọn bản ghi **A/AAAA** hay **SRV** theo mô hình địa chỉ và cổng exporter.
- Viết `dns_sd_configs` cùng `relabel_configs`, hiểu các nhãn nội bộ `__meta_dns_*`.
- Giải thích thay đổi **IP, hostname, cổng, số lượng bản ghi, TTL** ảnh hưởng thế nào tới target, nhãn `instance`, series cũ/mới và cardinality.
- Chẩn đoán vấn đề do DNS resolver, DNS cache, record không hợp lệ, network/TLS và load balancer.
- Kiểm chứng từ DNS tới Prometheus bằng `dig`/`nslookup`, Targets, Service Discovery, PromQL và các quy tắc alert.

## 2. Các loại bản ghi DNS mà Prometheus hỗ trợ

Theo cấu hình Prometheus, DNS SD hỗ trợ truy vấn cơ bản **A, AAAA, MX, NS và SRV**. Nó **không triển khai toàn bộ giao thức DNS-Based Service Discovery theo RFC 6763**; không nên nhầm việc tra bản ghi SRV với đầy đủ cơ chế đăng ký/quảng bá dịch vụ DNS-SD.

| Loại | Nội dung nhận được | Port scrape lấy từ đâu? | Trường hợp dùng |
| --- | --- | --- | --- |
| **A** | Địa chỉ IPv4 của tên DNS | Bắt buộc cấu hình `port` trong `dns_sd_configs` | Exporter dùng cùng cổng ở nhiều IP IPv4 |
| **AAAA** | Địa chỉ IPv6 | Bắt buộc cấu hình `port` | Hạ tầng exporter IPv6 |
| **SRV** | Tên host đích và cổng, kèm priority/weight theo DNS | **Lấy từ bản ghi SRV**, không khai báo `port` trong DNS SD | Exporter của các instance có thể dùng cổng khác nhau |
| **MX** | Tên máy chủ trong bản ghi mail exchange | Cần cấu hình `port` | Một số tình huống giám sát host đặc thù |
| **NS** | Tên máy chủ DNS có thẩm quyền | Cần cấu hình `port` | Một số tình huống giám sát máy chủ tên miền |

Trong bài này, **A** và **SRV** là hai lựa chọn chính. AAAA tương tự A về nguyên tắc nhưng sử dụng IPv6. MX/NS được hỗ trợ nhưng không phải lựa chọn thường gặp để liệt kê các instance ứng dụng xuất metrics.

Ví dụ các bản ghi giả định của miền nội bộ:

```text
; A: một tên dịch vụ trỏ tới hai địa chỉ IPv4.
metrics.orders.example.internal. 30 IN A   10.20.1.11
metrics.orders.example.internal. 30 IN A   10.20.1.12

; SRV: mỗi instance tự công bố endpoint metrics.
_metrics._tcp.orders.example.internal. 30 IN SRV 10 10 9100 orders-1.example.internal.
_metrics._tcp.orders.example.internal. 30 IN SRV 10 10 9200 orders-2.example.internal.
```

Các dòng trên là **ví dụ DNS zone**, không phải nội dung của `prometheus.yml`. Dấu chấm cuối tên miền biểu diễn FQDN trong DNS; cú pháp và công cụ quản trị zone thực tế tùy nhà cung cấp DNS. Tên `example.internal` và IP 10.20.x.x chỉ dùng minh họa, cần thay bằng miền/địa chỉ của hệ thống đang chạy.

### Priority và weight của SRV không phải cấu hình scrape priority

Bản ghi SRV có cấu trúc logic `priority, weight, port, target`. Một số DNS client dùng priority/weight để quyết định chọn **một** server phục vụ request. Nhưng mục tiêu của Prometheus DNS SD là **phát hiện các target để scrape**, không áp dụng thuật toán phân phối lưu lượng nghiệp vụ theo SRV weight. Không dựa vào SRV weight để nghĩ rằng Prometheus chỉ scrape 10% số lần vào một replica.

## 3. Ví dụ cấu hình A record: cùng cổng, nhiều địa chỉ IP

Giả sử ứng dụng `orders-api` chạy exporter `/metrics` trên cổng 9100, còn bản ghi `metrics.orders.example.internal` chứa hai địa chỉ IPv4:

```text
10.20.1.11
10.20.1.12
```

Cấu hình trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: orders-dns-a
    metrics_path: /metrics
    scrape_interval: 15s
    dns_sd_configs:
      - names:
          - metrics.orders.example.internal
        type: A
        port: 9100
        refresh_interval: 30s
    relabel_configs:
      # Nhãn phục vụ truy vấn theo tên DNS logic.
      - source_labels: [__meta_dns_name]
        target_label: dns_name
```

Khi resolver trả về hai bản ghi A, Prometheus có thể phát hiện hai địa chỉ scrape:

```text
http://10.20.1.11:9100/metrics
http://10.20.1.12:9100/metrics
```

Khi không ghi đè `instance`, nhãn này mặc định thường là `__address__` cuối cùng, ở đây tương ứng `10.20.1.11:9100` và `10.20.1.12:9100`. Nhãn `job` là `orders-dns-a`; nhãn `dns_name` được sao chép từ metadata discovery để dễ truy vấn nhóm.

Một mẫu có thể được lưu thành:

```text
http_requests_total{job="orders-dns-a",instance="10.20.1.11:9100",dns_name="metrics.orders.example.internal",method="GET"} 120
```

Các nhãn đến từ target cũng là một phần của **danh tính chuỗi thời gian**. Nếu IP đổi mà `instance` vẫn dựa trên `IP:port`, Prometheus sẽ bắt đầu ghi một **danh tính series mới** cho địa chỉ mới, kể cả metric ứng dụng vẫn cùng tên và cùng các nhãn nghiệp vụ.

**Lưu ý:** Khi dùng `type: A`, `port` là bắt buộc vì bản ghi A chỉ mang địa chỉ, không mang cổng. Với `type: AAAA`, sử dụng cú pháp tương tự nhưng resolver trả IPv6 và Prometheus tạo địa chỉ target có cách định dạng IPv6 phù hợp.

## 4. Ví dụ cấu hình SRV: khám phá host và port theo bản ghi

Khi các instance có **cổng khác nhau**, SRV thường thuận tiện hơn A vì DNS trả trực tiếp `target hostname` và `port`.

Ví dụ:

```text
_metrics._tcp.orders.example.internal SRV 10 10 9100 orders-1.example.internal.
_metrics._tcp.orders.example.internal SRV 10 10 9200 orders-2.example.internal.
```

Cấu hình:

```yaml
scrape_configs:
  - job_name: orders-dns-srv
    metrics_path: /metrics
    scrape_interval: 15s
    dns_sd_configs:
      - names:
          - _metrics._tcp.orders.example.internal
        type: SRV
        refresh_interval: 30s
    relabel_configs:
      # Tên bản ghi đang được truy vấn, giống nhau trong nhóm.
      - source_labels: [__meta_dns_name]
        target_label: dns_name

      # Target hostname do SRV cung cấp; có thể hữu ích khi gỡ lỗi.
      - source_labels: [__meta_dns_srv_record_target]
        target_label: srv_target
```

Danh sách target có thể tương ứng:

```text
orders-1.example.internal:9100
orders-2.example.internal:9200
```

Prometheus sau đó cần **phân giải hostname** của các target SRV để thực hiện kết nối scrape. Không giống A SD, địa chỉ cuối cùng của target SRV có thể được lưu dưới dạng **hostname:port**, còn IP thực sử dụng trong kết nối do DNS resolver xác định tại thời điểm liên quan.

### Các metadata có sẵn để relabeling

| Nhãn nội bộ | Nội dung |
| --- | --- |
| `__meta_dns_name` | Tên DNS đã tạo target |
| `__meta_dns_srv_record_target` | Trường `target` của bản ghi SRV |
| `__meta_dns_srv_record_port` | Trường `port` của bản ghi SRV |
| `__meta_dns_mx_record_target` | Trường `target` của bản ghi MX |
| `__meta_dns_ns_record_target` | Trường `target` của bản ghi NS |

Các nhãn bắt đầu bằng `__meta_` chỉ tồn tại **trong giai đoạn target relabeling**. Sau đó, Prometheus loại các nhãn nội bộ bắt đầu bằng `__` khỏi tập nhãn thông thường, trừ khi ta chủ động sao chép sang tên nhãn public như `dns_name` hay `srv_target`.

Ví dụ, để giữ lại cổng SRV phục vụ kiểm tra:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_srv_record_port]
    target_label: exporter_port
```

Nhãn `exporter_port` thêm một chiều vào danh tính series. Chỉ nên giữ khi dashboard/alert thực sự cần phân biệt cổng; việc copy mọi metadata có thể làm tăng cardinality và churn không cần thiết.

## 5. DNS discovery, target relabeling và scrape là ba bước khác nhau

Để phân tích lỗi, cần biết điều gì xảy ra ở từng bước:

1. **DNS SD:** định kỳ tra cứu các tên trong `names` theo `type` và tạo tập target ứng viên.
2. **Target relabeling (`relabel_configs`):** biến đổi/filter target, dùng các nhãn nội bộ như `__meta_dns_name`, `__address__`, `__scheme__`, `__metrics_path__`.
3. **Scrape:** Prometheus gửi HTTP/HTTPS tới từng target còn lại. Kết quả tạo `up` và các samples được đưa qua metric relabeling rồi ghi vào TSDB.

```mermaid
flowchart TD
    A["DNS trả 2 địa chỉ / 2 SRV targets"] --> B["DNS SD tạo target ứng viên"]
    B --> C{"Target relabel_configs"}
    C -->|Giữ| D["Scrape target đã xác định"]
    C -->|Drop| E["Không scrape target"]
    D --> F{"Scrape thành công?"}
    F -->|Có| G["up=1, ghi samples"]
    F -->|Không| H["up=0, lỗi scrape"]
    G --> I["Metric relabeling -> TSDB"]
```

Ví dụ lọc chỉ những SRV record có port 9100:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_srv_record_port]
    regex: "9100"
    action: keep
```

Khi đó target dùng port 9200 bị bỏ **trước khi scrape**, dù vẫn có trong DNS. Nếu không thấy instance mong đợi trong Targets, cần kiểm tra cả danh sách **Service Discovery** và các rule relabeling, không vội kết luận DNS chưa cập nhật.

**Phân biệt với `metric_relabel_configs`:** cấu hình này chỉ xử lý mẫu **sau scrape và trước ingest**, không dùng để chọn target dựa trên metadata DNS trong giai đoạn khám phá. Không trông đợi metric relabeling làm Prometheus ngừng kết nối tới một target.

## 6. Khi bản ghi A thay đổi: IP mới thường tạo target và series mới

Xét một job `orders-dns-a` đang quan sát hai địa chỉ:

```text
T0 - DNS A records
  metrics.orders.example.internal -> 10.20.1.11
  metrics.orders.example.internal -> 10.20.1.12

T1 - Thay một replica
  metrics.orders.example.internal -> 10.20.1.12
  metrics.orders.example.internal -> 10.20.1.13
```

Sau khi Prometheus thực hiện lần refresh DNS thành công và nhận bộ kết quả mới:

- Target `10.20.1.11:9100` bị loại khỏi tập target được khám phá.
- Target `10.20.1.13:9100` được thêm và bắt đầu scrape theo lịch.
- Target `10.20.1.12:9100` còn nguyên, nếu các nhãn khác không đổi.
- `instance="10.20.1.11:9100"` và `instance="10.20.1.13:9100"` là **hai danh tính label khác nhau**.

Nếu metric `http_requests_total{method="GET"}` từng có 500 request trên IP .11 và sau rollout có 10 request trên IP .13, **không cộng 500 và 10 rồi xem là tiến trình counter liên tục của cùng replica**. Hai series khác nhau; để tính tốc độ toàn dịch vụ:

```promql
sum by (job) (
  rate(http_requests_total{job="orders-dns-a"}[5m])
)
```

`rate()` tính trên từng series counter, xử lý reset theo series, rồi `sum` mới tổng hợp qua các instance. Trong thời gian rollout, kết quả phụ thuộc mẫu quan sát và các cửa sổ tính toán. Nếu target cũ không còn xuất dữ liệu, series cũ cuối cùng trở nên **stale** đối với instant query, nhưng dữ liệu lịch sử vẫn tồn tại trong TSDB cho đến khi hết retention hoặc được xóa bằng thao tác riêng.

### Một bảng thời gian minh họa

| Mốc | Kết quả DNS Prometheus nhận | Target được scrape | Ảnh hưởng truy vấn |
| --- | --- | --- | --- |
| 10:00 | .11, .12 | .11:9100 và .12:9100 | Hai series `instance` cho mỗi tổ hợp metric |
| 10:01 | DNS ngoài đã đổi, Prometheus/resolver chưa thấy | Có thể vẫn .11, .12 | Chưa chắc thay đổi ngay; phụ thuộc polling/cache |
| 10:02 | .12, .13 | .12:9100 và .13:9100 | Series .11 ngừng có mẫu mới, .13 bắt đầu có mẫu |
| 10:03 | .12, .13 | .12:9100 và .13:9100 | Query instant thường nhìn thấy target hiện tại; range query có thể còn mẫu .11 |

Thời gian trong bảng **chỉ là kịch bản minh họa**, không phải cam kết cập nhật DNS đúng sau một số phút nhất định.

## 7. Khi bản ghi SRV hoặc địa chỉ phía sau SRV thay đổi

Với `type: SRV`, cần phân biệt **hai dạng thay đổi**.

### A. Bản ghi SRV đổi hostname hoặc port

```text
Trước:
_metrics._tcp.orders... SRV 10 10 9100 orders-1.example.internal.

Sau:
_metrics._tcp.orders... SRV 10 10 9200 orders-3.example.internal.
```

Khi kết quả discovery cập nhật, Prometheus thấy target `orders-1...:9100` bị thay bằng `orders-3...:9200`. `__address__` đổi nên nhãn `instance` mặc định cũng đổi; metrics của host/port mới trở thành series mới. Nếu đã copy `__meta_dns_srv_record_target` sang `srv_target`, nhãn đó cũng đổi.

### B. SRV giữ cùng hostname:port, chỉ bản ghi A/AAAA của hostname đích đổi

```text
SRV giữ nguyên:
  orders-1.example.internal.:9100

Địa chỉ của orders-1 thay:
  10.20.1.11 -> 10.20.1.13
```

Target do SRV discovery cung cấp **vẫn có thể là cùng hostname:port**. Vì vậy nhãn `instance` và danh tính series **có thể giữ nguyên**, dù kết nối HTTP thực tế được chuyển sang IP khác khi DNS resolution cập nhật.

Trường hợp này cần đặc biệt thận trọng với **Counter**: nếu hostname trỏ sang một tiến trình mới, giá trị counter có thể reset dù danh tính series không đổi. `rate()` có thể xử lý reset quan sát được, nhưng nếu DNS/cân bằng tải luân phiên giữa **nhiều tiến trình khác nhau dưới cùng một danh tính**, metric có thể bị trộn, gây biến động hoặc kết quả sai. Đảm bảo hostname/port tương ứng với **một nguồn metrics ổn định tại mỗi thời điểm**, hoặc thêm nhãn phân biệt nguồn thích hợp.

**Định danh ổn định** không luôn đồng nghĩa **nguồn phép đo không đổi**. Đối với Prometheus, chính các nhãn sau relabeling xác định series, không phải IP thực tế mà socket đã kết nối tới trong từng lần scrape.

## 8. Refresh interval, DNS TTL, cache và độ trễ phát hiện

Hai cơ chế thời gian thường bị nhầm:

| Khái niệm | Thuộc về | Điều khiển |
| --- | --- | --- |
| `refresh_interval` | Prometheus DNS SD | Chu kỳ **hỏi lại DNS** để cập nhật danh sách target (mặc định 30 giây) |
| **DNS TTL** | Bản ghi DNS / resolver | Khoảng thời gian bản ghi có thể được cache bởi resolver trung gian |
| `scrape_interval` | Prometheus scrape job | Chu kỳ lấy mẫu từ **target đã được phát hiện** |
| `scrape_timeout` | Prometheus scrape job | Giới hạn thời gian cho một lượt scrape |

Ví dụ:

```yaml
scrape_configs:
  - job_name: orders-dns-a
    scrape_interval: 15s
    scrape_timeout: 10s
    dns_sd_configs:
      - names: ["metrics.orders.example.internal"]
        type: A
        port: 9100
        refresh_interval: 30s
```

Giả sử bản ghi DNS có TTL 60 giây. Prometheus có thể hỏi lại DNS sau 30 giây, nhưng resolver có thể **vẫn trả kết quả đang được cache** nếu TTL chưa hết. Do đó không thể kết luận "`refresh_interval: 30s` bảo đảm target mới xuất hiện trong tối đa 30 giây".

Thời gian phát hiện quan sát được có thể gồm:

```text
Độ trễ ≈ thời gian chờ lần DNS refresh tiếp theo
       + ảnh hưởng DNS cache / propagation
       + thời gian target được đưa vào scrape và chạy lần scrape đầu
```

Công thức trên là **phân rã định tính**, không phải một SLA cố định: kết quả thực tế phụ thuộc DNS authoritative, resolver, cache, môi trường mạng, lỗi truy vấn và lịch scrape.

### DNS resolver nào được dùng?

Prometheus DNS SD sử dụng **DNS resolver theo cấu hình môi trường chạy**, với danh sách DNS server đọc từ `/etc/resolv.conf` trong môi trường Linux/container. Vì vậy tra DNS trên **máy laptop** không chứng minh Prometheus chạy trong Docker/Kubernetes sẽ nhận cùng kết quả:

- Docker có thể cung cấp DNS nội bộ cho container.
- Kubernetes thường dùng CoreDNS, cấu hình namespace/search domain và chính sách mạng.
- Môi trường nhiều VPC/cluster có thể sử dụng **split-horizon DNS**, cùng tên nhưng kết quả IP khác nhau.

Để điều tra, kiểm tra kết quả **từ cùng môi trường mạng và resolver mà Prometheus dùng**, không chỉ từ máy ngoài.

## 9. DNS record thay đổi có đồng nghĩa Prometheus cần reload?

**Không.** Khi đã cấu hình `dns_sd_configs` hợp lệ, Prometheus định kỳ refresh các tên DNS theo `refresh_interval`. Nếu chỉ **đổi nội dung bản ghi A/SRV trong DNS**, không cần sửa `prometheus.yml` hay gửi SIGHUP chỉ để áp dụng các giá trị DNS mới.

Ngược lại, các thay đổi sau là **thay đổi cấu hình Prometheus**, nên cần kiểm tra và reload:

- Thêm/bỏ tên trong `dns_sd_configs.names`.
- Đổi `type` từ A sang SRV hoặc đổi `port` cho A/AAAA.
- Thay `refresh_interval`, `scrape_interval` hay `metrics_path`.
- Thêm/bỏ một rule `relabel_configs` ảnh hưởng nhãn target hoặc chọn lọc target.

Quy trình:

```bash
promtool check config /etc/prometheus/prometheus.yml

# Trên Linux, gửi SIGHUP tới đúng PID Prometheus sau khi đã kiểm tra:
kill -HUP "$PROMETHEUS_PID"
```

Hoặc dùng `POST /-/reload` **chỉ nếu** server đã bật `--web.enable-lifecycle` và endpoint được bảo vệ. Sau reload, kiểm tra log, `prometheus_config_last_reload_successful`, danh sách targets và PromQL. Việc reload hợp lệ **không chứng minh DNS record hay target scrape hoạt động tốt**.

## 10. DNS A record của load balancer: bẫy trộn dữ liệu

Một lỗi thiết kế nghiêm trọng là chỉ scrape DNS của **load balancer** thay vì các exporter của **từng instance**.

Giả sử:

```text
metrics.orders.example.internal A 10.20.9.10

10.20.9.10 là VIP của load balancer.
  Request /metrics lần 1 -> backend A
  Request /metrics lần 2 -> backend B
  Request /metrics lần 3 -> backend A
```

Prometheus nhìn thấy **một target** là `10.20.9.10:9100`, có nhãn `instance` ổn định. Nhưng nếu các backend trả các counter khác nhau, kết quả có thể:

```text
10:00  http_requests_total{instance="10.20.9.10:9100"} 100  (backend A)
10:15  http_requests_total{instance="10.20.9.10:9100"} 450  (backend B)
10:30  http_requests_total{instance="10.20.9.10:9100"} 115  (backend A)
```

Ba mẫu này bị xếp vào **một series**, dù đến từ các nguồn phép đo khác nhau. `rate()` có thể hiểu việc giá trị giảm như một reset và trả kết quả sai. Chỉ thêm nhãn `backend` do từng backend trả về cũng không tự làm cho việc scrape luân phiên trở thành đầy đủ: mỗi lần scrape vẫn chỉ lấy mẫu của backend tình cờ được chọn.

**Giải pháp:** DNS SD phải liệt kê được **từng endpoint metrics**, ví dụ một tập A records gồm IP của từng backend, hoặc tập SRV records trỏ tới host/port của từng instance. Nếu cần kiểm tra độ sẵn sàng **của một địa chỉ cân bằng tải duy nhất**, dùng Blackbox Exporter để probe URL dịch vụ, đồng thời vẫn scrape **metrics nội bộ từng instance** riêng.

### DNS round-robin và bản ghi A trả nhiều IP

DNS A nhiều record có thể giúp Prometheus phát hiện nhiều target, nhưng phải xác minh resolver thực sự trả **tập endpoint mong đợi** theo cách nhất quán. Một số DNS proxy, GSLB hoặc dịch vụ DNS địa lý hóa trả về **tập con/địa chỉ đã chọn** theo người hỏi, không phải toàn bộ replica.

Không dựa vào thứ tự A records hoặc DNS round-robin để suy ra phân phối scrape. Prometheus muốn quan sát **mọi nguồn metrics cần thiết**; nếu DNS chỉ trả một VIP hoặc một tập con luân phiên, phải dùng discovery tương ứng (DNS SRV per-instance, file SD, Kubernetes SD, Consul SD...) theo khả năng hạ tầng.

## 11. Nhãn ổn định, danh tính series và cardinality

Một chỉ số cần giám sát trong rollout là **số danh tính series thay đổi** khi danh sách target thay đổi.

Giả sử một exporter có 80 tổ hợp metric/labels trên mỗi target:

```text
Trước rollout: 3 target A-record × 80 series/target = 240 series đang hoạt động
Trong rollout: 2 target cũ + 2 target mới = 4 × 80 = 320 series có thể hoạt động
Sau rollout: 3 target mới/giữ lại × 80 = 240 series đang hoạt động
```

Ngay cả khi số series hoạt động cuối cùng vẫn là 240, thay địa chỉ `instance` liên tục tạo **series churn**: nhiều series cũ hết hiệu lực, nhiều danh tính mới bắt đầu. TSDB vẫn phải quản lý metadata/index của các series lịch sử trong phạm vi retention.

### Có nên ghi đè `instance` thành một tên DNS ổn định?

Ví dụ sau **không nên dùng** nếu có nhiều endpoint trả data khác nhau:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_name]
    target_label: instance
```

Khi tất cả IP thuộc cùng một bản ghi `metrics.orders.example.internal`, chúng sẽ có **cùng `instance`**. Nếu các nhãn khác cũng giống nhau, nhiều exporter bị ép chung danh tính series, có thể dẫn đến mẫu trùng hoặc dữ liệu nhập nhằng. `instance` mặc định từ `__address__` giúp phân biệt mỗi target; chỉ thay đổi khi đã chứng minh có một **khóa định danh nguồn ổn định và duy nhất** cho từng instance.

Nếu cần tên nhóm logic, **thêm một nhãn khác**:

```yaml
relabel_configs:
  - source_labels: [__meta_dns_name]
    target_label: discovery_name
```

Sau đó tổng hợp trong PromQL:

```promql
sum by (discovery_name) (
  rate(http_requests_total{job="orders-dns-a"}[5m])
)
```

Nhãn `discovery_name` không thay thế `instance`; nó cho phép query theo tên nhóm trong khi vẫn phân biệt các nguồn.

**Đừng gắn IP, UUID hay request ID biến thiên vào nhãn nghiệp vụ khi không cần**. `instance` từ discovery là chiều cần thiết cho giám sát từng endpoint; còn `request_id` hoặc `session_id` làm cardinality bùng nổ mà không hỗ trợ truy vấn tổng hợp.

## 12. Thực hành kiểm chứng DNS và Prometheus từ đầu đến cuối

### Bước 1 — Kiểm tra DNS record tại nơi Prometheus chạy

Trên môi trường Linux có `dig`:

```bash
dig +short A metrics.orders.example.internal
dig +short AAAA metrics.orders.example.internal
dig +short SRV _metrics._tcp.orders.example.internal
```

Trên Windows PowerShell, có thể dùng:

```powershell
Resolve-DnsName metrics.orders.example.internal -Type A
Resolve-DnsName _metrics._tcp.orders.example.internal -Type SRV
```

Các tên ở đây là **tên ví dụ**; trên hạ tầng thực tế phải thay bằng tên đã đăng ký. Nếu cần đối chiếu authoritative và recursive resolver, có thể dùng `dig @<dns-server> ...` khi có quyền và đã biết server. Đọc cả **TTL**, các địa chỉ và port được trả về, không chỉ kiểm tra tên có phân giải được.

Trong Docker hoặc Kubernetes, kiểm tra resolver **từ cùng network namespace/pod** mà Prometheus sử dụng, hoặc từ một container/pod kiểm tra có cấu hình mạng/DNS tương đương. Không giả định shell trong image Prometheus có sẵn `dig`.

### Bước 2 — Xác minh cấu hình trước khi reload

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Đối chiếu `type`, `names`, `port` (nếu không phải SRV), `refresh_interval` và rules relabeling. `promtool` kiểm tra **cấu trúc**, không xác minh resolver sẽ trả đúng các IP trong tương lai.

### Bước 3 — Kiểm tra Service Discovery và Targets

Trong giao diện Prometheus, xem **Status → Service Discovery** để biết các target ứng viên và nhãn từ discovery/relabeling, rồi **Status → Targets** để xem các endpoint được scrape và lỗi gần đây. Có thể truy vấn qua API:

```bash
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

Ở API trả về, kiểm tra các trường như `discoveredLabels`, `labels`, `scrapeUrl`, `health` và `lastError` trong `data.activeTargets`. API có thể thể hiện cả targets dropped với các tham số phù hợp. Nội dung và quyền truy cập API phụ thuộc phiên bản/cấu hình web.

Nếu DNS query trả hai IP nhưng chỉ thấy một target, kiểm tra:

- Resolver trong môi trường Prometheus có trả cùng tập IP không?
- Có rule `relabel_configs` nào loại target?
- Hai target có bị tạo cùng bộ nhãn sau relabeling, gây trùng định danh?
- DNS trả VIP/thành phần cân bằng tải thay vì IP riêng của hai exporter không?

### Bước 4 — Truy vấn số target và trạng thái scrape

```promql
# Số target hiện được Prometheus theo dõi ở job A-record
count(up{job="orders-dns-a"})

# Số target theo nhãn discovery name
count by (dns_name) (up{job="orders-dns-a"})

# Target nào có lượt scrape thất bại?
up{job="orders-dns-a"} == 0

# Target có thời lượng scrape cao?
scrape_duration_seconds{job="orders-dns-a"}

# Số mẫu nhận từ các target
scrape_samples_scraped{job="orders-dns-a"}
```

Khi discovery xóa hoàn toàn job khỏi tập target, selector `up{job="orders-dns-a"}` có thể **trả tập rỗng**; đó không phải `up=0`. Vì thế cần kiểm tra **cả số lượng target kỳ vọng lẫn lỗi scrape**.

### Bước 5 — Thử thay đổi DNS có kiểm soát

Trong lab có quyền quản trị DNS, thử quy trình:

1. Ghi lại các A records hiện tại và `instance` đang hoạt động.
2. Thêm một endpoint exporter đã chạy và có thể truy cập (ví dụ 10.20.1.13:9100) vào tập A records.
3. Quan sát `dig`/`Resolve-DnsName` ở resolver Prometheus và chờ chu kỳ discovery/scrape.
4. Kiểm tra target mới trong API/Targets, rồi truy vấn `up` và các metric nghiệp vụ.
5. Loại endpoint cũ khỏi DNS khi đã có phương án thay thế; theo dõi nó biến mất khỏi tập target và ngừng tạo mẫu mới.
6. So sánh số series, dữ liệu lịch sử và trạng thái dashboard trong quá trình thay đổi.

**Không thao tác với DNS production** chỉ để làm bài tập nếu không có kế hoạch rollout/rollback và người có quyền quản trị tương ứng.

## 13. Alerting: phân biệt không thấy target và scrape thất bại

Một hệ thống có **ít nhất hai replica** cần cảnh báo hai kiểu:

1. **Có target nhưng scrape lỗi**: `up=0`.
2. **DNS discovery trả thiếu hoặc không còn target**: số series `up` thấp hơn số replica kỳ vọng, kể cả khi tất cả target còn lại đều `up=1`.

Ví dụ nhóm cảnh báo:

```yaml
groups:
  - name: dns-service-discovery
    rules:
      - alert: OrdersDnsTargetScrapeFailed
        expr: up{job="orders-dns-a"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.instance }} không scrape được"

      - alert: OrdersDnsMissingTargets
        expr: |
          (count(up{job="orders-dns-a"}) or vector(0)) < 2
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "DNS discovery có dưới 2 target của orders-dns-a"
```

Giải thích biểu thức thứ hai:

- `count(up{job="orders-dns-a"})` đếm tất cả target còn hiện diện, bao gồm target `up=0`.
- Khi không có target nào và biểu thức `count` trả tập rỗng, `or vector(0)` bổ sung giá trị 0 **không nhãn** để phép so sánh với ngưỡng vẫn tạo kết quả.
- Ngưỡng 2 chỉ đúng với hệ thống **cần ít nhất hai target**. Nếu số replica có thể scale xuống hoặc shard thay đổi, nên liên kết ngưỡng với số desired replicas hoặc kiểm tra sự chênh lệch từ nguồn điều phối.

Alert này có thể chỉ cho biết thiếu target theo **kết quả discovery hiện tại**; nó không xác định DNS, target relabeling hay hệ thống điều phối là nguyên nhân. Cần kết hợp API/Targets, DNS lookup và logs để điều tra.

Nếu muốn cảnh báo **tất cả target bị lỗi** mà vẫn được discovery tìm thấy:

```promql
count(up{job="orders-dns-a"} == 1) == 0
```

Biểu thức trên có thể **trả rỗng** khi không có series `up` nào, do đó không thay thế cảnh báo thiếu target. Có thể viết bộ điều kiện riêng hoặc dùng cảnh báo ngưỡng target như trên để bao phủ cả trường hợp không còn target.

## 14. Troubleshooting khi DNS đổi mà Prometheus chưa cập nhật

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| DNS authoritative đã đổi nhưng Targets còn IP cũ | Resolver cache, TTL, chưa tới `refresh_interval` | Tra DNS trong môi trường Prometheus, xem TTL, quan sát chu kỳ refresh |
| Tra DNS trên laptop đúng, Prometheus sai | DNS resolver, search domain, split-horizon hoặc mạng khác | Kiểm tra `/etc/resolv.conf` và kết quả trong container/pod tương đương |
| Không phát hiện target từ A record | Thiếu `port`, `type` sai, tên record sai hoặc truy vấn DNS lỗi | `promtool`, `dig A`, log và Service Discovery |
| SRV có port nhưng target vẫn lỗi | SRV target không resolve hoặc port exporter không phục vụ HTTP | `dig SRV`, tra A/AAAA của hostname SRV, thử TCP/HTTP từ mạng Prometheus |
| Target xuất hiện nhưng `up=0` | DNS tìm thấy nhưng kết nối, TLS, auth hoặc exporter lỗi | Kiểm tra `lastError`, `scrapeUrl`, firewall/TLS/mã HTTP |
| `up=1` nhưng metric không thấy | Exporter không công bố metric, metric relabeling drop, nhãn query sai | Đọc `/metrics`, đối chiếu selector và rules |
| SRV trỏ host mới nhưng series vẫn tên cũ | Ghi đè `instance`/nhãn khác hoặc đang xem chuỗi lịch sử | Kiểm tra final labels và thời điểm truy vấn |
| Sau rollout, `rate()` biến động bất thường | Counter reset, DNS luân phiên backend sau một hostname/VIP | Xác minh mỗi target gắn với nguồn metric nhất quán |
| Cardinality tăng sau đổi IP | Mỗi IP:port tạo series mới, có thể kèm metadata động | Theo dõi `prometheus_tsdb_head_series` và tốc độ series mới |
| SRV ưu tiên một backend mà cả hai vẫn scrape | Nhầm priority/weight với cơ chế lựa chọn scrape | Hiểu SRV SD liệt kê target, không cân bằng tải metrics |

### DNS đổi IP nhưng TLS báo sai chứng chỉ

Khi dùng `type: A` và `scheme: https`, target cuối có thể là `IP:port`, trong khi chứng chỉ server chỉ hợp lệ cho **hostname**. Kết quả: DNS SD hoạt động nhưng scrape thất bại vì hostname verification.

Trong trường hợp tất cả exporter đều xuất chứng chỉ hợp lệ cho cùng tên máy chủ dịch vụ, có thể cấu hình `tls_config.server_name` để chỉ rõ tên dùng xác minh chứng chỉ:

```yaml
scrape_configs:
  - job_name: secure-orders-dns
    scheme: https
    dns_sd_configs:
      - names: ["metrics.orders.example.internal"]
        type: A
        port: 9443
    tls_config:
      server_name: metrics.orders.example.internal
      # ca_file: /etc/prometheus/certs/internal-ca.pem
```

Chỉ dùng cấu hình phù hợp chứng chỉ và đường tin cậy của hệ thống. Không giải quyết lỗi bằng `insecure_skip_verify: true` như một cấu hình production thường trực. Nếu mỗi instance có chứng chỉ riêng cho hostname riêng, SRV với hostname:port hoặc một phương án discovery khác có thể hợp lý hơn.

## 15. Khi nào nên chọn DNS SD, khi nào dùng cơ chế khác?

| Hạ tầng / mục tiêu | DNS SD phù hợp khi | Cân nhắc phương án khác |
| --- | --- | --- |
| VM/bare metal với DNS nội bộ | DNS liệt kê rõ IP exporter (A/AAAA) hoặc từng host/port (SRV) | File SD nếu cần nhãn target tùy chỉnh phong phú |
| Container có DNS per-instance | DNS trả đủ từng endpoint metrics | Docker SD / Swarm SD theo orchestrator |
| Kubernetes | DNS SRV/A cung cấp đúng tập endpoint phục vụ metrics | **Kubernetes SD** thường tốt hơn nếu cần pod/service metadata, namespace, labels, readiness |
| Dịch vụ qua VIP/load balancer | Muốn kiểm tra availability của endpoint duy nhất | Blackbox probe VIP **và** scrape từng backend bằng discovery khác |
| Fleet có Consul/Nomad | DNS chỉ đáp ứng nhu cầu tối giản | Consul SD / Nomad SD thường có metadata và lọc chi tiết hơn |
| Hạ tầng nhiều vùng DNS split-horizon | Chấp nhận target nhìn từ mỗi Prometheus theo vùng | Thiết kế discovery, external labels và remote aggregation có kiểm soát |

Tiêu chí quyết định chính là **DNS có thực sự trả về mỗi nguồn metrics cần quan sát hay không**. Đừng chọn DNS SD chỉ vì tên miền đang tồn tại; DNS của endpoint người dùng thường phục vụ cân bằng tải, khác mục đích liệt kê exporter của từng replica.

## 16. Bài tập và đáp án

### Bài 1 — A record thay đổi và series identity

Job `orders-dns-a` hiện scrape `10.20.1.11:9100` và `10.20.1.12:9100`. DNS xóa .11 và thêm .13. Mỗi exporter xuất một Counter `orders_total{status="ok"}`.

**Hỏi:** Có bao nhiêu danh tính `instance` đang hoạt động sau khi cập nhật? Điều gì xảy ra với dữ liệu của .11?

**Đáp án:** Thông thường còn hai `instance`: .12:9100 và .13:9100, nếu DNS refresh, relabeling và scrape đều bình thường. Series của .11 ngừng nhận mẫu mới và trở nên stale đối với instant query; dữ liệu lịch sử không bị xóa ngay. .13 tạo series mới. Query range trong giai đoạn rollout vẫn có thể chứa mẫu từ nhiều instance.

### Bài 2 — Thiếu target hay scrape lỗi?

Hai replica được kỳ vọng. Trang Targets cho thấy một target `up=1`; replica còn lại đã bị xóa khỏi DNS và không còn xuất hiện.

**Hỏi:** `up == 0` có kích hoạt không? Alert nào phù hợp?

**Đáp án:** Không nhất thiết; target đã bị xóa khỏi discovery không còn series `up` hiện tại để so với 0. Dùng ngưỡng số target: `(count(up{job="orders-dns-a"}) or vector(0)) < 2`, kết hợp alert riêng `up == 0` cho các target vẫn đang được theo dõi.

### Bài 3 — TTL và refresh interval

Bản ghi có TTL 120 giây; `refresh_interval: 30s` và `scrape_interval: 15s`. Người vận hành thay A record và mong Prometheus chắc chắn thấy IP mới sau 30 giây.

**Đáp án:** Không có bảo đảm đó. Resolver có thể trả bản ghi cache theo TTL và mạng DNS có thể có độ trễ. Cần kiểm tra resolver đang được Prometheus sử dụng, dữ liệu trả về ở từng mốc, và thời gian target được thêm vào scrape.

### Bài 4 — Một VIP trả metrics của nhiều backend

DNS A chỉ trỏ tới một load balancer; ba lần scrape luân phiên backend có Counter 100, 450 và 115.

**Đáp án:** Đây không phải một Counter duy nhất tăng ổn định. Prometheus có thể trộn samples của các backend dưới cùng nhãn `instance`, dẫn đến diễn giải reset và tốc độ sai. Cần mỗi nguồn metric có target riêng, hoặc đo aggregate đúng ngữ nghĩa tại nguồn, không đưa exporter qua LB ngẫu nhiên.

### Bài 5 — Viết cấu hình SRV có metadata

**Yêu cầu:** Khám phá các exporter dưới tên `_metrics._tcp.orders.example.internal`, refresh mỗi 45 giây, lưu nhãn nhóm là `discovery_name`.

**Đáp án:**

```yaml
scrape_configs:
  - job_name: orders-srv
    dns_sd_configs:
      - names: ["_metrics._tcp.orders.example.internal"]
        type: SRV
        refresh_interval: 45s
    relabel_configs:
      - source_labels: [__meta_dns_name]
        target_label: discovery_name
```

Không cần `port` trong DNS SD vì SRV record mang port. Để target `up=1`, hostname của từng SRV target phải phân giải được và cổng exporter phải đáp ứng kết nối từ Prometheus.

## 17. Checklist khi đưa DNS SD vào production

1. Đã xác nhận DNS record **liệt kê từng exporter cần scrape**, không chỉ một VIP cân bằng tải?
2. Đã chọn đúng `type` A/AAAA/SRV và khai báo `port` khi loại record yêu cầu?
3. Đã kiểm tra tên DNS, DNS resolver và `/etc/resolv.conf` **trong môi trường Prometheus**?
4. Đã hiểu `refresh_interval` không bằng DNS TTL và không bảo đảm thời gian chuyển đổi cố định?
5. Đã kiểm tra `__meta_dns_name` và các metadata SRV trong **Service Discovery**?
6. Có rule relabeling nào loại mất target hoặc làm hai target trùng final labels không?
7. `job`/`instance` và nhãn public có giữ **danh tính nguồn riêng biệt** qua các replica không?
8. Đã kiểm tra DNS rollout: thêm target, xóa target, đổi IP, đổi SRV port, đổi A phía sau SRV?
9. Đã phân biệt `up=0`, `probe_success=0` và **không tồn tại series `up`**?
10. Có alert kiểm tra **số lượng target kỳ vọng** và alert kiểm tra scrape failure riêng?
11. Có kiểm soát TLS, xác thực và network policy từ Prometheus tới exporter?
12. Đã theo dõi cardinality, series churn, số samples và hiệu năng TSDB sau khi thay đổi?
13. Nếu cần metadata pod/namespace/ready state, đã đánh giá Kubernetes/Consul/file SD thay DNS thuần túy?
14. Đã có phương án rollback bản ghi DNS và cách xác minh target trở lại hoạt động?

**Kết luận:** DNS SD giúp Prometheus duy trì danh sách endpoint scrape khi hạ tầng thay đổi, nhưng **DNS chỉ là nguồn phát hiện target**. Thành công vận hành đòi hỏi ba lớp phải đồng nhất: **bản ghi DNS đúng và được resolver nhìn thấy; final target labels giữ đúng danh tính từng nguồn; và scrape/PromQL/alerting xác nhận dữ liệu thực tế**. Đặc biệt, **đổi A record thường đổi target IP:port**, còn **đổi IP phía sau SRV hostname cố định có thể không đổi series identity** — đây là khác biệt quan trọng khi phân tích reset Counter, staleness, cardinality và các biểu đồ Grafana.

### Tài liệu tham khảo chính thức

- [Prometheus – Configuration: DNS service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#dns_sd_config)
- [Prometheus – Service discovery và target relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config)
- [Prometheus – Data model: series identity](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – PromQL basics và lookback/staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – HTTP API: targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
