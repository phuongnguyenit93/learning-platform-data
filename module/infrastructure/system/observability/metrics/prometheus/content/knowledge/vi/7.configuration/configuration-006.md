# Phạm vi của external_labels khi giao tiếp với hệ thống bên ngoài

Một Prometheus server có thể thu thập và lưu dữ liệu hoàn toàn cục bộ, nhưng hệ thống quan sát thực tế còn phải gửi mẫu sang kho dữ liệu dài hạn, đưa metrics lên Prometheus cấp trên, gửi cảnh báo tới Alertmanager và cung cấp API để Grafana truy vấn. Trong các luồng đó, **external_labels** là một cơ chế gắn ngữ cảnh cho dữ liệu **khi Prometheus giao tiếp với hệ thống bên ngoài**, không phải cách thêm nhãn hàng loạt vào mọi chuỗi nằm trong TSDB cục bộ.

Ví dụ một công ty có hai Prometheus độc lập cùng scrape dịch vụ checkout. Muốn hệ thống tiếp nhận bên ngoài biết mẫu đến từ cụm production nào và replica nào, có thể cấu hình **cluster** và **prometheus_replica** tại **global.external_labels**. Tại Prometheus cục bộ, query **up** vẫn có thể không mang hai nhãn đó; khi gửi qua remote write hoặc xuất qua federation, chúng được bổ sung nếu chưa có nhãn trùng tên. Tính chất này quyết định cách viết PromQL, recording/alerting rules, cấu hình HA dedup và quản trị dữ liệu giữa các cụm.

Bài thuộc chương **Cấu hình** của module **OBSERVABILITY_METRICS_PROMETHEUS**, phục vụ mục tiêu học về time series, scrape, discovery/relabeling, PromQL, TSDB, Grafana, recording/alerting rules, hiệu năng và cardinality. Sau khi học, bạn có thể phân biệt phạm vi áp dụng của external labels qua từng đường dữ liệu, tránh trùng nhãn, thử nghiệm kết quả cấu hình và xử lý các lỗi thường gặp khi kết nối hệ thống bên ngoài.

## 1. Khái niệm và cấu hình căn bản

### 1.1. external_labels nằm ở đâu?

Prometheus định nghĩa **external_labels** ở cấp **global** của file cấu hình chính:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    prometheus_replica: prom-a
    region: vn-south

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
~~~

Đây là cấu hình minh họa; các hostname phải tồn tại trong môi trường triển khai. Những nhãn ở **external_labels** được định nghĩa **một lần cho cả Prometheus server**, không phải cho một scrape job cụ thể.

Đừng nhầm:

- **global.external_labels:** nhãn gắn khi server xuất dữ liệu hoặc cảnh báo sang hệ thống bên ngoài theo cơ chế hỗ trợ.
- **scrape_configs[].static_configs[].labels:** nhãn target được thêm vào **các chuỗi scrape thuộc target đó** trước khi ghi vào TSDB.
- **scrape_configs[].relabel_configs:** thay đổi hoặc chọn target trước scrape; có thể tạo nhãn ở local series.
- **scrape_configs[].metric_relabel_configs:** thay đổi hoặc loại sample trước khi ingest vào TSDB; không áp dụng cho các series do scrape tự sinh như **up**.
- **remote_write[].write_relabel_configs:** thay đổi hoặc loại sample **trước khi gửi sang remote endpoint**, áp dụng **sau external_labels**.
- **alerting.alert_relabel_configs:** thay đổi alert **trước khi gửi tới Alertmanager**, áp dụng **sau external_labels**.

Vì vậy, đặt **external_labels** trong mỗi **scrape_configs** là sai phạm vi cấu hình. Nếu muốn mọi query cục bộ trên một job đều có nhãn **team**, cần dùng nhãn target hoặc cơ chế gán nhãn ở đầu vào phù hợp, không dựa vào external labels.

### 1.2. Quy tắc quan trọng nhất: chỉ thêm nhãn còn thiếu

Prometheus bổ sung một nhãn từ **external_labels** **chỉ khi time series/alert chưa có nhãn cùng tên** ở nơi thực hiện giao tiếp. Nếu nhãn đã tồn tại, giá trị hiện có được giữ, external label tương ứng **không ghi đè**.

Ví dụ:

~~~yaml
global:
  external_labels:
    cluster: production-vn
    region: vn-south
    prometheus_replica: prom-a
~~~

Giả sử một series local mang:

~~~text
http_requests_total{job="checkout",instance="checkout-1:8080",region="vn-central"} 1500
~~~

Khi được xuất qua kênh áp dụng external labels, tập nhãn logic trở thành:

~~~text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  region="vn-central",
  cluster="production-vn",
  prometheus_replica="prom-a"
} 1500
~~~

**region="vn-central" vẫn được giữ** vì series đã có nhãn region. Không có sự đảm bảo rằng external label **region="vn-south"** sẽ thay thế nhãn đó.

Hệ quả vận hành: nếu đặt nhãn **cluster** ở cả instrumentation và **external_labels** với giá trị mâu thuẫn, backend có thể nhận dữ liệu với cluster không như dự kiến. Để tránh lỗi, cần thống nhất **chủ sở hữu namespace nhãn**: ví dụ **cluster** và **prometheus_replica** do nền tảng giám sát cấp, **service/route/method** do ứng dụng hoặc discovery cấp.

### 1.3. Bản chất của external labels

Có ba nhận định phải luôn phân biệt:

1. **Chúng không phải metadata được tự động ghi thêm vào mọi sample trong TSDB local.** Dữ liệu scrape không có nhãn **cluster** sẽ vẫn không có nhãn ấy khi truy vấn trực tiếp local Prometheus.
2. **Chúng được đưa vào các luồng giao tiếp bên ngoài có hỗ trợ**, chẳng hạn federation, remote storage/write, Alertmanager và các tương tác remote read được mô tả ở phần sau.
3. **Chúng không thay thế cơ chế phát hiện nguồn hoặc chống trùng lặp.** Chỉ thêm nhãn **prometheus_replica** không tự khiến backend hoặc Grafana biết cách deduplicate hai luồng scrape.

~~~mermaid
flowchart TB
  Target["Ứng dụng / exporter"] --> Scrape["Scrape + target relabeling"]
  Scrape --> MetricRelabel["Metric relabeling"]
  MetricRelabel --> Local["TSDB cục bộ: tên metric + nhãn nội tại"]
  Local --> LocalQuery["Local PromQL / Grafana trỏ trực tiếp"]
  Local --> Remote["Remote write"]
  Local --> Fed["Federation /federate"]
  Local --> Rule["Đánh giá rule cục bộ"]
  Rule --> Alert["Alert gửi Alertmanager"]
  Ext["global.external_labels"] -. "Bổ sung trên đường ra nếu thiếu" .-> Remote
  Ext -. "Bổ sung trên đường ra nếu thiếu" .-> Fed
  Ext -. "Bổ sung khi gửi alert nếu thiếu" .-> Alert
  Ext -. "Không tự làm đổi local TSDB" .-> Local
~~~

**Một ngoại lệ về cách quan sát:** nếu Prometheus cấp trên **scrape lại** đầu ra **/federate**, các nhãn được nguồn xuất ra trở thành thành phần của **series mới được lưu tại Prometheus cấp trên**. Điều đó không có nghĩa TSDB gốc đã bị sửa.

## 2. Bảng phạm vi: nơi nào có external labels?

| Bối cảnh | Có áp dụng external labels? | Cách hiểu |
|---|---|---|
| **Scrape trực tiếp ứng dụng/exporter** | Không tự thêm vào local sample | Labels từ target và metric đi vào TSDB; external labels dùng ở đường giao tiếp ngoài |
| **Local TSDB/WAL** | Không tự ghi thêm nhãn này | Không làm thay đổi danh tính local series chỉ vì khai báo external labels |
| **Local instant/range PromQL** | Không tự thấy nhãn này trên dữ liệu scrape | Các biểu thức phải chọn label thực tồn tại trong local TSDB |
| **Recording rule** | Kết quả ghi local vẫn theo nhãn kết quả rule | External labels không tự đính vào series được ghi bởi recording rule |
| **Alerting rule evaluation** | Biểu thức dùng labels có trong kết quả local | External labels có thể được tham chiếu trong template và thêm khi gửi ra ngoài |
| **Gửi alert đến Alertmanager** | Có, nếu alert chưa có nhãn cùng tên | Tiếp theo là **alert_relabel_configs** trước khi gửi |
| **Remote write** | Có, nếu sample chưa có nhãn cùng tên | Tiếp theo là **write_relabel_configs** trước khi gửi |
| **Federation /federate** | Có khi xuất time series ra ngoài | Prometheus đích nên dùng **honor_labels: true** để giữ nhãn nguồn |
| **Remote read** | Có ảnh hưởng theo hai hướng | Nhãn và bộ lọc theo remote read API, xem mục 6 |
| **Grafana trỏ local Prometheus** | Không tự nhìn thấy external labels | Dashboard có thể khác với query lên backend ngoài |
| **Grafana trỏ kho lưu trữ tập trung** | Có thể nhìn thấy nhãn đã nhận | Tùy dữ liệu backend ingest và cách query layer dedup |

Đọc bảng từ góc nhìn của **một Prometheus cụ thể**. Nếu Prometheus A gửi dữ liệu sang Prometheus B bằng federation, B có **local TSDB riêng** và có thể lưu các nhãn nguồn đã xuất; lúc đó nhãn **không còn là external label “chỉ ở đường ra” đối với B** mà đã trở thành nhãn của sample do B ingest.

### 2.1. Ví dụ local PromQL không nhìn thấy cluster

Giả sử cả checkout targets được scrape thành:

~~~text
up{job="checkout",instance="checkout-1:8080"} 1
up{job="checkout",instance="checkout-2:8080"} 1
~~~

Mặc dù cấu hình có **global.external_labels.cluster=production-vn**, chạy trên local Prometheus:

~~~promql
up{job="checkout"}
~~~

sẽ thấy hai series **như ví dụ ở trên**, không tự thêm **cluster**. Vì thế:

~~~promql
up{cluster="production-vn"}
~~~

thường **không trả hai series ấy**. Không phải vì external_labels “không hoạt động” mà vì query này đang đọc local TSDB và các series đó **không có label cluster**.

Ngoại lệ: nếu target/discovery, metric relabeling hoặc recording rule đã tạo nhãn cluster cho local series, truy vấn local có thể thấy cluster. Phải kiểm tra **nguồn thật sự tạo nhãn**, không suy luận chỉ từ tên nhãn.

### 2.2. Đừng nhầm external_labels với labels của alerting rule

Một alerting rule có thể gắn labels riêng, ví dụ:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Không scrape được checkout {{ $labels.instance }}"
~~~

Labels **severity** và **team** do rule tạo ra. Chúng tồn tại trong đối tượng alert được đánh giá; việc thêm **cluster** và **prometheus_replica** theo global.external_labels diễn ra khi đưa alert ra bên ngoài, và có thể tiếp tục được **alert_relabel_configs** xử lý. Không cần tạo thêm **cluster** vào mọi rule chỉ để gửi nó tới Alertmanager nếu đã có chính sách external labels nhất quán.

## 3. Tác dụng đối với remote write

**Remote write** gửi samples từ Prometheus tới hệ thống nhận bên ngoài, chẳng hạn một kho lưu trữ dài hạn tương thích giao thức. Vì backend có thể nhận dữ liệu từ hàng chục Prometheus, các nhãn **cluster**, **region** và **prometheus_replica** giúp xác định nguồn.

~~~mermaid
flowchart LR
  A["Prometheus A / local TSDB"] --> EA["Thêm external labels A"]
  B["Prometheus B / local TSDB"] --> EB["Thêm external labels B"]
  EA --> WRa["write_relabel_configs A"]
  EB --> WRb["write_relabel_configs B"]
  WRa --> RX["Remote write receiver"]
  WRb --> RX
  RX --> Store["Remote storage / query backend"]
~~~

### 3.1. Cấu hình ví dụ

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: production-vn
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
~~~

**Đây chỉ là ví dụ**, URL đích, bảo mật và quyền xác thực phải khớp backend thực tế. Không giả định mọi hệ thống nhận đều hỗ trợ cùng API path, phiên bản remote write hoặc chính sách HA.

Nếu local TSDB có series:

~~~text
http_requests_total{job="checkout",instance="checkout-1:8080"} 1234
~~~

thì luồng remote write có thể mang labels:

~~~text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  cluster="production-vn",
  prometheus_replica="prom-a"
} 1234
~~~

Chính Prometheus A vẫn lưu và query local series mà **chưa có các nhãn external được thêm ở đường ra**. Nếu backend nhận dữ liệu thành công, query trên backend có thể dùng nhãn **cluster**; kết quả còn phụ thuộc cấu hình dedup và chính sách của backend.

### 3.2. Thứ tự xử lý: write relabel chạy sau external labels

Với cấu hình:

~~~yaml
remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [cluster]
        regex: production-vn
        action: keep
~~~

Những sample được đưa tới bước **write_relabel_configs** đã được gắn **cluster** nếu nhãn này chưa có trước đó. Bởi vậy quy tắc **keep** có thể lọc theo cluster ở đường ra.

**Cảnh báo:** nếu một metric đã có nhãn **cluster=staging**, external label **production-vn** không ghi đè; quy tắc trên sẽ bỏ metric staging khỏi luồng gửi. Đây là một ví dụ cho thấy xung đột nhãn có thể gây dữ liệu thiếu ở backend ngoài.

Nếu cần bỏ một metric khỏi remote storage nhưng vẫn giữ ở local TSDB, có thể lọc theo tên metric:

~~~yaml
remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Dòng **drop** trên chỉ tác động đường gửi remote write đó; nó **không xóa metric khỏi local TSDB**. Nếu phải loại mẫu trước khi lưu cục bộ, đó là một lựa chọn khác ở **metric_relabel_configs**, không phải **write_relabel_configs**.

### 3.3. Mối quan hệ với cardinality và TSDB

Vì external labels được thêm ở đường giao tiếp ngoài, chúng **không mặc nhiên nhân số series trong local TSDB**. Tuy nhiên tại backend tập trung:

- **A và B có nhãn replica khác nhau**: có thể tạo hai series vật lý, mỗi series nhận một nguồn.
- Nếu query cộng cả hai nguồn mà **không dedup**, kết quả đếm lưu lượng có thể bị **nhân đôi**.
- Nếu cấu hình external labels thiếu hoặc trùng không đúng cách, backend có thể không phân biệt các nguồn, tạo rủi ro sample trùng timestamp, out-of-order hoặc sai nhóm dữ liệu, tùy hệ thống nhận.
- Một nhãn như **deployment_id** thay đổi mỗi lần rollout có thể gây **series churn ở remote storage** khi nó nằm trong external labels; cần cân nhắc nhãn ổn định và quy ước định danh.

Không chọn một nhãn chỉ vì đẹp trên Grafana. **Bộ nhãn ở ranh giới remote write là một phần của hợp đồng nhận dạng dữ liệu** giữa scraper và backend.

## 4. Tác dụng đối với federation

Federation cho phép một Prometheus cấp trên thu thập **các chuỗi được chọn** từ endpoint **/federate** của Prometheus nguồn. Đây là giao tiếp giữa hai Prometheus: nguồn xuất samples kèm những nhãn external còn thiếu; nơi nhận lại tiến hành scrape và ingest samples vào TSDB riêng.

~~~mermaid
flowchart LR
  Apps["Checkout targets"] --> P1["Prometheus vùng A"]
  Apps --> P2["Prometheus vùng B"]
  P1 -->|"GET /federate?match[]..."| PC["Prometheus cấp trên"]
  P2 -->|"GET /federate?match[]..."| PC
  PC --> DB[("TSDB của cấp trên")]
~~~

### 4.1. Kiểm thử đầu ra federation ở nguồn

Với Prometheus A có:

~~~yaml
global:
  external_labels:
    monitoring_cluster: region-a
    prometheus_replica: prom-a
~~~

và local series **up{job="checkout",instance="checkout-1:8080"}**, khi gọi:

~~~bash
curl -G \
  --data-urlencode 'match[]=up{job="checkout"}' \
  http://prometheus-a:9090/federate
~~~

đầu ra sẽ có dạng logic tương tự:

~~~text
up{job="checkout",instance="checkout-1:8080",monitoring_cluster="region-a",prometheus_replica="prom-a"} 1
~~~

Ví dụ này chỉ thể hiện **các nhãn quan trọng**; payload federation thực tế còn có định dạng exposition và timestamp tùy lựa chọn giao thức. **match[]** chọn chuỗi dựa trên dữ liệu tại nguồn; không mặc định dùng external label chưa có trong TSDB local làm selector.

### 4.2. Prometheus nhận cần honor_labels: true

Prometheus cấp trên có thể scrape endpoint federation:

~~~yaml
scrape_configs:
  - job_name: federate-regional
    scrape_interval: 30s
    honor_labels: true
    metrics_path: /federate
    params:
      'match[]':
        - '{job="checkout"}'
        - '{__name__=~"job:.*"}'
    static_configs:
      - targets:
          - prometheus-a:9090
          - prometheus-b:9090
~~~

**honor_labels: true** giúp giữ các nhãn do Prometheus nguồn công bố, đặc biệt **job**, **instance** và các nhãn nhận dạng nguồn. Nếu dùng **honor_labels: false** mặc định, khi có xung đột giữa nhãn trong payload và nhãn do job federation gắn vào, phía scrape có thể đổi tên nhãn nguồn thành **exported_job**, **exported_instance** rồi dùng nhãn đích. Điều đó làm mất ý nghĩa phân nhóm nguồn ban đầu.

Hai vấn đề không được trộn lẫn:

- **honor_labels** thuộc bước **scrape dữ liệu ở server nhận**, quyết định cách xử lý nhãn giữa nguồn và nhãn của target job.
- **external_labels** thuộc server nguồn, được bổ sung **khi nguồn xuất dữ liệu**, với quy tắc **chỉ khi nhãn chưa có**. **honor_labels** không làm thay đổi quy tắc này.

Khi server nhận đã ingest dữ liệu federation, các nhãn được nhận là **local labels của server nhận**. Vì vậy query trên Prometheus cấp trên **có thể thấy monitoring_cluster**, dù query cùng metric trực tiếp trên Prometheus nguồn không thấy external label đó.

### 4.3. Federation không tự dedup HA

Nếu Prometheus A và B cùng scrape checkout và cả hai được federate lên một cấp trên, cấp trên có thể nhận **hai series khác nhau** phân biệt bằng nhãn **prometheus_replica**. Chạy:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

trên tập series đã nhân bản **có thể đếm gấp đôi**, trừ khi có thiết kế chọn nguồn hoặc khử trùng thích hợp. **Federation không phải một HA query layer có dedup tự động**, và cũng không phải phương pháp sao lưu toàn bộ TSDB.

Có thể dùng federation cho số liệu tổng hợp đã chọn, nhưng phải xác định quy tắc fan-in, nhãn nguồn, tính liên tục khi replica lỗi và phép cộng có cộng những luồng dữ liệu trùng ngữ nghĩa hay không. Với nhu cầu hợp nhất dữ liệu HA lịch sử và lưu trữ dài hạn, cần xem xét hệ thống truy vấn/lưu trữ hỗ trợ dedup.

## 5. Tác dụng đối với Alertmanager

Prometheus tự đánh giá alerting rules. Khi một alert cần gửi đến Alertmanager, **external labels được bổ sung nếu alert chưa có nhãn cùng tên**, sau đó **alert_relabel_configs** được áp dụng để chuẩn hóa hoặc loại nhãn của alert **trước khi gửi**.

~~~mermaid
flowchart LR
  Expr["PromQL evaluate rule"] --> AL["Alert labels của rule"]
  AL --> Ext["Bổ sung external_labels còn thiếu"]
  Ext --> AR["alert_relabel_configs"]
  AR --> AM["Alertmanager: group, dedup, route"]
  AM --> N["Notification"]
~~~

### 5.1. Một cấu hình Alertmanager đầy đủ

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

Khi cả A và B cùng chạy alerting rules, thông thường nên bảo đảm **nhãn cuối cùng của những alert HA tương đương là giống nhau** để Alertmanager có thể dedup. Ví dụ A có external label **prometheus_replica=prom-a**, B có **prometheus_replica=prom-b**; bước **labeldrop** ở đường gửi alert có thể xóa khác biệt này.

**Không xóa monitoring_cluster** nếu nó phân biệt các cụm thật sự khác nhau. Nếu xóa cả cluster và instance vô điều kiện, có thể gộp hai sự cố khác nhau thành một alert, gây mất tín hiệu vận hành quan trọng.

### 5.2. Phân biệt alert_relabel_configs và relabel_configs của Alertmanager targets

Cấu hình:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

thay đổi **nhãn alert được gửi**.

Trong khi đó, trường:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
      relabel_configs:
        - source_labels: [__address__]
          regex: 'alertmanager-1:9093'
          action: keep
~~~

được dùng để **chọn/điều chỉnh danh sách Alertmanager endpoints**, không phải để xóa nhãn **prometheus_replica** khỏi alert. Đặt logic dedup alert nhầm chỗ sẽ không đạt mục tiêu.

### 5.3. Alert labels có cùng tên với external labels

Nếu alerting rule tạo:

~~~yaml
labels:
  severity: critical
  monitoring_cluster: special-lab
~~~

trong khi global.external_labels khai báo **monitoring_cluster=production-vn**, alert đã có nhãn **monitoring_cluster=special-lab** nên external label không ghi đè. Điều này có thể là chủ đích, nhưng thông thường nên quy ước **nhãn nhận dạng cluster do platform sở hữu** để tránh nhãn cảnh báo định tuyến sai.

Quy tắc dedup phụ thuộc **tập nhãn cuối cùng**, không phụ thuộc annotation text hoặc việc hai Prometheus cùng dùng một biểu thức. Nếu alert từ A có **team="checkout"**, từ B có **team="payments"**, loại bỏ replica label vẫn chưa làm chúng giống nhau.

### 5.4. Phân biệt $labels và $externalLabels trong template

Prometheus cho phép tham chiếu các external labels đã cấu hình khi dựng annotation hoặc labels bằng biến **$externalLabels**:

~~~yaml
groups:
  - name: demo-alerts
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Checkout không scrape được: {{ $labels.instance }}"
          monitoring_origin: "Nguồn giám sát {{ $externalLabels.monitoring_cluster }}"
~~~

Trong template:

- **$labels** là các nhãn của sample/alert được đánh giá, có thể gồm **job**, **instance**, **service**.
- **$externalLabels** cho phép lấy giá trị global.external_labels cho mục đích diễn giải nguồn hoặc hiển thị.

Việc template đọc được external labels **không có nghĩa PromQL expression đang chứa chúng trong local TSDB**. Không dùng **up{monitoring_cluster="production-vn"}** làm điều kiện alerting trên dữ liệu chỉ được gắn external_labels khi gửi ra bên ngoài.

## 6. Remote read: đường ít được chú ý nhưng cũng chịu tác động

**Remote read** cho phép Prometheus truy vấn mẫu từ một hệ thống lưu trữ tương thích remote read API. Khác với remote write là đưa dữ liệu ra, remote read là **đường truy xuất dữ liệu khi query**. External labels có ảnh hưởng tới hai phía theo API remote read và có thể tạo tình huống query rỗng khi cấu hình không thống nhất.

### 6.1. Phía Prometheus phục vụ remote read

Khi một Prometheus phục vụ endpoint **/api/v1/read**, nó có thể **bổ sung external labels vào các time series trong phản hồi**, không cần ghi lại các nhãn ấy vào TSDB. Các bộ lọc phù hợp được xử lý để truy vấn TSDB vẫn thực hiện được.

### 6.2. Phía Prometheus sử dụng remote read

Theo tài liệu Prometheus remote read API, phía yêu cầu có thể dùng external labels của chính nó như **equality matchers bổ sung**, rồi loại chúng khỏi phản hồi theo cơ chế xử lý. Trong cấu hình **remote_read**, trường:

~~~yaml
remote_read:
  - url: https://remote-storage.example.net/api/v1/read
    filter_external_labels: true
~~~

được sử dụng để quyết định có dùng external labels làm bộ lọc lên remote read endpoint hay không; **true** là giá trị mặc định trong tài liệu cấu hình tương ứng.

**Hệ quả:** nếu Prometheus đang query có **monitoring_cluster=production-vn** nhưng backend không có nhãn đó hoặc chỉ có **monitoring_cluster=staging**, bộ lọc có thể làm remote read không trả dữ liệu. Khi chẩn đoán phải đối chiếu cấu hình external labels trên hai phía và xem bộ dữ liệu remote đã được ghi bằng nhãn nào, không vội kết luận network/TSDB bị lỗi.

Remote read API còn có những lưu ý về tính ổn định và hỗ trợ theo phiên bản; cần kiểm tra phiên bản và backend cụ thể trước khi dùng nó như cơ chế truy vấn dài hạn mặc định. **Không nhầm remote read với remote write**, và không suy luận rằng một luồng remote write thành công thì mọi query remote read đều có cùng nhãn, cùng retention hoặc cùng dữ liệu.

## 7. Thiết kế external labels cho cặp Prometheus HA

Một cặp Prometheus **active-active** thường cùng scrape target và tự lưu local TSDB. Để backend bên ngoài phân biệt hai nguồn, cần một nhóm nhãn chung và một nhãn khác nhau giữa các replicas.

### 7.1. Ví dụ A và B

**Prometheus A**:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: checkout-prod-vn
    prometheus_replica: prom-a
~~~

**Prometheus B**:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: checkout-prod-vn
    prometheus_replica: prom-b
~~~

Các job scrape và rules của A/B có thể giống nhau; mỗi máy dùng TSDB riêng. Khi chuyển mẫu sang backend ngoài:

~~~text
# A
http_requests_total{
  job="checkout", instance="checkout-1:8080",
  monitoring_cluster="checkout-prod-vn",
  prometheus_replica="prom-a"
}

# B
http_requests_total{
  job="checkout", instance="checkout-1:8080",
  monitoring_cluster="checkout-prod-vn",
  prometheus_replica="prom-b"
}
~~~

Đây là **hai nguồn quan sát của cùng target**. Giá trị Counter/timestamp cũng có thể chênh nhau nhẹ do lịch scrape. Nếu một hệ thống truy vấn bên ngoài được cấu hình để **deduplicate theo prometheus_replica trong cùng monitoring_cluster**, nó có thể hiển thị một chuỗi logic. Nhưng **bản thân Prometheus không tự biết hai external label sets này cần được dedup như thế nào**.

### 7.2. Lưu ý theo backend: không có một cờ dedup dùng chung

Các hệ thống như **Thanos**, **Grafana Mimir** và những backend hỗ trợ HA có cách xác định **cluster/replica labels** và chính sách ingest/query khác nhau. Một số hệ thống thực hiện dedup khi truy vấn, một số hỗ trợ nhận dữ liệu HA rồi loại bản sao ngay trên đường ingest, hoặc cơ chế tương đương theo cấu hình.

Vì vậy không được lấy một ví dụ YAML external_labels ở Prometheus rồi khẳng định **đã bật HA dedup**. Cần đọc cấu hình **receiver/query** của đúng sản phẩm được vận hành.

Đối với Grafana:

- **Datasource là Prometheus A trực tiếp:** thấy dữ liệu local của A, thông thường không thấy external labels như một phần series gốc.
- **Datasource là Prometheus B trực tiếp:** tương tự nhưng từ B.
- **Datasource là query backend chung:** có thể thấy monitoring_cluster, prometheus_replica hoặc một kết quả đã dedup bỏ replica label, tùy backend và chế độ query.

Một biểu đồ **sum(rate(http_requests_total[5m]))** trả kết quả gấp đôi khi query chung là dấu hiệu cần xem **dedup**, không phải lý do tự động nhân đôi hệ số chuẩn hóa trong PromQL.

### 7.3. Cách đặt tên và duy trì ổn định

Nên chọn nhãn có ngữ nghĩa rõ ràng:

| Nhãn minh họa | Cấp phạm vi phù hợp | Lưu ý |
|---|---|---|
| **monitoring_cluster** | Cụm Prometheus logic | Cùng giá trị giữa replicas của một cụm HA |
| **prometheus_replica** | Một Prometheus replica | Khác nhau giữa replicas cần phân biệt; ổn định qua restart |
| **region** | Vùng đặt server giám sát hoặc vùng nguồn dữ liệu | Chỉ dùng nếu mô tả đúng dữ liệu xuất |
| **environment** | prod/staging/dev | Cân nhắc nếu một server scrape nhiều environment |
| **tenant** | Khóa phân vùng backend khi thiết kế yêu cầu | Không tự coi đây là cơ chế phân quyền; nhãn không thay thế xác thực |

Một external label **prometheus_replica** là Pod UID thay đổi sau mỗi restart có thể tạo **churn trên remote storage**. Nên dùng định danh ổn định của replica, ví dụ một tên replica trong StatefulSet, nếu phù hợp với kiến trúc.

Không cho hai Prometheus **khác nguồn nhưng không phải replicas** vô tình dùng cùng tất cả external labels nếu backend cần phân biệt. Ngược lại, không gắn một nhãn **cluster** quá cụ thể mà thay đổi mỗi lần deploy, vì dữ liệu sẽ bị chia thành nhiều danh tính lịch sử ở backend.

## 8. Các lỗi nhãn thường gặp và hậu quả

### 8.1. Sử dụng global external label để mô tả dữ liệu thuộc nhiều môi trường

Giả sử Prometheus A scrape cả **checkout-prod** lẫn **checkout-staging**, nhưng cấu hình:

~~~yaml
global:
  external_labels:
    environment: production
~~~

Nếu các series staging chưa có nhãn **environment**, khi xuất dữ liệu ra ngoài chúng cũng bị bổ sung **environment=production**. Đây là **nhãn sai về mặt ngữ nghĩa**.

Cách tốt hơn: đưa nhãn workload **environment** vào từng target/job theo discovery, và chỉ để global external labels mô tả **máy/cụm giám sát** như **monitoring_cluster** và **prometheus_replica**. Ví dụ:

~~~yaml
global:
  external_labels:
    monitoring_cluster: central-scrapers
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout-prod
    static_configs:
      - targets:
          - checkout-prod-1:8080
        labels:
          environment: production

  - job_name: checkout-staging
    static_configs:
      - targets:
          - checkout-staging-1:8080
        labels:
          environment: staging
~~~

Khi phát sang backend ngoài, mỗi series giữ environment đúng; nhãn monitoring_cluster mô tả nơi dữ liệu được thu thập. Không nhầm **cụm Prometheus** với **cụm ứng dụng** nếu một scraper phục vụ nhiều nhóm target.

### 8.2. Xung đột giữa các nguồn nhãn

Xem bảng:

| Trạng thái | external_labels | Nhãn ở local series/alert | Khi xuất ra ngoài |
|---|---|---|---|
| Nhãn còn thiếu | cluster=prod | Không có cluster | Được bổ sung cluster=prod |
| Nhãn đã tồn tại và giống nhau | cluster=prod | cluster=prod | Giữ cluster=prod |
| Nhãn đã tồn tại nhưng khác | cluster=prod | cluster=lab | Giữ cluster=lab |
| Local series có nhãn từ target discovery | region=vn-south | region=vn-north | Giữ region=vn-north |
| Một rule alert đã gắn nhãn riêng | team=platform | team=checkout | Giữ team=checkout |
| Có write_relabel_configs sau external_labels | cluster=prod | Không có cluster | Sau khi bổ sung, relabel có thể tiếp tục sửa/loại nhãn trên đường gửi |

Nếu backend ngoài báo thiếu một nhãn expected, không chỉ kiểm tra **global.external_labels**; phải kiểm tra xem series đã có nhãn trùng ở local TSDB hay **write_relabel_configs** đã xóa/đổi nhãn đó ở đường ra.

### 8.3. Thay external label không đổi lịch sử local, nhưng có thể đổi danh tính ở backend

Giả sử trước ngày triển khai Prometheus A gửi:

~~~text
up{job="checkout",monitoring_cluster="prod-old",prometheus_replica="prom-a"}
~~~

Sau khi đổi external_labels thành **prod-new**, những mẫu mới có thể được gửi thành:

~~~text
up{job="checkout",monitoring_cluster="prod-new",prometheus_replica="prom-a"}
~~~

Backend xem hai bộ nhãn là **hai series khác nhau**. Không có quá trình tự động đổi nhãn tất cả historical samples từ **prod-old** sang **prod-new**. Dashboard đang lọc **monitoring_cluster="prod-old"** có thể ngừng thấy dữ liệu mới, dù local Prometheus vẫn scrape khỏe.

Vì vậy phải **lập kế hoạch đổi nhãn** tương tự một thay đổi schema:

1. Thống kê nơi phụ thuộc nhãn: Grafana variables/panels, recording rules, alerts, retention policy, HA dedup và phân quyền backend.
2. Xác định việc đổi tên nhãn/giá trị có tạo series mới hay làm backend coi dữ liệu là cluster khác.
3. Điều chỉnh dashboard/rules cùng thời điểm triển khai; cân nhắc khoảng chuyển tiếp có thể truy vấn cả old/new.
4. Theo dõi ingestion, churn và query trên backend ngoài trong thời gian đầu.
5. Ghi lại thay đổi và giữ định danh replica ổn định ở những lần restart tiếp theo.

Không dùng **write_relabel_configs** để xóa replica label bừa bãi: nếu backend dựa vào nó để phân biệt các bản scrape HA, thao tác này có thể khiến hai nguồn bị xem là một series, làm xử lý duplicate/out-of-order phụ thuộc backend và phá hỏng dedup.

### 8.4. Không dùng external labels làm “vật thay thế” phân quyền

Nhãn **tenant**, **team** hay **cluster** là metadata dùng để định danh và lọc dữ liệu. Nó không tự cung cấp xác thực, phân quyền hay mã hóa. Nếu backend dùng nhãn để phân vùng tenant, hệ thống nhận vẫn phải thiết lập **cơ chế tenant authentication và authorization** thực sự.

Không đưa **password**, **access token**, email, PII hoặc thông tin người dùng vào external_labels. Chúng có thể được gửi tới remote storage, federation endpoints và hệ thống cảnh báo.

### 8.5. Phân biệt với external URL

Tùy chọn chạy Prometheus **--web.external-url** mô tả URL công khai của web UI, hữu ích để dựng link trong cảnh báo. Nó **khác hoàn toàn** với **global.external_labels**:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.external-url=https://prometheus.example.net/
~~~

Đổi web external URL không tự thêm nhãn cluster/replica vào samples; đổi external_labels không tự cấu hình link web đúng. Không dùng hai tính năng thay thế cho nhau.

## 9. Checklist thiết kế external_labels trước production

### 9.1. Câu hỏi xác định phạm vi

Trước khi chọn nhãn, trả lời:

- Prometheus này scrape **một hay nhiều cụm ứng dụng/environments**?
- Dữ liệu sẽ gửi ra **remote write, federation, Alertmanager hay remote read**? Có thêm query layer không?
- Cần phân biệt **cluster** và **replica** ở tầng backend như thế nào?
- Bộ nhãn này **có duy nhất ở những nơi cần duy nhất** và **giống nhau ở những nguồn HA cần dedup** không?
- Nguồn instrumentation/discovery có thể đã tạo nhãn trùng tên không?
- Backend ngoài có cơ chế **dedup HA** không; nó yêu cầu tên label nào?
- Alertmanager có cần **loại replica label** khỏi alert cuối cùng để dedup hay không?
- Có dashboard/rules nào giả định external label đã hiện diện trong **local PromQL** không?
- Khi replica thay đổi node/pod, nhãn định danh **có ổn định** không?
- Đã có kế hoạch cập nhật consumer khi **đổi giá trị external label** chưa?

Một nhãn **monitoring_cluster=prod** có thể hợp lý khi toàn bộ server chỉ quan sát production, nhưng không phải lựa chọn đúng nếu cùng server thu thập nhiều environments và trường đó cần mô tả nguồn workload. Phải diễn đạt rõ “nguồn” trong thiết kế.

### 9.2. Lựa chọn tên và giá trị label

Giữ tên **ngắn, ổn định, dễ hiểu và thống nhất**. Tên nhãn nên tuân quy tắc đặt tên Prometheus. Không lạm dụng các nhãn nội bộ có tiền tố **__**, vốn thường dành cho metadata/relabel nội bộ.

Gợi ý mẫu:

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a
    monitoring_region: vn-south
~~~

Nếu dùng hệ thống backend yêu cầu chính xác **cluster** và **replica**, tuân theo hợp đồng của sản phẩm; các tên **monitoring_cluster** và **prometheus_replica** ở trên chỉ minh họa. Đặt tên khác sẽ không tự giúp dedup khi backend được cấu hình theo tên khác.

Không đưa hàng chục trường động vào external_labels. Mặc dù external labels không làm thay đổi local TSDB, những trường thay đổi thường xuyên vẫn có thể làm tăng churn ở nơi nhận dữ liệu bên ngoài.

## 10. Kiểm tra cấu hình và chứng minh phạm vi bằng quan sát

Cần kiểm tra cả **định dạng YAML**, **nhãn thực trên local TSDB**, **nhãn trong payload federation**, **bản ghi tại backend ngoài** và **alert đã gửi**. Kiểm tra chỉ một tầng sẽ dễ kết luận sai.

### 10.1. Kiểm tra cấu hình

Trước khi thay đổi trên hệ thống đang chạy:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Lệnh **promtool** kiểm tra cấu hình theo khả năng phiên bản đang dùng; nó không xác nhận backend ngoài đã nhận dữ liệu, nhãn HA dedup đã đúng hoặc query local sẽ có external labels.

Sau khi áp dụng cấu hình bằng quy trình reload/restart của đơn vị vận hành, có thể xem cấu hình **đang được load** tại UI Status → Configuration hoặc API:

~~~bash
curl -s http://localhost:9090/api/v1/status/config
~~~

**Bảo vệ quyền truy cập** endpoint quản trị/trạng thái vì cấu hình có thể chứa thông tin hạ tầng và các tham chiếu nhạy cảm. Không tải nguyên nội dung cấu hình production lên hệ thống công khai để “debug”.

### 10.2. So sánh local PromQL và federation

**Bước A — local:** trên Prometheus A có external label **monitoring_cluster=production-vn**, query:

~~~promql
up{job="checkout"}
~~~

Nếu nhãn chỉ tồn tại trong external_labels thì kết quả của mỗi series không hiển thị nhãn **monitoring_cluster**.

**Bước B — query với nhãn external:**

~~~promql
up{job="checkout",monitoring_cluster="production-vn"}
~~~

Có thể trả rỗng ở local Prometheus — kết quả này phù hợp với thiết kế khi local series chưa có nhãn ấy.

**Bước C — federation trên nguồn:**

~~~bash
curl -G \
  --data-urlencode 'match[]=up{job="checkout"}' \
  http://localhost:9090/federate
~~~

Quan sát nhãn **monitoring_cluster=production-vn** và **prometheus_replica=prom-a** trong payload. Đối chiếu lại series đã có nhãn trùng từ đầu để kiểm tra quy tắc giữ giá trị local.

**Bước D — hệ thống nhận:** nếu có Prometheus cấp trên hoặc query backend, truy vấn metric tương ứng trên đó và kiểm tra các nhãn đã ingest. Đừng coi câu trả lời của nguồn federation là bằng chứng dữ liệu chắc chắn đã tới backend cuối cùng.

### 10.3. Kiểm tra remote write mà không nhầm với lỗi scrape

Nếu local Prometheus có dữ liệu nhưng backend ngoài thiếu:

1. Kiểm tra target có scrape thành công không (**up**, trạng thái target).
2. Kiểm tra local metric name, nhãn **job/instance** và **global.external_labels** thực tế.
3. Kiểm tra **write_relabel_configs** có lọc hoặc thay nhãn hay không.
4. Kiểm tra remote write queue, lỗi gửi, backlog và tình trạng endpoint nhận.
5. Truy vấn trực tiếp backend ngoài bằng **nhãn cluster/replica được mong đợi**, nhưng cũng thử truy vấn không lọc các nhãn đó để phát hiện mâu thuẫn.
6. So sánh số liệu từ A và B trước khi bật/tắt dedup để tránh đọc sai gấp đôi request rate.

Một local series khỏe **không bảo đảm** remote write đã gửi/được nhận hoặc backend đã index thành công. Đồng thời một backend thiếu nhãn không chứng tỏ local TSDB đã ghi dữ liệu sai.

### 10.4. Kiểm tra alerting HA

Trong một môi trường thí nghiệm an toàn:

1. Cấu hình hai Prometheus A/B có cùng **monitoring_cluster**, khác **prometheus_replica**.
2. Đặt alerting rule giống nhau về tên và labels, cho nó firing với cùng một target thử nghiệm.
3. Quan sát alert tại Alertmanager hoặc API nhận alerts; kiểm tra nhãn cuối cùng.
4. Nếu hai alert khác nhau **chỉ vì prometheus_replica**, áp dụng **alert_relabel_configs labeldrop** ở cả A/B theo thiết kế HA.
5. Xác minh Alertmanager xem những alert tương đương là cùng danh tính và vẫn phân biệt được hai sự cố ở **hai cluster khác nhau**.
6. Nếu A/B có các nhãn khác nhau không phải replica, xem lại **source labels** và rules; không xóa bừa mọi nhãn chỉ để dedup.

Một Alertmanager chỉ nhận alert từ một Prometheus đang hoạt động không chứng minh rằng HA/dedup đúng; cần thử trường hợp **cả hai cùng gửi** và **một replica bị ngừng**.

## 11. Xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Local PromQL **up{monitoring_cluster="production-vn"}** rỗng | monitoring_cluster chỉ là external label, chưa có trong local TSDB | Query local bằng nhãn thực; kiểm tra đầu ra federation/remote |
| Dữ liệu backend thiếu **monitoring_cluster** | Cấu hình chưa được load; write relabel đã bỏ nhãn; series có nhãn trùng tên | Kiểm tra config thực, nhãn local, thứ tự relabel, payload/ingest |
| Backend có monitoring_cluster sai | Metric/target/rule đã mang nhãn cùng tên và external không overwrite | Chuẩn hóa nguồn sở hữu nhãn; sửa upstream labels |
| Một truy vấn trên backend trả gấp đôi traffic | Hai replica cùng scrape và chưa dedup | Kiểm tra replica labels, dedup cấu hình và query |
| Đưa cả A/B qua federation bị double-count | Federation nhận hai series HA nhưng không dedup | Chọn nguồn/tổng hợp theo kiến trúc hoặc dùng query HA |
| Alert cùng nội dung xuất hiện hai lần | Nhãn cuối của hai alert khác nhau (thường replica) | Dùng alert_relabel_configs đúng phạm vi, bảo toàn nhãn phân biệt sự cố |
| Alert cluster không đúng | Nhãn rule đã ghi đè về ngữ nghĩa hoặc global label gắn sai phạm vi | Xác định chủ sở hữu nhãn, kiểm tra full label set |
| Remote read trả rỗng nhưng local query có dữ liệu | Bộ lọc external labels phía query không khớp backend | Kiểm tra filter_external_labels, bộ matchers, dữ liệu remote |
| Sau đổi external label, dashboard mất dữ liệu mới | Backend thấy một series identity mới; panel còn lọc nhãn cũ | Lập kế hoạch đổi nhãn, cập nhật dashboard và rule |
| Nhãn replica thay đổi mỗi lần restart | Dùng tên pod/UID không ổn định | Định danh replica ổn định, kiểm soát churn |
| Dùng honor_labels mà nhãn external vẫn không overwrite | honor_labels chỉ quyết định xử lý conflict ở bước scrape | Giữ đúng quy tắc external labels: chỉ thêm khi thiếu |
| Người dùng nhầm external URL với external_labels | Hai tùy chọn có chức năng khác nhau | Kiểm tra --web.external-url và global.external_labels tách biệt |

**Thứ tự chẩn đoán thực tế:** kiểm tra *config đã load → nhãn local thật → kênh giao tiếp ngoài → bước relabel của kênh → nhãn tại receiver/query → hệ quả với rules và Grafana*. Quy trình này tránh những lần sửa nhãn tùy tiện gây thay đổi identity hàng loạt ở remote storage.

## 12. Bài thực hành: một metric, bốn góc nhìn

**Bối cảnh:** hệ thống có hai Prometheus HA, một ứng dụng checkout, một backend nhận remote write, một Alertmanager và một dashboard Grafana. Mục tiêu là hiểu chính xác external labels ở từng điểm.

### 12.1. Chuẩn bị cấu hình lab

Cấu hình cho **Prometheus A**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    monitoring_cluster: lab-checkout
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-1:8080"]

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

Cấu hình **Prometheus B** giống A về scrape/rules/Alertmanager nhưng **prometheus_replica: prom-b** và sử dụng **data directory/volume độc lập**. Đây là lab giả định: backend remote write chưa được khai báo vì endpoint phụ thuộc hệ thống bạn dùng; chỉ thêm remote_write nếu có receiver thử nghiệm tương thích và được phép gửi dữ liệu.

### 12.2. Câu hỏi và bài kiểm tra

**Thử nghiệm 1 — local TSDB:** trên A chạy:

~~~promql
up{job="checkout"}
~~~

Hãy quan sát tập labels. Nếu series chưa có monitoring_cluster từ target, nó sẽ không tự hiện ra trong local PromQL. Sau đó chạy:

~~~promql
up{monitoring_cluster="lab-checkout"}
~~~

Nếu rỗng, hãy giải thích **tại sao điều này không chứng minh external_labels bị lỗi**.

**Thử nghiệm 2 — federation:** gọi:

~~~bash
curl -G \
  --data-urlencode 'match[]=up{job="checkout"}' \
  http://prometheus-a:9090/federate
~~~

So sánh labels với local query. Viết lại những nhãn được bổ sung ở đường federation và kiểm tra trường hợp target vốn đã có nhãn trùng.

**Thử nghiệm 3 — remote write:** nếu có receiver lab, thêm cấu hình remote_write cho A và B. Tại backend:

- Xác nhận dữ liệu có **monitoring_cluster=lab-checkout**.
- Kiểm tra A và B được phân biệt bằng **prometheus_replica**.
- Tính thử request rate có và không có cấu hình dedup ở nơi hỗ trợ.
- Ghi lại điều kiện nào làm kết quả double-count thay vì coi đó là traffic thật.

**Thử nghiệm 4 — cảnh báo HA:** tạo một lỗi scrape trên checkout, để hai replicas cùng báo. Kiểm tra nhãn cuối của alert sau **alert_relabel_configs** và cách Alertmanager nhóm/dedup. Không yêu cầu bỏ nhãn **monitoring_cluster**; nhãn này giúp tách biệt các cụm giám sát.

**Thử nghiệm 5 — xung đột nhãn:** tạo một series lab có **monitoring_cluster=some-other-cluster** ngay tại nguồn. Xem khi đi qua remote write/federation, external label cùng tên có ghi đè hay không. Dự kiến **giữ nhãn đã có**, từ đó điều tra cấu hình label ownership.

**Thử nghiệm 6 — đổi tên nguồn:** chỉ trên môi trường lab, đổi **monitoring_cluster** ở A, reload cấu hình, rồi kiểm tra nhãn mới ở dữ liệu đi ra. Trên remote backend, đánh giá series identity trước/sau thay đổi; đừng giả định lịch sử được rewrite.

### 12.3. Câu hỏi tự đánh giá

1. **Có external_labels.cluster=prod, vì sao local up{cluster="prod"} có thể rỗng?** Vì external labels không tự bổ sung vào các series lưu cục bộ.
2. **Remote write có thể lọc theo external label cluster không?** Có, vì write_relabel_configs chạy sau khi bổ sung external labels trên đường gửi.
3. **Nếu exporter đã xuất cluster=staging, external_labels.cluster=prod thì gửi ra ngoài mang giá trị gì?** Giữ cluster=staging, do nhãn cùng tên đã có.
4. **honor_labels: true làm external label ghi đè nhãn nguồn không?** Không. honor_labels xử lý xung đột giữa nhãn dữ liệu scrape và nhãn do scrape target đặt, không thay đổi quy tắc external labels.
5. **Hai Prometheus có replica label khác nhau đã đủ HA dedup chưa?** Chưa. Cần backend/query hỗ trợ và cấu hình theo đúng tên nhãn/nhóm HA.
6. **Cần dùng bước relabel nào để bỏ replica label khỏi alert gửi tới Alertmanager?** alerting.alert_relabel_configs, sau bước bổ sung external labels.
7. **Nếu đổi external label cluster, có cần cập nhật dashboard backend không?** Có thể cần, vì nhãn định danh series mới ở nơi nhận có thể khác bộ nhãn của dữ liệu lịch sử.
8. **Remote read có luôn bỏ qua external labels của bên query không?** Không. Theo API/cấu hình, chúng có thể được dùng làm matchers để lọc dữ liệu, và mismatch có thể gây kết quả rỗng.

### 12.4. Tiêu chí hoàn thành

Người học hoàn thành khi có thể:

- Nêu chính xác **phạm vi global.external_labels** và nguyên tắc **chỉ bổ sung nhãn còn thiếu**.
- Chứng minh **local TSDB/PromQL** khác **remote write** và **federation** về nhãn được thấy.
- Phân biệt **write_relabel_configs**, **metric_relabel_configs**, **alert_relabel_configs** và **honor_labels**.
- Thiết kế **monitoring_cluster/replica** ổn định cho hai Prometheus HA, giải thích khi nào backend cần dedup.
- Phát hiện và xử lý nhãn bị xung đột, remote read matcher sai, cảnh báo trùng và dashboard mất dữ liệu sau đổi label.
- Viết được checklist để kiểm tra thay đổi nhãn trước khi triển khai production.

## Ghi nhớ nhanh

- **external_labels thuộc global, áp dụng khi giao tiếp với hệ thống bên ngoài**, không phải cách gắn nhãn vào mọi chuỗi đang lưu trong local TSDB.
- **Chỉ bổ sung nếu nhãn chưa tồn tại**; external label không ghi đè giá trị cùng tên từ series/alert.
- **Remote write bổ sung external labels trước write_relabel_configs**; **alert gửi ra ngoài bổ sung trước alert_relabel_configs**.
- **Federation xuất nhãn nguồn ra /federate**, còn bên nhận nên dùng **honor_labels: true** để giữ nhãn do nguồn công bố. Đây là hai cơ chế khác nhau.
- **Remote read có thể dùng external labels làm matchers**, nên cấu hình không khớp có thể dẫn tới query rỗng.
- **HA cần cả nhãn replica và cơ chế dedup ở backend/query**, không chỉ thêm một trường YAML.
- **Đổi external label ở đường ra có thể đổi series identity ở kho ngoài**; cần kế hoạch chuyển đổi dashboard, alerts, retention và hệ thống nhận.

## Tài liệu tham khảo

1. [Prometheus – Configuration: global.external_labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): định nghĩa nhãn external, scrape options, thứ tự alert/write relabel và remote read options.
2. [Prometheus – Federation](https://prometheus.io/docs/prometheus/latest/federation/): hoạt động của /federate và ví dụ honor_labels.
3. [Prometheus – Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): cách external labels ảnh hưởng đến phía serve/query remote read.
4. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): labels, annotations và biến $externalLabels trong template.
5. [Prometheus – Template reference](https://prometheus.io/docs/prometheus/latest/configuration/template_reference/): các biến $labels, $externalLabels và external URL.
6. [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cách tạo series mới theo kết quả evaluation.
7. [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue, memory, backlog và điều kiện vận hành.
8. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): endpoint query và xem cấu hình đã load.
