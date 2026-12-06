# Mẫu một exporter thăm dò nhiều đích và cách truyền tham số target

Trong hệ thống Prometheus, không phải dịch vụ nào cũng có sẵn endpoint **/metrics** để cung cấp metrics nội bộ. Với một trang web, API bên ngoài, endpoint TCP, máy chủ DNS hoặc chứng chỉ TLS, đôi khi cần biết **đích có truy cập được và phản hồi đúng không** thay vì đọc các Counter/Gauge do ứng dụng tự phát. Đây là bài toán của **multi-target exporter**: một exporter nhận **địa chỉ cần kiểm tra** qua tham số HTTP, chủ động thăm dò đích đó, rồi trả metrics để Prometheus scrape.

Mẫu thường gặp nhất là **Prometheus Blackbox Exporter**. Khi một Prometheus muốn kiểm tra nhiều website, nó không gửi HTTP scrape trực tiếp đến các trang web đó với kỳ vọng các trang sẽ trả Prometheus exposition. Thay vào đó, Prometheus gọi **/probe?target=...&module=...** trên Blackbox Exporter; exporter mới là thành phần thực hiện HTTP/TCP/DNS/ICMP probe tới đích.

Bài thuộc chương **Exporter** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung nối mô hình scrape, service discovery, relabeling, thiết kế nhãn, PromQL, recording/alerting rules, Grafana và vận hành cardinality thành một quy trình triển khai hoàn chỉnh. **Mục tiêu chính** là hiểu cơ chế chuyển địa chỉ đích vào query parameter **target**, tránh nhầm địa chỉ exporter với địa chỉ được kiểm tra, và thiết kế giám sát phân biệt **lỗi exporter** với **lỗi hệ thống đích**.

Sau bài học, bạn có thể:

1. Giải thích kiến trúc **one exporter → many probe targets**, khác với **one exporter per service**.
2. Cấu hình một job Blackbox Exporter đúng thứ tự **__address__ → __param_target → instance → __address__ của exporter**.
3. Sử dụng **module** để xác định kiểu probe và đọc **probe_success**, **probe_duration_seconds**, **up**.
4. Kết hợp static/file-based discovery, nhãn service/team, PromQL và alerting rules theo mục tiêu thực tế.
5. Nhận diện rủi ro độ trễ, tải đồng thời, SSRF, cardinality và trường hợp exporter trở thành điểm lỗi tập trung.

## 1. Vì sao cần multi-target exporter?

### 1.1. Scrape trực tiếp và probe qua exporter khác nhau

**Scrape trực tiếp:** ứng dụng đã instrument Prometheus hoặc có exporter đặt cạnh ứng dụng.

~~~text
Prometheus  ──GET /metrics──>  checkout:9090
            <──Counter/Gauge/Histogram samples──
~~~

**Probe nhiều đích qua một exporter:**

~~~text
                               ┌── HTTP GET https://shop.example.org/health
Prometheus ──GET /probe──────> │
            ?target=...        ├── TCP connect db.example.org:5432
            &module=...       │
                               └── DNS query dns.example.org
                         Blackbox Exporter
Prometheus <── probe_success, probe_duration_seconds, ... ──
~~~

Ở mô hình thứ hai, Prometheus **scrape exporter**, không phải URL đích. Exporter có thể chọn giao thức, timeout và các bước kiểm tra theo module.

~~~mermaid
flowchart LR
  P["Prometheus"] -->|"GET /probe?target=URL&module=http_2xx"| B["Blackbox Exporter :9115"]
  B -->|"HTTP probe"| T1["Website / API"]
  P -->|"GET /probe?target=host:port&module=tcp_connect"| B
  B -->|"TCP connect"| T2["TCP service"]
  B -->|"Metrics exposition"| P
  P --> TS[("Prometheus TSDB")]
  TS --> G["PromQL / Grafana / alerting"]
~~~

**Một lần scrape chỉ thăm dò một đích đối với một target được cấu hình.** Một exporter phục vụ nhiều probe requests (có thể đồng thời), chứ không phải khi Prometheus gọi **/metrics** của exporter thì exporter tự quét tất cả các website đang cấu hình ở Prometheus.

### 1.2. Phân biệt ba khái niệm target

| Tên gọi | Ví dụ | Vai trò |
|---|---|---|
| **Probe target** | **https://shop.example.org/health** | URL/host thực sự được kiểm tra |
| **Exporter endpoint** | **blackbox-exporter:9115** | Dịch vụ nhận yêu cầu /probe và thực hiện kiểm tra |
| **Prometheus scrape target** | URL tổng hợp **http://blackbox-exporter:9115/probe?module=http_2xx&target=...** | Endpoint HTTP mà Prometheus thực sự gọi trong một lượt scrape |

Prometheus vẫn gọi mỗi mục trong danh sách **targets** của scrape job là target. Trong multi-target pattern, phần tử danh sách đó trước relabel thường là **địa chỉ cần probe**, sau relabel thì **__address__** lại trở thành **địa chỉ exporter**, còn URL cần probe được giữ trong **__param_target**.

Nếu không diễn giải ba vai trò này, dễ mắc các lỗi: scrape nhầm website như Prometheus metrics, gắn **instance** thành exporter thay vì website, hoặc viết cảnh báo lỗi exporter cho một website thực tế đang ngừng hoạt động.

### 1.3. Khi nào thích hợp?

- **Blackbox HTTP:** kiểm tra URL có trả mã HTTP mong muốn, TLS/redirect/độ trễ như dự kiến.
- **TCP:** kiểm tra có thể mở kết nối đến địa chỉ host:port; không chứng minh truy vấn SQL hoặc nghiệp vụ bên trong hoạt động.
- **ICMP:** kiểm tra mạng bằng ping khi có quyền cần thiết; chặn ICMP không luôn đồng nghĩa dịch vụ lỗi.
- **DNS:** gửi truy vấn DNS đã cấu hình; phân biệt thành công của truy vấn với chất lượng của nội dung câu trả lời.
- **SNMP exporter:** một mẫu nhiều thiết bị khác, exporter nhận target hoặc tham số định danh thiết bị và scrape trực tiếp thiết bị thông qua SNMP; cú pháp endpoint và module không hoàn toàn giống Blackbox Exporter.

**Không dùng blackbox probe làm thay thế hoàn toàn cho instrumentation nội bộ.** Probe cho biết khả năng tiếp cận từ một điểm quan sát, còn metrics trong ứng dụng cho biết request rate, error rate, CPU, queue, histogram latency, business events. Kết hợp cả hai để phân biệt hỏng ngoài đường truy cập với lỗi xử lý trong ứng dụng.

## 2. Cơ chế API: /probe và tham số target

Blackbox Exporter phổ biến chạy HTTP ở port **9115**. Endpoint tự giám sát exporter là **/metrics**; endpoint thực hiện kiểm tra đích là **/probe**.

Một yêu cầu minh họa:

~~~text
GET http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fshop.example.org%2Fhealth
~~~

Hai query parameters quan trọng:

| Tham số | Ví dụ | Công dụng |
|---|---|---|
| **target** | **https://shop.example.org/health** | Địa chỉ đích cần exporter kiểm tra |
| **module** | **http_2xx** | Tên module được định nghĩa tại cấu hình exporter, chọn prober và quy tắc kiểm tra |

Có thể gọi thủ công qua **curl**:

~~~bash
curl -G \
  --data-urlencode "module=http_2xx" \
  --data-urlencode "target=https://shop.example.org/health" \
  http://blackbox-exporter:9115/probe
~~~

Dùng **--data-urlencode** hoặc để Prometheus dựng URL giúp tránh lỗi khi target có dấu **:**, **/**, **?** hay **&**. Trong file Prometheus, điền URL nguyên vẹn trong **static_configs.targets**; không cần tự percent-encode URL ở cấu hình target.

Kết quả có thể chứa:

~~~text
# HELP probe_success Displays whether or not the probe was a success
# TYPE probe_success gauge
probe_success 1

# HELP probe_duration_seconds Returns how long the probe took to complete in seconds
# TYPE probe_duration_seconds gauge
probe_duration_seconds 0.134

probe_http_status_code 200
~~~

Các số trên chỉ minh họa. Tên và tập metric cụ thể tùy loại module, exporter và phiên bản. Một probe lỗi **thường vẫn trả HTTP response thành công của chính exporter cùng probe_success 0**; không nên dựa trên HTTP 200 của **/probe** để kết luận website khỏe.

### 2.1. /metrics khác /probe

~~~bash
# Giám sát chính tiến trình exporter:
curl http://blackbox-exporter:9115/metrics

# Thực hiện HTTP probe tới một website:
curl -G --data-urlencode "module=http_2xx" \
     --data-urlencode "target=https://shop.example.org/health" \
     http://blackbox-exporter:9115/probe
~~~

- **/metrics** báo các metric nội tại của exporter, ví dụ Go runtime, process và các thống kê được exporter hỗ trợ.
- **/probe** tạo metric về lần thăm dò một đích cụ thể và được Prometheus scrape theo mỗi target.
- **Không cấu hình job probe với metrics_path: /metrics**, nếu mục đích là kiểm tra website. Một job /metrics riêng rất hữu ích để giám sát Blackbox Exporter như một dịch vụ.

### 2.2. Blackbox Exporter không mặc nhiên biết danh sách đích

Danh sách endpoints được quản lý từ **Prometheus static_configs/file_sd/kubernetes_sd hoặc nguồn discovery khác**. Mỗi target có thể tương ứng một lần gọi **/probe** theo scrape interval. Exporter chỉ biết đích khi nhận tham số target của request đó.

Ví dụ:

~~~text
Targets trong Prometheus:
https://shop.example.org/health
https://payments.example.org/ready
https://accounts.example.org/login

Yêu cầu HTTP tới một Blackbox Exporter:
GET /probe?target=https://shop.example.org/health&module=http_2xx
GET /probe?target=https://payments.example.org/ready&module=http_2xx
GET /probe?target=https://accounts.example.org/login&module=http_2xx
~~~

Phương pháp này tách rõ **vòng đời danh sách dịch vụ cần đo** khỏi **bản triển khai binary exporter**. Khi thêm website mới, có thể chỉ cần thay đổi discovery của Prometheus, không cần mở một exporter riêng cho mỗi website.

## 3. Cấu hình Blackbox Exporter: khai báo các module

Blackbox Exporter đọc một file cấu hình riêng (ví dụ **blackbox.yml**). File này **khác** **prometheus.yml** của Prometheus. Dưới đây là ví dụ module cơ bản:

~~~yaml
modules:
  http_2xx:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: [] # Mặc định chấp nhận mã 2xx.
      preferred_ip_protocol: ip4

  tcp_connect:
    prober: tcp
    timeout: 5s
~~~

- **prober: http:** kiểm tra giao tiếp HTTP với URL đầu vào.
- **prober: tcp:** thử kết nối TCP tới địa chỉ host:port.
- **timeout:** giới hạn thời gian xử lý probe của module, còn phụ thuộc timeout do Prometheus truyền trong scrape.
- **valid_status_codes: []** trong HTTP prober nghĩa là dùng mặc định nhóm thành công **2xx**; để chấp nhận mã khác phải cấu hình có chủ đích, không tự đổi mọi lỗi thành thành công.
- **preferred_ip_protocol:** có thể chọn ưu tiên IPv4 khi môi trường IPv6 chưa sẵn sàng, nhưng đây là lựa chọn theo network thực tế.

Exporter phải được khởi động trỏ tới cấu hình, ví dụ:

~~~bash
blackbox_exporter --config.file=/etc/blackbox_exporter/blackbox.yml
~~~

Đường dẫn, tên binary, cách triển khai container hoặc service manager có thể khác trong môi trường. Không cần chạy lệnh này trên production khi đang học; dùng sandbox/lab được phép.

### 3.1. Các bước thăm dò và kết quả

Một HTTP probe có thể:

1. Phân giải DNS của hostname trong URL.
2. Kết nối TCP tới địa chỉ đích.
3. Thực hiện TLS handshake nếu là HTTPS.
4. Gửi HTTP request theo cấu hình.
5. Xử lý redirect và kiểm tra response/status/body/headers theo module.
6. Xuất metrics, trong đó **probe_success** biểu diễn kết quả đạt tiêu chí của module.

**probe_success=1** chỉ nói rằng **từ vị trí của exporter, với module và thời điểm ấy**, phép kiểm tra thành công. Nó **không chứng minh toàn bộ trải nghiệm người dùng hoặc mọi replica ứng dụng đều khỏe**.

Ví dụ, **http_2xx** có thể thành công khi trang chủ trả 200 nhưng quy trình checkout thực tế lỗi. Muốn kiểm tra nghiệp vụ sâu, cần endpoint readiness/health được thiết kế đúng hoặc quan sát request-level metrics và distributed tracing.

### 3.2. Chọn module theo loại đích

| Đích cần kiểm tra | Module gợi ý | Cách viết target | Kết quả có ý nghĩa |
|---|---|---|---|
| Website HTTPS | **http_2xx** | https://site.example.org/health | HTTP response đạt tiêu chí module |
| API readiness | **http_2xx** | https://api.example.org/ready | Endpoint readiness có thể truy cập |
| TCP port | **tcp_connect** | db.example.org:5432 | Thiết lập được TCP connection |
| DNS resolver | Một module **dns** được khai báo cụ thể | Server DNS theo yêu cầu prober | DNS query thành công theo tiêu chí |
| ICMP tới host | Một module **icmp** đã được khai báo | host.example.org | ICMP probe thành công nếu mạng/permissions cho phép |

**Không truyền URL https://... cho module tcp_connect** đang kỳ vọng host:port. Ngược lại, module HTTP cần URL đầy đủ với scheme theo cấu hình. Đích và module phải tương thích để probe có ý nghĩa.

Một số loại probe cần quyền hệ điều hành, network namespace, DNS policy và firewall thích hợp; ví dụ ICMP thường có yêu cầu quyền raw socket hoặc cơ chế tương đương. Không nâng quyền rộng chỉ để làm một bài thực hành.

## 4. Cấu hình Prometheus: truyền target bằng relabeling

Đây là phần quan trọng nhất của mẫu multi-target exporter. Một job Prometheus dùng **metrics_path: /probe**, cùng **relabel_configs** để chuyển mỗi địa chỉ cần kiểm tra thành query parameter, sau đó đổi địa chỉ scrape sang Blackbox Exporter.

~~~yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s

    params:
      module: [http_2xx]

    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
          - https://accounts.example.org/login
        labels:
          environment: production
          team: platform

    relabel_configs:
      # 1. Giá trị __address__ ban đầu là URL đích.
      - source_labels: [__address__]
        target_label: __param_target

      # 2. Giữ URL đích dưới nhãn instance để truy vấn về sau.
      - source_labels: [__param_target]
        target_label: instance

      # 3. Prometheus thực sự phải scrape Blackbox Exporter.
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**Ba rule phải đúng thứ tự**, vì rule 1 phải đọc **__address__** khi nó **vẫn còn chứa URL thật của website**. Nếu đổi **__address__** sang exporter quá sớm, rule sau có thể làm **target=blackbox-exporter:9115**, dẫn đến exporter đang thử probe chính nó hoặc một địa chỉ sai.

### 4.1. Diễn biến nhãn trước và sau ba rule

Với target đầu tiên **https://shop.example.org/health**:

| Giai đoạn | **__address__** | **__param_target** | **instance** |
|---|---|---|---|
| Discovery/static target | https://shop.example.org/health | Chưa có | Chưa tự gán |
| Sau rule 1 | https://shop.example.org/health | https://shop.example.org/health | Chưa có |
| Sau rule 2 | https://shop.example.org/health | https://shop.example.org/health | https://shop.example.org/health |
| Sau rule 3 | **blackbox-exporter:9115** | https://shop.example.org/health | https://shop.example.org/health |

Từ đó Prometheus gọi logic tương đương:

~~~text
http://blackbox-exporter:9115/probe
  ?module=http_2xx
  &target=https%3A%2F%2Fshop.example.org%2Fhealth
~~~

Trong **time series cuối cùng**:

~~~text
probe_success{
  job="blackbox-http",
  instance="https://shop.example.org/health",
  environment="production",
  team="platform"
} 1
~~~

**__param_target và __address__ là các nhãn nội bộ** dùng dựng HTTP scrape request; chúng không tự trở thành labels lưu vào TSDB. **instance** được đặt có chủ ý để giữ danh tính đích được kiểm tra trong metric.

### 4.2. Vì sao không chỉ đổi __address__?

Nếu chỉ có:

~~~yaml
relabel_configs:
  - target_label: __address__
    replacement: blackbox-exporter:9115
~~~

thì Prometheus scrape **/probe** nhưng **không có tham số target**. Exporter không biết cần kiểm tra URL nào. Ngay cả khi cấu hình params.module đúng, thiếu **target** vẫn là yêu cầu thăm dò không hợp lệ.

Nếu chuyển đúng **__param_target** nhưng không đặt **instance**, Prometheus có thể tự gán instance từ địa chỉ scrape cuối cùng, tức **blackbox-exporter:9115**. Nhiều URL được probe qua cùng exporter sẽ khó phân biệt ở nhãn **instance**, thậm chí gây trùng danh tính series khi các nhãn khác giống nhau. Vì vậy hãy giữ URL đích trong một nhãn bền vững như **instance** hoặc một nhãn **probe_target** được quản trị rõ.

### 4.3. Lỗi phổ biến khi để website là địa chỉ scrape cuối

Nếu quên rule đổi **__address__** sang exporter, Prometheus có thể tìm cách scrape:

~~~text
https://shop.example.org/health/probe?module=http_2xx&target=...
~~~

hoặc URL được ghép không phù hợp với scheme/path của job. Website thông thường không xuất metric Prometheus ở đường đó, nên scrape thất bại hoặc trả nội dung không hợp lệ. Nên kiểm tra **Scrape URL** trên trang **Status → Targets** thay vì chỉ đọc YAML.

### 4.4. Nhãn nội bộ dùng cho URL và nhãn metric dùng cho PromQL

| Nhãn | Dùng ở giai đoạn nào? | Ý nghĩa |
|---|---|---|
| **__address__** | Target relabel và dựng HTTP request | Địa chỉ exporter phải gọi sau cùng |
| **__param_target** | Target relabel, dựng query parameter | Giá trị parameter **target** của /probe |
| **__param_module** | Target relabel, nếu thiết lập | Giá trị parameter **module** của /probe |
| **__metrics_path__** | Target relabel | Path scrape, ở đây là **/probe** |
| **instance** | Được giữ vào time series | Địa chỉ probe thật hoặc tên định danh đích |
| **job** | Được giữ vào time series | Tên scrape job |
| **team**, **environment** | Target labels | Phân nhóm vận hành |

Các nhãn có tiền tố **__** là nhãn nội bộ và thường bị loại trước khi tạo final labels, ngoại trừ những nhãn có vai trò xử lý đặc biệt trong pipeline. **Không viết PromQL với __param_target** để tìm probe: nhãn này không tự tồn tại trong TSDB; sử dụng **instance** hoặc nhãn đích đã lưu.

## 5. Truyền module theo từng target

Một job có **params.module: [http_2xx]** dùng một module mặc định cho mọi probe. Khi vừa kiểm tra HTTPS vừa kiểm tra TCP, có thể tách thành **hai jobs** cho dễ quản trị hoặc dùng **__param_module** để chọn module theo nhãn của từng target.

### 5.1. Hai jobs tách biệt: cách đơn giản, dễ kiểm tra

~~~yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115

  - job_name: blackbox-tcp
    metrics_path: /probe
    params:
      module: [tcp_connect]
    static_configs:
      - targets:
          - db.example.org:5432
          - cache.example.org:6379
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**Ưu điểm:** với hai jobs, mỗi module, nhóm đích, scrape interval, timeout và labels đều được quản trị riêng. Có thể chọn **job="blackbox-http"** hoặc **job="blackbox-tcp"** trong PromQL. Nhược điểm là lặp ba relabel rules; thường đáng chấp nhận với số module nhỏ.

### 5.2. Một job nhiều module qua nhãn probe_module

~~~yaml
scrape_configs:
  - job_name: blackbox-mixed
    metrics_path: /probe
    scrape_interval: 30s
    scrape_timeout: 10s
    params:
      module: [http_2xx]

    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
        labels:
          probe_module: http_2xx
          team: web

      - targets:
          - db.example.org:5432
          - cache.example.org:6379
        labels:
          probe_module: tcp_connect
          team: platform

    relabel_configs:
      # Chỉ nhận các module đã được vận hành phê duyệt.
      - source_labels: [probe_module]
        regex: "http_2xx|tcp_connect"
        action: keep

      # Ghi đè tham số module mặc định theo nhãn target.
      - source_labels: [probe_module]
        target_label: __param_module

      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

Tại runtime:

- Target **https://shop.example.org/health** có **probe_module=http_2xx**; URL scrape chứa **module=http_2xx**.
- Target **db.example.org:5432** có **probe_module=tcp_connect**; URL scrape chứa **module=tcp_connect**.
- Nhãn **probe_module** là nhãn thường, được giữ trên series cuối nếu không bị loại; có thể dùng cho dashboard hoặc định tuyến alert.
- Nhãn **__param_module** là nhãn nội bộ điều khiển tham số URL, không tự xuất hiện trong TSDB.

**Không đặt giá trị module tùy ý từ một nguồn không đáng tin cậy.** Module name phải thực sự tồn tại trong **blackbox.yml**, và việc chọn module quyết định loại thao tác mạng mà exporter được phép thực hiện. Quy tắc keep nêu trên là một lớp hạn chế các giá trị không mong muốn; quyền mạng và bảo vệ endpoint vẫn bắt buộc.

### 5.3. Module timeout và scrape timeout phối hợp thế nào?

Giả sử module **http_2xx.timeout=5s**, Prometheus **scrape_timeout=10s**. Mục tiêu thực tế là probe hoàn thành trong giới hạn chặt hơn, còn đủ thời gian để exporter xuất kết quả qua HTTP.

Nếu đặt **module.timeout=15s** nhưng **scrape_timeout=5s**, Prometheus có thể dừng chờ response trước khi exporter kịp trả kết quả; lúc này **up=0** do scrape timeout và có thể không có sample **probe_success** cho lượt đó.

Một số phiên bản Blackbox Exporter dùng thời gian còn lại trong scrape timeout mà Prometheus truyền qua header làm giới hạn thực tế của probe. Vì vậy không nên coi timeout của module và scrape timeout là hai khoảng thời gian được cộng lại. Cần thiết kế để:

- **scrape_timeout** nhỏ hơn hoặc bằng **scrape_interval** theo yêu cầu cấu hình.
- **module timeout** thấp hơn scrape timeout một khoảng hợp lý cho overhead và mạng.
- Có headroom cho DNS, TCP, TLS, redirect và tải đồng thời.
- Alerting dùng khoảng **for** phù hợp, tránh nhiễu do vài lần timeout ngắn lẻ.

### 5.4. Giữ ngữ nghĩa module khi thiết kế dashboard

Không so sánh trực tiếp giá trị probe_success giữa HTTP, TCP và ICMP như thể chúng kiểm tra cùng một tiêu chí. Một **TCP connect thành công** chỉ xác nhận có kết nối socket; một **HTTP 2xx probe thành công** còn cần HTTP response đáp ứng điều kiện module.

Trong biểu đồ tổng hợp, nên nhóm theo **job**, **probe_module**, **service** hoặc **team** và giải thích điều kiện thành công. Nếu mỗi target có nhiều kiểu probe, các series cần có nhãn phân biệt module để không bị trùng danh tính ở TSDB.

## 6. Từ static targets đến file-based/service discovery

Số đích thường tăng/giảm theo deploy. Không nên phải sửa binary Blackbox Exporter cho từng URL. Prometheus có các cơ chế discovery; ở đây minh họa **file_sd_configs** vì dễ kiểm chứng, rồi liên hệ với Kubernetes và môi trường động.

### 6.1. Tệp discovery chứa đích thật, không chứa exporter

Ví dụ **nội dung file discovery** được quản lý bên ngoài cấu hình chính:

~~~yaml
- targets:
    - https://shop.example.org/health
    - https://payments.example.org/ready
  labels:
    environment: production
    team: web
    service: checkout

- targets:
    - https://staging.example.org/health
  labels:
    environment: staging
    team: web
    service: checkout
~~~

Đây là **dữ liệu minh họa** cho file_sd, không phải tệp cần tạo trong repository bài học này. Phải đặt file ở vị trí được Prometheus đọc và có quy trình cập nhật/kiểm tra quyền truy cập phù hợp.

Prometheus job:

~~~yaml
scrape_configs:
  - job_name: blackbox-http-file-sd
    metrics_path: /probe
    params:
      module: [http_2xx]
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/blackbox-http.yml

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

**Điểm tinh tế:** rule **environment=production** được áp dụng **trước khi thay địa chỉ scrape**. Target staging bị loại **trước HTTP request**, không được probe trong job này. Nếu staging cũng cần theo dõi, dùng job riêng hoặc sửa policy keep có chủ đích.

### 6.2. File SD làm thay đổi target như thế nào?

Khi một URL mới được thêm vào file_sd, Prometheus nạp tập targets mới theo cơ chế file service discovery và tiến hành scrape thông qua exporter. Nếu URL bị xóa, Prometheus ngừng scrape đích đó trong job; các series lịch sử không bị xóa ngay khỏi retention.

Vì vậy cần giám sát cả hai mặt:

- **Probe thất bại:** target vẫn có trong Active targets, **up** thường vẫn 1 nhưng **probe_success=0**.
- **Target không còn được discovery/đã bị relabel drop:** có thể **không có series up/probe_success hiện tại**, vì Prometheus không còn thực hiện scrape cho target đó.

Một hệ thống health inventory cần thêm nguồn đối chiếu số lượng targets mong đợi; chỉ dựa vào **probe_success == 0** không phát hiện đích đã bị xóa khỏi discovery.

### 6.3. Gợi ý khi sử dụng Kubernetes discovery

Ở Kubernetes, đích probe có thể tới từ Services, Ingress hoặc custom discovery. Trong **relabel_configs**, thường phải:

1. Chọn đúng đối tượng/namespace/annotation cần probe.
2. Ghép hostname, scheme, path thành **URL đích** theo một quy ước an toàn.
3. Đưa URL đó vào **__param_target**.
4. Giữ nó thành nhãn **instance** hoặc một nhãn **probe_target** ổn định.
5. Đổi **__address__** sang Service/Pod của Blackbox Exporter.
6. Chỉ giữ labels như **namespace**, **service**, **environment** cần cho dashboard/alerts.

Không sao chép vô điều kiện toàn bộ nhãn Kubernetes vào metric: nhiều metadata thay đổi mỗi lần rollout gây **cardinality/series churn**. Nếu URL của endpoint có hostname động theo Pod UID, cân nhắc dùng Service/DNS ổn định hoặc xác định rõ mục đích probe từng Pod.

### 6.4. Tên miền, địa chỉ IP và vị trí mạng

Địa chỉ target phải có thể **truy cập từ nơi Blackbox Exporter chạy**. Prometheus không trực tiếp mở kết nối tới website ở bước probe; vì thế:

- Prometheus cần kết nối **tới exporter:9115**.
- Exporter cần DNS, routing, proxy/firewall và TLS trust thích hợp để kết nối **tới target**.
- Nếu exporter nằm trong cluster chỉ có mạng nội bộ, probe tới website Internet có thể thất bại dù ứng dụng có thể gọi website qua proxy khác.
- Nếu exporter ở bên ngoài cluster, probe thành công có thể phản ánh **đường truy cập từ bên ngoài**, không phải kết nối nội bộ giữa các Pods.

**Vị trí đặt exporter quyết định ý nghĩa giám sát.** Để đo trải nghiệm từ nhiều vùng mạng, có thể triển khai exporter ở nhiều vị trí và gắn nhãn **probe_location** cho mỗi vùng; cần thiết kế danh tính series khác nhau nếu cùng URL được probe từ nhiều exporter.

## 7. Ý nghĩa của up và probe_success: hai tín hiệu khác nhau

Đây là khác biệt quan trọng nhất khi vận hành multi-target exporter.

- **up**: metric do **Prometheus tạo** để chỉ lần scrape tới **Blackbox Exporter /probe** có thành công ở mức scrape/parse/ingest hay không.
- **probe_success**: metric do **Blackbox Exporter tạo** để chỉ lần **thăm dò target thực** có đạt tiêu chí module hay không.

| Tình huống | up | probe_success | Kết luận đúng |
|---|---:|---:|---|
| Exporter trả metrics hợp lệ, website trả HTTP 200 đúng module | 1 | 1 | Cả đường scrape và probe thành công |
| Exporter trả metrics hợp lệ, website trả HTTP 503 | 1 | 0 | Exporter scrape được nhưng target không đạt HTTP probe |
| Exporter trả metrics hợp lệ, DNS target lỗi | 1 | 0 | Probe thất bại do không kết nối/resolve được target |
| Exporter không truy cập được, /probe trả lỗi HTTP hoặc quá timeout | 0 | Thường thiếu trong lần lỗi | Lỗi đường scrape/exporter hoặc cấu hình |
| Target bị bỏ khỏi discovery | Không còn series mới cho target | Không còn series mới | Không có lần scrape/probe cho target đó |
| Exporter trả metrics hợp lệ, TCP kết nối được nhưng SQL query lỗi | 1 | 1 với tcp_connect | TCP port mở, không chứng minh nghiệp vụ SQL khỏe |

**Không mặc định rằng HTTP 503 của trang web sẽ làm up=0.** Đa số trường hợp Blackbox Exporter vẫn trả một bộ metrics hợp lệ với **probe_success=0**. Một số lỗi exporter (ví dụ module không tồn tại hoặc thiếu tham số bắt buộc) có thể khiến HTTP scrape thất bại, nên cần xem **Last Error** trong Targets UI.

### 7.1. Truy vấn sức khỏe probe

~~~promql
probe_success{job="blackbox-http"}
~~~

Các chuỗi có **value=1** đạt module tương ứng; **value=0** không đạt. Phân nhóm theo instance, service hoặc môi trường để tìm đúng URL.

**Các target thất bại trong probe:**

~~~promql
probe_success{job="blackbox-http"} == 0
~~~

**Exporter scrape thất bại:**

~~~promql
up{job="blackbox-http"} == 0
~~~

Hai biểu thức này bổ sung cho nhau; một biểu thức không thay thế biểu thức còn lại. Trường hợp thiếu metrics do target biến mất khỏi discovery cần giám sát riêng qua inventory hoặc số lượng series/targets dự kiến.

### 7.2. Độ trễ probe

~~~promql
probe_duration_seconds{job="blackbox-http"}
~~~

**probe_duration_seconds** biểu diễn thời lượng probe theo giây và thường có ngữ nghĩa **Gauge**, không phải Counter. Không dùng **rate(probe_duration_seconds[5m])** để diễn giải “thời gian trung bình” như với Counter.

Độ trễ trung bình trong một khoảng, tính trên các **lần probe có sample**, có thể dùng:

~~~promql
avg_over_time(
  probe_duration_seconds{job="blackbox-http"}[10m]
)
~~~

Độ trễ probe lớn nhất quan sát được trong khoảng:

~~~promql
max_over_time(
  probe_duration_seconds{job="blackbox-http"}[10m]
)
~~~

Những kết quả này mô tả các **lần kiểm tra có mẫu**, không phải phân vị latency của mọi request người dùng. Muốn tính p95 ứng dụng thực tế, cần instrumentation Histogram ở ứng dụng hoặc một hệ thống đo chuyên dụng phù hợp.

### 7.3. Tỷ lệ probe thành công trong cửa sổ

~~~promql
avg_over_time(
  probe_success{job="blackbox-http"}[30m]
)
~~~

Vì **probe_success** thường là 0 hoặc 1, trung bình trên 30 phút là tỷ lệ các lần probe **có sample trong cửa sổ** thành công. Ví dụ 18 lần thành công và 2 lần thất bại cho kết quả **0,9**.

**Cảnh báo:** nếu exporter không scrape được, những lần đó có thể **không có probe_success sample** nên không nằm trong mẫu số của phép tính. Vì vậy dashboard/alert phải kiểm tra **up** hoặc một thước đo tình trạng scrape riêng. Không coi **avg_over_time(probe_success)** mặc nhiên là SLA chính xác của toàn bộ hệ thống hay người dùng.

### 7.4. HTTP metrics chi tiết

Tùy HTTP module và exporter version, có thể xuất:

~~~promql
probe_http_status_code{job="blackbox-http"}
~~~

~~~promql
probe_http_duration_seconds{job="blackbox-http",phase="connect"}
~~~

~~~promql
probe_http_duration_seconds{job="blackbox-http",phase="tls"}
~~~

Các phase như resolve, connect, tls, processing, transfer giúp phân biệt DNS/handshake/server response khi metric tương ứng có sẵn. Không giả định mọi loại prober đều phát các metrics HTTP; **tcp_connect** sẽ không cung cấp đầy đủ những series này.

**Không dùng**:

~~~promql
histogram_quantile(0.95, probe_duration_seconds)
~~~

vì **probe_duration_seconds** là duration Gauge của từng lần probe, không phải histogram buckets. Cũng không dùng **increase(probe_success[5m])** như một Counter.

## 8. Recording rules, Alertmanager và dashboard Grafana

Một dashboard probe nên tách ít nhất **hai lớp**: khả năng scrape exporter và kết quả probe target. Nếu chỉ hiển thị một panel “Availability” bằng **up**, bạn có thể có biểu đồ toàn màu xanh ngay khi tất cả website đang trả HTTP 503.

### 8.1. Recording rules cho tỷ lệ thành công và độ trễ

Ví dụ file rule được Prometheus nạp qua **rule_files**:

~~~yaml
groups:
  - name: blackbox-observability
    interval: 30s
    rules:
      - record: blackbox_target:probe_success:ratio30m
        expr: |
          avg_over_time(
            probe_success{job="blackbox-http"}[30m]
          )

      - record: blackbox_target:probe_duration_seconds:max10m
        expr: |
          max_over_time(
            probe_duration_seconds{job="blackbox-http"}[10m]
          )
~~~

Hai recording rules tạo các series **float** mang nhãn kết quả của PromQL. Việc ghi lại biểu thức không làm metric đầu vào biến thành Counter hay Histogram. **Tỷ lệ thành công 30 phút** tính trên các lần probe có sample, không tính thay cho những lần exporter scrape thất bại hoặc target biến mất khỏi discovery.

**Lưu ý tải TSDB:** nếu có hàng nghìn URLs, recording rule được ghi lại **theo từng instance** sẽ tạo thêm hàng nghìn time series. Cân nhắc chỉ lưu các recording rules cần cho dashboard/alerts; không tạo một bản sao cho mọi cửa sổ 1m/5m/10m/30m nếu không có use case.

### 8.2. Alert riêng cho probe thất bại và scrape thất bại

~~~yaml
groups:
  - name: blackbox-alerts
    interval: 30s
    rules:
      - alert: BlackboxProbeFailed
        expr: |
          probe_success{job=~"blackbox-http|blackbox-tcp"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Probe thất bại: {{ $labels.instance }}"
          description: "Kiểm tra loại module, DNS/TCP/TLS/HTTP và vị trí exporter."

      - alert: BlackboxExporterScrapeFailed
        expr: |
          up{job=~"blackbox-http|blackbox-tcp"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được /probe: {{ $labels.instance }}"
          description: "Kiểm tra Blackbox Exporter, network, timeout hoặc cấu hình /probe."
~~~

**BlackboxProbeFailed** báo **đích không đạt probe** khi exporter vẫn trả sample. **BlackboxExporterScrapeFailed** báo **Prometheus không thu được bộ metrics probe** từ exporter; không thể kết luận đích thật có khỏe hay không ở thời điểm này.

Hai alert này có thể phát đồng thời trong điều kiện lỗi phức tạp hoặc trước/sau một lần chuyển trạng thái. Nên cấu hình **Alertmanager grouping, inhibition và routing** theo vận hành để tránh spam mà vẫn không che lấp nguồn sự cố thật.

### 8.3. Alert cho target biến mất khỏi discovery

**probe_success == 0** sẽ **không phát hiện một target không còn tạo series**. Nếu buộc giám sát một endpoint quan trọng theo danh sách được kiểm soát, có thể dùng một alert chỉ định rõ instance:

~~~yaml
groups:
  - name: blackbox-inventory-alerts
    rules:
      - alert: CriticalCheckoutProbeMissing
        expr: |
          absent_over_time(
            probe_success{
              job="blackbox-http",
              instance="https://shop.example.org/health"
            }[5m]
          )
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Không còn kết quả probe cho website checkout quan trọng"
~~~

Biểu thức trên kiểm tra việc **không có sample trong cửa sổ**, không khẳng định nguyên nhân vì exporter hỏng, target bị discovery drop hay rule chọn nhầm. Nó phù hợp cho **một địa chỉ quan trọng được cấu hình rõ ràng**; không tự suy ra mọi URL đã từng được biết tới mà bây giờ biến mất.

Với hàng nghìn URLs động, cần có **inventory nguồn mong đợi** hoặc quy trình kiểm tra số lượng/coverage của discovery. Không cố dùng **absent_over_time** với biểu thức wildcard để nhận danh sách tất cả đích bị xóa nếu không có danh mục đối chiếu.

### 8.4. Tỷ lệ thành công gộp và hạn chế của nó

Muốn biết tỷ lệ probe target thành công trong một thời điểm:

~~~promql
avg(probe_success{job="blackbox-http"})
~~~

Đây là **tỷ lệ các series probe đang có sample** mang giá trị 1 ở thời điểm query. Nó không phải SLO “% người dùng truy cập thành công”, vì một website có lưu lượng một triệu requests có thể được tính ngang với một website rất ít dùng.

Tương tự, **avg_over_time(probe_success[30m])** cho từng target không tự động tính tỷ lệ thành công trên toàn hệ thống khi số lần probe giữa các target khác nhau. Khi cần báo cáo SLO, phải xác định trọng số, số lượng lần thử hợp lệ, vị trí probe và các trường hợp thiếu sample.

### 8.5. Panel Grafana nên có

| Panel | PromQL gợi ý | Câu hỏi vận hành |
|---|---|---|
| **Target status** | probe_success{job="blackbox-http"} | URL nào đang fail? |
| **Exporter scrape status** | up{job="blackbox-http"} | Prometheus còn kết nối được exporter không? |
| **Probe latency** | probe_duration_seconds{job="blackbox-http"} | Endpoint nào chậm từ điểm probe? |
| **HTTP status** | probe_http_status_code{job="blackbox-http"} | HTTP response code đang là gì? |
| **Success ratio 30m** | avg_over_time(probe_success{job="blackbox-http"}[30m]) | Tỷ lệ lần probe có sample thành công trong cửa sổ |
| **TLS certificate age** | (probe_ssl_earliest_cert_expiry - time()) / 86400 | Số ngày còn lại trước khi chứng chỉ quan sát được hết hạn |

**probe_ssl_earliest_cert_expiry** là một timestamp Unix (giây) mà một số HTTP/TLS probes xuất. Chỉ dùng biểu thức khi metric thực sự tồn tại và phản ánh chứng chỉ cần giám sát; có thể không có series với HTTP không dùng TLS hoặc khi TLS handshake không hoàn tất. Với môi trường cần kiểm tra certificate chain/hostname nghiêm ngặt, nên cấu hình module TLS tương ứng và kiểm thử trực tiếp.

Để phát cảnh báo trước khi chứng chỉ hết hạn, có thể cân nhắc biểu thức:

~~~promql
(probe_ssl_earliest_cert_expiry - time()) / 86400 < 14
~~~

Đặt thêm điều kiện kiểm tra probe TLS thực sự có sample và ngữ nghĩa label phù hợp, tránh diễn giải một series bị mất thành chứng chỉ còn hạn. Ngưỡng 14 ngày chỉ mang tính minh họa; chọn theo chính sách cấp mới chứng chỉ của tổ chức.

## 9. Bảo mật: endpoint probe có thể bị lạm dụng

Do Blackbox Exporter nhận **target** từ HTTP query parameter rồi tự mở kết nối tới địa chỉ đó, endpoint **/probe** có thể trở thành một **công cụ truy cập mạng từ xa** nếu mở công khai mà không kiểm soát. Đây là rủi ro gần với **Server-Side Request Forgery (SSRF)**.

### 9.1. Tình huống rủi ro

Một exporter chạy trong private network có thể truy cập một số dịch vụ mà người dùng Internet không trực tiếp tới được. Nếu ai cũng có thể gọi:

~~~text
/probe?target=http://127.0.0.1:...&module=http_2xx
/probe?target=http://internal-service:...&module=http_2xx
~~~

kẻ không có quyền có thể khiến exporter thử truy cập các địa chỉ nội bộ. Dù không nhận được nội dung đầy đủ của dịch vụ đích, **metrics, mã HTTP, thời gian và lỗi** vẫn có thể tiết lộ trạng thái mạng.

Không dùng ví dụ này để thử quét các địa chỉ nội bộ không được cho phép. Đối với môi trường sản xuất, cần coi **/probe** là endpoint nhạy cảm về khả năng mở kết nối, không phải trang metrics public thông thường.

### 9.2. Hàng rào bảo vệ cần triển khai

1. **Giới hạn ai được gọi /probe:** chỉ cho các Prometheus/job có quyền, thông qua firewall, private service, reverse proxy và xác thực phù hợp.
2. **Giới hạn exporter được gọi tới đâu:** network policies, egress ACL, DNS policy, proxy và cơ chế hạn chế vùng mạng theo kiến trúc.
3. **Không cho phép tùy ý chọn module:** chỉ khai báo các module cần thiết và kiểm soát tập giá trị module từ discovery.
4. **Quản lý danh sách targets:** kiểm duyệt file_sd/SD hoặc tài nguyên Kubernetes có thể thay đổi URL.
5. **Không đưa bí mật vào target URL:** user:password, token trong query string hoặc đường dẫn có thông tin nhạy cảm có thể bị đưa vào labels, logs và hệ thống metric storage nếu target được dùng làm **instance**.
6. **Giới hạn tài nguyên:** timeout, concurrency, CPU/memory limits, number of targets, scrape interval phù hợp để tránh lạm dụng làm quá tải exporter.
7. **Bảo vệ cấu hình exporter:** nếu HTTP probe yêu cầu bearer token, basic auth, TLS private key hoặc header đặc biệt, quản lý qua secret storage và RBAC thích hợp; tránh ghi giá trị nhạy cảm vào tài liệu/discovery.

**Không coi lọc target bằng relabeling ở Prometheus là hàng rào an ninh duy nhất.** Nếu endpoint exporter vẫn được truy cập trực tiếp từ máy khác, người đó có thể bỏ qua bộ lọc Prometheus. Cần kiểm soát trực tiếp network/access ở exporter.

### 9.3. Thận trọng với redirect và DNS thay đổi

Một hostname ban đầu tưởng an toàn có thể trả redirect hoặc resolve tới địa chỉ mạng khác tùy thời điểm. Khi dùng allowlist domain/URL, cần cân nhắc:

- Các lần phân giải DNS từ exporter ở mạng thực.
- Chính sách theo redirect, HTTP proxy và CIDR được phép.
- Hỗ trợ IPv4/IPv6, DNS rebinding và cách kiểm soát egress.
- Quyền đọc những host/port mà module TCP/HTTP có thể chạm tới.

Quy tắc **keep** dựa trên một nhãn **team="platform"** không tự kiểm tra URL có trỏ tới private IP hay không. Những chính sách network phải được thực thi ở tầng có thẩm quyền.

### 9.4. Bảo mật dữ liệu metric

Nếu URL chứa query string như **?access_key=...** và URL được đặt vào **instance**, giá trị đó có thể đi vào TSDB, WAL, remote write và dashboard. Vì vậy hãy instrument các endpoint **health/ready không chứa secret trong URL**. Nếu nhất thiết cần authentication, cấu hình trong exporter module hoặc lớp proxy an toàn, và bảo đảm logs/traces không vô tình lộ.

Không chuyển toàn bộ HTTP response body thành một label metric. Prometheus là hệ thống metrics theo chuỗi thời gian, không phải kho lưu trữ response payload hay thông tin định danh cá nhân.

## 10. Capacity planning: nhiều targets cùng dùng một exporter

Một exporter có thể xử lý nhiều probe requests, nhưng không có nghĩa khả năng xử lý vô hạn.

### 10.1. Ước lượng tốc độ probe

Giả sử **600 URLs**, mỗi URL scrape một lần mỗi **30 giây**:

~~~text
600 URLs / 30 giây = trung bình 20 probes/giây
~~~

Nếu mỗi probe trung bình **0,2 giây**, số probe đang chạy đồng thời trung bình lý tưởng có thể gần:

~~~text
20 probes/giây × 0,2 giây/probe ≈ 4 probe đồng thời
~~~

Đây là cách ước lượng bằng quan hệ giữa throughput và thời lượng, **không phải bảo đảm** chỉ có 4 probe đồng thời. Prometheus có thể lên lịch các lượt scrape gần nhau; trong lúc DNS chậm hoặc một loạt timeout 5 giây, số probe chờ đồng thời có thể tăng đáng kể.

### 10.2. Điều gì làm exporter quá tải?

- Số target lớn trong một khoảng scrape ngắn.
- Target chậm, timeout cao, nhiều redirect hoặc TLS handshakes.
- DNS resolver chậm hoặc mạng không ổn định.
- Nhiều Prometheus HA cùng gửi probes tới cùng exporter.
- Module có nhiều bước xử lý hoặc query phức tạp.
- Thiếu CPU, memory, file descriptors hoặc giới hạn outbound connections.
- Exporter phải truyền qua firewall/proxy có connection limit.

**Dấu hiệu:** scrape duration tăng, probe duration tăng trên nhiều targets, exporter CPU/RAM tăng, **up=0** do timeout/throttling, và probe_success có thể giảm hàng loạt từ cùng một vị trí quan sát.

### 10.3. Giảm điểm lỗi tập trung và phân tải

Một Blackbox Exporter duy nhất có thể trở thành **single point of failure**. Khi exporter chết, nhiều websites sẽ mất dữ liệu probe cùng lúc, dù các websites vẫn hoạt động.

Các phương án:

- Chạy **nhiều exporter replicas** và chia targets hoặc bố trí theo từng location.
- Định nghĩa **probe_location**/ **exporter_id** đủ phân biệt khi nhiều exporter cùng probe một URL; tránh hai time series va chạm ở local TSDB.
- Đặt exporter ở những nơi có ý nghĩa đo đạc: trong VPC, từ Internet, từ region khác.
- Giám sát chính exporter qua **/metrics** và availability của API **/probe**.
- Điều chỉnh interval, timeout và số targets một cách có kiểm thử, không đơn thuần tăng timeout vô hạn.

**Lưu ý về HA:** nếu Prometheus A và B cùng probe target qua cùng một exporter, chúng có đường quan sát HA phía Prometheus nhưng vẫn chia sẻ exporter như một điểm lỗi chung. Nếu đặt exporter ở hai vùng mạng khác nhau, probe_success có thể khác nhau do network path: đó không mặc nhiên là dữ liệu trùng nhau để loại bỏ bằng HA dedup.

### 10.4. Cardinality và TSDB

Giả sử mỗi HTTP probe cho ra trung bình **15 samples**, có 600 URLs và mỗi URL có một labelset duy nhất:

~~~text
600 targets × 15 series/target ≈ 9.000 series float
9.000 / 30 giây ≈ 300 samples/giây
~~~

Đây là ví dụ thô, chưa tính tự giám sát, nhãn biến động, các metrics khác hoặc sự khác biệt theo module. Khi thêm **probe_location** với 3 vị trí đo độc lập, số series có thể tăng gần gấp ba nếu cả ba locations cùng probe toàn bộ URLs.

**Một URL có query string động** hoặc **instance dựa trên token/session ID** có thể làm số series tăng nhanh qua mỗi lần cập nhật discovery, ngay cả khi cùng domain. Nên chọn đích ổn định và nhãn có danh mục hữu hạn; phần chi tiết theo request dùng logs/traces.

### 10.5. Quan sát exporter và Prometheus ingest

Nên có một job riêng scrape metrics tự thân của exporter:

~~~yaml
scrape_configs:
  - job_name: blackbox-exporter-self
    static_configs:
      - targets: ["blackbox-exporter:9115"]
~~~

Job này dùng **/metrics** mặc định, không phải **/probe**. Nó giúp biết exporter đang hoạt động và xem các metrics process/Go runtime sẵn có, độc lập với kết quả probe từng website.

Về phía Prometheus có thể theo dõi:

~~~promql
up{job="blackbox-exporter-self"}
~~~

~~~promql
scrape_duration_seconds{job="blackbox-http"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="blackbox-http"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Không coi **scrape_samples_post_metric_relabeling** là Counter; đó là số mẫu của một lần scrape. Muốn ước lượng samples/giây cần xét interval và thực tế số targets, hoặc đo các Counter ingest ở Prometheus. Cũng không suy ra exporter đang quá tải chỉ từ một probe_success=0 khi một website đích thật sự đang lỗi.

## 11. Runbook khi probe thất bại

Chẩn đoán theo đúng thứ tự **discovery → relabeling → HTTP scrape tới exporter → /probe → mạng từ exporter tới target → tiêu chí module**.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không thấy URL trong Active targets | Discovery hoặc relabel keep/drop | Xem discovered/dropped labels trong Status → Targets |
| Scrape URL trỏ thẳng vào website | Chưa thay __address__ | Đổi địa chỉ cuối thành blackbox-exporter:9115 |
| URL /probe không có tham số target | Chưa tạo __param_target hoặc rule sai thứ tự | Đưa __address__ gốc vào __param_target trước khi ghi đè |
| Mọi instance là địa chỉ exporter | Không gán instance theo URL đích | Gán __param_target vào instance |
| up=0, probe_success thiếu | Không scrape được /probe, sai module, timeout | Kiểm tra Last Error, HTTP, DNS, port, scrape timeout |
| up=1 nhưng probe_success=0 | Probe tới đích không đạt | Kiểm tra DNS, TCP, TLS, HTTP response, module |
| TCP probe đạt nhưng ứng dụng lỗi | TCP không đo chức năng nghiệp vụ | Bổ sung health endpoint hoặc application metrics |
| Mất tất cả probes cùng lúc | Exporter quá tải/chết hoặc mạng tới exporter lỗi | Kiểm tra job /metrics của exporter, resource, connectivity |
| URL biến mất nhưng không có alert | Rule probe_success==0 không phát hiện thiếu series | Dùng inventory và cảnh báo mất mẫu ở những URL quan trọng |
| Remote thấy hai lần lưu lượng | HA replicas chưa dedup | Kiểm tra external labels, backend HA config |

### 11.1. Thử từng tầng

~~~bash
# Endpoint tự giám sát exporter:
curl -sS http://blackbox-exporter:9115/metrics

# Probe URL qua exporter, không gọi /metrics của website:
curl -G \
  --data-urlencode "module=http_2xx" \
  --data-urlencode "target=https://shop.example.org/health" \
  http://blackbox-exporter:9115/probe
~~~

Nếu URL đích vẫn fail, kiểm tra từ **mạng/vị trí của exporter**. Thành công từ laptop không chứng minh exporter đang có cùng DNS, egress proxy, firewall và TLS trust.

Trong môi trường lab, có thể truyền **debug=true** để quan sát log probe ở các phiên bản Blackbox Exporter có hỗ trợ. Không bật debug trên job Prometheus bình thường vì response có thể chứa nội dung khác exposition metrics, và log có thể lộ thông tin hạ tầng.

~~~bash
curl -G \
  --data-urlencode "module=http_2xx" \
  --data-urlencode "target=https://shop.example.org/health" \
  --data-urlencode "debug=true" \
  http://blackbox-exporter:9115/probe
~~~

Xem DNS resolve, TCP connect, TLS handshake, redirect, HTTP status và timeout. Sửa nguyên nhân thật; không nới điều kiện HTTP/TLS chỉ để ép **probe_success=1**.

### 11.2. Kiểm tra sau khi sửa

Chạy:

~~~promql
up{job="blackbox-http"}
~~~

~~~promql
probe_success{job="blackbox-http"}
~~~

~~~promql
probe_duration_seconds{job="blackbox-http"}
~~~

Sau khi khôi phục, xác nhận target vẫn có trong inventory, scrape URL chứa đúng module/target, chuỗi **instance** ổn định, các cảnh báo được giải quyết và Grafana nhận đúng dữ liệu. Nếu chỉ remote storage mất metric, kiểm tra **write_relabel_configs**, queue remote write và backend thay vì đổi exporter.

## 12. Bài thực hành: một exporter kiểm tra cả HTTP và TCP

### 12.1. Bối cảnh và yêu cầu

Trong lab có một Blackbox Exporter, một Prometheus, hai URL web và một TCP endpoint được phép kiểm tra. Yêu cầu là:

1. Dùng **một exporter** cho cả ba đích.
2. Module HTTP kiểm tra hai URL; module TCP kiểm tra host:port.
3. Gắn nhãn **probe_location=lab-vn**, **team** và giữ URL đích trong **instance**.
4. Có job riêng theo dõi chính exporter.
5. Có cảnh báo độc lập cho **probe fail** và **scrape fail**.

Các địa chỉ phía dưới chỉ là ví dụ. Đổi thành endpoint có quyền truy cập trong mạng thí nghiệm, không thực hiện scan các hệ thống bên thứ ba ngoài phạm vi được cho phép.

### 12.2. Cấu hình Blackbox Exporter

Ví dụ nội dung **blackbox.yml**:

~~~yaml
modules:
  http_2xx:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: []
      preferred_ip_protocol: ip4

  tcp_connect:
    prober: tcp
    timeout: 5s
~~~

Module HTTP yêu cầu endpoint trả mã 2xx theo mặc định; module TCP chỉ xác nhận mở kết nối. Trong hệ thống thật, chính sách TLS, redirects, proxy, IPv4/IPv6, quyền truy cập và timeout phải theo kiến trúc mạng thực tế.

### 12.3. Cấu hình Prometheus

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: blackbox-lab
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /probe
    params:
      module: [http_2xx]

    static_configs:
      - targets:
          - https://shop.example.org/health
          - https://payments.example.org/ready
        labels:
          probe_module: http_2xx
          probe_location: lab-vn
          team: web
      - targets:
          - db.example.org:5432
        labels:
          probe_module: tcp_connect
          probe_location: lab-vn
          team: platform

    relabel_configs:
      - source_labels: [probe_module]
        regex: "http_2xx|tcp_connect"
        action: keep

      - source_labels: [probe_module]
        target_label: __param_module

      - source_labels: [__address__]
        target_label: __param_target

      - source_labels: [__param_target]
        target_label: instance

      - target_label: __address__
        replacement: blackbox-exporter:9115

  - job_name: blackbox-exporter-self
    static_configs:
      - targets:
          - blackbox-exporter:9115
~~~

Hai file cấu hình trên phục vụ **hai tiến trình khác nhau**. Phải bảo đảm Prometheus gọi được **blackbox-exporter:9115**, và exporter gọi được các URLs/hosts. Kiểm tra Prometheus config trước khi áp dụng:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

### 12.4. Các bước kiểm chứng

1. Từ môi trường được phép, kiểm tra **http://blackbox-exporter:9115/metrics** để biết exporter hoạt động.
2. Vào Prometheus **Status → Targets**, tìm job **blackbox-lab** và kiểm tra có ba đích sau relabel.
3. Với URL đầu tiên, xác minh Scrape URL chứa **/probe**, **module=http_2xx**, **target=https://shop.example.org/health** đã URL-encode đúng.
4. Với TCP target, xác minh **module=tcp_connect** và **target=db.example.org:5432**.
5. Chạy **probe_success{job="blackbox-lab"}**, kiểm tra nhãn **instance** và **probe_module** có giá trị hợp lý.
6. Trong lab, đổi một URL sang endpoint test trả HTTP 503 hoặc thử một TCP port đóng; quan sát **up=1, probe_success=0** khi exporter vẫn trả metrics hợp lệ.
7. Dừng exporter trong lab; quan sát **up=0**, không còn probe_success mới và job exporter-self báo lỗi.
8. Khôi phục exporter/URLs, đợi vài chu kỳ scrape và kiểm tra alerts cùng các panel Grafana.

Không thử làm ngập requests, tắt exporter dùng chung trong production hoặc tự ý quét địa chỉ không được phép. Nếu muốn kiểm tra tình huống lỗi, dùng hạ tầng lab riêng.

### 12.5. Câu hỏi ôn tập

**Câu 1.** Khi Prometheus scrape một website trong ví dụ trên, HTTP request thật sự gửi tới host nào?

**Đáp án:** Prometheus gọi **Blackbox Exporter /probe**; exporter mới mở kết nối tới website.

**Câu 2.** **__param_target** có công dụng gì?

**Đáp án:** Chuyển URL/host:port được chọn ở discovery thành query parameter **target** của request tới exporter.

**Câu 3.** Nếu đổi **__address__** thành exporter trước khi sao chép URL gốc vào **__param_target**, điều gì có thể xảy ra?

**Đáp án:** Parameter target sai hoặc thiếu; exporter có thể probe chính exporter, sai địa chỉ hoặc trả lỗi. Cần giữ URL gốc trước khi thay đổi **__address__**.

**Câu 4.** Vì sao đặt nhãn **instance** từ **__param_target**?

**Đáp án:** Để mỗi series biểu diễn đích thật đang probe, giúp phân biệt URLs/ports qua cùng một exporter và viết alert đúng đích.

**Câu 5.** Điều gì khác nhau giữa **up=0** và **probe_success=0**?

**Đáp án:** up=0 báo scrape tới exporter không thành công; probe_success=0 là exporter đã trả metric và đích không đạt tiêu chí probe. Hai nguyên nhân cần runbook và alerts khác nhau.

**Câu 6.** Một TCP probe thành công có chứng minh database xử lý SQL ổn định?

**Đáp án:** Không. Chỉ kiểm tra mở được TCP socket; cần probe nghiệp vụ hoặc application instrumentation riêng.

**Câu 7.** Muốn tính trung bình thời lượng probe trong 10 phút, dùng **rate(probe_duration_seconds[10m])** đúng không?

**Đáp án:** Không. probe_duration_seconds là Gauge; dùng **avg_over_time(probe_duration_seconds[10m])** trên các samples có mặt.

**Câu 8.** Target biến mất khỏi file_sd có kích hoạt **probe_success == 0** không?

**Đáp án:** Không chắc; khi target không còn được scrape, có thể không có series hiện tại. Cần inventory expected targets và giám sát coverage.

**Câu 9.** Website có vẻ khỏe từ laptop nhưng probe thất bại trong cluster; cần so sánh gì?

**Đáp án:** DNS, egress, firewall, proxy, TLS trust và đường truy cập **từ exporter**, không chỉ từ laptop.

**Câu 10.** Nếu URL chứa access token trong query string và nó trở thành **instance**, rủi ro gì?

**Đáp án:** Token có thể bị lưu vào time series labels, TSDB/WAL, remote write và hiển thị ở dashboard; phải dùng health endpoint không chứa bí mật và cấu hình authentication an toàn.

### 12.6. Mở rộng: probe từ hai vị trí

Giả sử cùng URL **https://shop.example.org/health** được probe từ **vn** và **sg**:

~~~text
probe_success{instance="https://shop.example.org/health",probe_location="vn"} 1
probe_success{instance="https://shop.example.org/health",probe_location="sg"} 0
~~~

Nếu một vị trí probe thất bại, phải điều tra network path riêng trước khi khẳng định dịch vụ lỗi toàn cầu. **probe_location** là dimension có ý nghĩa, không nên bị bỏ đi bởi một cơ chế dedup sai mục đích. Khi số location tăng, tính thêm chi phí probe traffic và cardinality tương ứng.

## 13. Checklist trước production và kết luận

- [ ] Mục tiêu dùng probe được xác định rõ, không thay thế một cách mù quáng metrics nội bộ ứng dụng.
- [ ] **/probe** dùng cho kiểm tra target, **/metrics** dùng cho exporter self-monitoring.
- [ ] Mỗi target có định dạng phù hợp module HTTP/TCP/DNS/ICMP đã khai báo.
- [ ] **__param_target** giữ URL/host:port gốc trước khi thay **__address__**.
- [ ] **instance** chỉ đúng URL đích, không mặc định thành địa chỉ exporter.
- [ ] **__param_module** hoặc **params.module** phản ánh loại probe đã được duyệt.
- [ ] Scrape URL cuối trỏ đến exporter với các query parameters được encode đúng.
- [ ] Alert tách **probe_success=0** và **up=0**; có kiểm tra đích biến mất khỏi discovery.
- [ ] Có nhãn **probe_location**, **team**, **service** vừa đủ và kiểm soát cardinality.
- [ ] Timeout, scrape interval, concurrency, CPU/RAM và egress traffic đã được đánh giá.
- [ ] Exporter được bảo vệ khỏi truy cập **/probe** tùy ý/SSRF; có egress policy và credential handling.
- [ ] URL/labels không chứa bí mật, session ID hoặc dữ liệu người dùng.
- [ ] Có kế hoạch backup exporter/location hoặc chấp nhận rõ ràng điểm lỗi tập trung.
- [ ] Cấu hình được kiểm tra với **promtool**, đã thử trên canary và có hướng rollback.

**Kết luận:** trong mẫu multi-target exporter, Prometheus sở hữu **lịch và danh sách target**, còn exporter sở hữu **logic thăm dò theo module**. Ba thao tác relabel thiết yếu là **__address__ (URL gốc) → __param_target → instance → __address__ (exporter)**. Khi làm đúng, một exporter có thể quan sát nhiều URL/port trong khi Prometheus vẫn lưu metrics phân biệt từng đích. Khi làm sai, bạn có thể probe sai URL, gộp nhầm time series hoặc báo nhầm lỗi exporter thành lỗi website.

**Tiêu chí hoàn thành:** tự cấu hình được HTTP và TCP probes, chứng minh đúng Scrape URL sau relabel, đọc được **up/probe_success**, thiết kế alerts/dashboards an toàn và chẩn đoán lỗi discovery, kết nối exporter, module hoặc target thật.

## Tài liệu tham khảo

1. [Prometheus – Multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): cách truyền target qua relabeling và khác biệt giữa exporter với đích.
2. [Prometheus Blackbox Exporter – README](https://github.com/prometheus/blackbox_exporter): các module, endpoint /probe và ví dụ cấu hình.
3. [Prometheus Blackbox Exporter – Example config](https://github.com/prometheus/blackbox_exporter/blob/master/example.yml): các lựa chọn HTTP/TCP và timeout.
4. [Prometheus – Configuration: scrape_configs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): metrics_path, params, static/file SD, interval và scrape timeout.
5. [Prometheus – Configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): __address__, __param_*, __metrics_path__, RE2 và các action.
6. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): metric **up** và các metrics scrape tự sinh.
7. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): xây dựng alerts với for và annotations.
8. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): avg_over_time, max_over_time, absent_over_time.
9. [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/): kiểm soát labels và cardinality.
10. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): ảnh hưởng lưu trữ TSDB/WAL và retention.
