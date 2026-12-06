# Phân biệt relabel_configs, metric_relabel_configs và write_relabel_configs

Trong Prometheus, **relabeling** là quá trình biến đổi, giữ hoặc loại nhãn/đối tượng bằng các quy tắc khai báo. Ba vị trí đặt quy tắc thường bị nhầm lẫn là **relabel_configs**, **metric_relabel_configs** và **write_relabel_configs**. Chúng sử dụng bộ hành động khá giống nhau, nhưng **thời điểm chạy, đối tượng tác động và nơi còn dữ liệu sau khi bị loại hoàn toàn khác nhau**.

Bài thuộc chương **Tái gán nhãn** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Hiểu ba loại relabeling giúp vận hành quy trình **service discovery → scrape → TSDB → PromQL/recording và alerting rules → remote write/Grafana**, đồng thời kiểm soát cardinality, bảo vệ dữ liệu phục vụ cảnh báo và phân biệt lỗi mất target với lỗi thiếu metric.

**Thông điệp chính:**

- **relabel_configs:** xử lý **target trước scrape**; có thể giữ/bỏ cả target, đổi địa chỉ scrape, scheme, path và nhãn target.
- **metric_relabel_configs:** xử lý **samples từ target sau scrape nhưng trước khi nhập TSDB cục bộ**; có thể giữ/bỏ metric samples hoặc đổi nhãn series, ảnh hưởng dữ liệu local.
- **write_relabel_configs:** xử lý **samples được gửi ra một remote_write endpoint** sau khi bổ sung external labels; chỉ thay đổi dữ liệu của đường gửi đó, **không thay đổi TSDB cục bộ**.

## 1. Sơ đồ vị trí ba loại relabeling

~~~mermaid
flowchart TB
  SD["Service discovery / static_configs"] --> T["Target metadata và nhãn nội bộ"]
  T --> TR["relabel_configs"]
  TR -->|"keep"| SC["HTTP scrape /metrics"]
  TR -->|"drop"| DIS["Target bị loại, không thực hiện scrape"]
  SC --> PARSE["Đọc/parse samples và kết hợp nhãn target"]
  PARSE --> MR["metric_relabel_configs"]
  MR -->|"giữ lại"| TSDB[("Local TSDB + WAL")]
  MR -->|"drop"| NOLOCAL["Không nhập mẫu bị loại vào TSDB"]
  TSDB --> QUERY["Local PromQL, Grafana, recording/alerting rules"]
  TSDB --> E["Bổ sung external_labels cho đường remote"]
  E --> WR["write_relabel_configs theo mỗi remote_write"]
  WR -->|"keep"| R["Remote write receiver"]
  WR -->|"drop"| NOREMOTE["Không gửi sample này lên receiver"]
~~~

Sơ đồ phản ánh **luồng logic**. Prometheus còn có các cơ chế như xử lý lỗi scrape, giới hạn mẫu/nhãn, rule evaluation và hàng đợi remote write; chúng không làm đổi ranh giới quan trọng của ba loại relabeling.

| Tiêu chí | relabel_configs | metric_relabel_configs | write_relabel_configs |
|---|---|---|---|
| Đặt ở đâu? | **scrape_configs[].relabel_configs** | **scrape_configs[].metric_relabel_configs** | **remote_write[].write_relabel_configs** |
| Đối tượng | Target được discovery | Sample từ metric target đã scrape | Sample được chọn để xuất qua một remote write |
| Thời điểm | **Trước HTTP scrape** | **Sau scrape, trước local TSDB** | **Sau external_labels, trước gửi remote** |
| Có dùng nhãn khám phá **__meta_***? | **Có**, tại bước discovery thích hợp | Thường **không**: nhãn __meta_ đã bị loại nếu chưa được chuyển sang nhãn thường | Không tự có __meta_ trừ khi đã chuyển thành nhãn thường |
| Loại bỏ sẽ làm gì? | Không scrape target | Không lưu sample của metric bị loại tại local TSDB | Không gửi sample lên endpoint remote đó |
| Tác động tới **up** tự sinh? | Nếu bỏ target, target không được scrape nên không sinh up cho target đó | **Không dùng để lọc các series scrape tự sinh** như up | Có thể lọc up trên đường xuất remote |
| Local PromQL thấy dữ liệu? | Chỉ từ targets còn lại | Chỉ các mẫu còn lại sau lọc | **Không đổi** dữ liệu local |
| Cần dùng cho | Discovery, chọn target, đổi địa chỉ/nhãn mục tiêu | Loại metric không cần lưu, làm sạch nhãn trước ingest | Chính sách gửi dữ liệu tới từng backend/tenant |
| Chi phí còn tồn tại | Target bị loại không tốn scrape/ingest | Exporter vẫn tạo payload và Prometheus vẫn scrape/parse | Prometheus vẫn scrape, ingest TSDB và chạy local rules |

**Mẹo nhớ:** lọc **máy nào được thu** = target relabel; lọc **mẫu nào được giữ ở đây** = metric relabel; lọc **mẫu nào được gửi đi** = write relabel.

## 2. Nền tảng: cấu trúc một relabel rule

Một quy tắc relabeling thường có:

~~~yaml
- source_labels: [job, environment]
  separator: ";"
  regex: "checkout;production"
  action: keep
~~~

Những thuộc tính quan trọng:

| Trường | Vai trò |
|---|---|
| **source_labels** | Danh sách tên nhãn cần lấy giá trị, đúng thứ tự |
| **separator** | Chuỗi ghép các giá trị nhãn nguồn; mặc định **;** |
| **regex** | Biểu thức chính quy RE2 so với chuỗi đã ghép, thường được **neo khớp toàn chuỗi** |
| **action** | Hành động; mặc định **replace** |
| **target_label** | Nhãn đích với các action phù hợp, ví dụ replace, hashmod, lowercase, uppercase |
| **replacement** | Giá trị thay thế, mặc định **$1**, có thể dùng capture groups |
| **modulus** | Số chia lấy dư cần thiết với **hashmod** |

Khi tên nhãn trong **source_labels** không tồn tại, giá trị dùng để ghép thường là chuỗi rỗng. Quy tắc được áp dụng **theo đúng thứ tự cấu hình từ trên xuống**; rule sau nhìn kết quả còn lại của rule trước. Với **keep** hay **drop**, khi điều kiện được thỏa hoặc không thỏa tùy action, đối tượng có thể bị loại và không đi tiếp.

### 2.1. RE2 và nguyên tắc “khớp toàn bộ”

Prometheus dùng RE2 cho relabel regex. Với các action thông thường như **keep**, **drop**, **replace**, **labelkeep** và **labeldrop**, biểu thức thường được neo vào **toàn bộ chuỗi**, khác với thói quen regex tìm chuỗi con.

~~~yaml
# Giữ chính xác môi trường production:
- source_labels: [environment]
  regex: production
  action: keep

# Khớp các giá trị chứa "production" ở đâu đó:
- source_labels: [environment]
  regex: ".*production.*"
  action: keep
~~~

Đừng kỳ vọng **regex: production** sẽ khớp **nonproduction** hoặc **production-canary**. Dùng **production|staging** khi muốn chọn một trong hai giá trị chính xác. Dùng ngoặc và escape phù hợp khi biểu thức phức tạp.

**RE2 không hỗ trợ các cấu trúc như lookbehind hay backreference bên trong pattern**. Có thể dùng capture groups trong **replacement** với cú pháp **$1**, **$2**; đó không phải backreference nằm trong pattern.

### 2.2. Ví dụ replace và thứ tự action

~~~yaml
relabel_configs:
  - source_labels: [__address__]
    regex: "([^:]+):([0-9]+)"
    target_label: node
    replacement: "$1"
    action: replace

  - source_labels: [node]
    target_label: observed_node
    action: replace
~~~

Với **__address__=checkout-1:8080**, rule đầu tạo **node=checkout-1**; rule sau tạo **observed_node=checkout-1**. Nếu đảo hai rule, **observed_node** sẽ nhận giá trị khác hoặc không có kết quả như mong muốn vì **node** chưa được tạo.

Mẫu regex đơn giản ở trên minh họa hostname:port kiểu thông thường; không áp dụng nguyên xi để parse IPv6 hoặc mọi dạng địa chỉ có dấu hai chấm.

### 2.3. Các action quan trọng

| Action | Tác động chính | Ví dụ dùng |
|---|---|---|
| **replace** | Tạo/đổi một nhãn đích khi regex khớp | Đổi nhãn discovery thành **namespace** |
| **keep** | Giữ đối tượng nếu chuỗi nguồn khớp regex | Chỉ scrape production |
| **drop** | Loại đối tượng nếu khớp regex | Bỏ metric debug hoặc target không mong muốn |
| **labelkeep** | Giữ các **tên nhãn** khớp regex, bỏ những nhãn khác | Chỉ giữ tập nhãn có chủ đích, cần rất thận trọng |
| **labeldrop** | Xóa các **tên nhãn** khớp regex | Bỏ nhãn không cần thiết khi không gây collision |
| **labelmap** | Áp regex lên **tên nhãn**, tạo nhãn mới với tên dựa trên nhóm bắt | Chuyển một số nhãn __meta_kubernetes_* thành nhãn thường |
| **hashmod** | Hash các giá trị nguồn rồi lấy modulo | Chia target ổn định thành nhiều shard |
| **lowercase**, **uppercase** | Chuẩn hóa giá trị nhãn | Chuẩn hóa nhãn region/team có quy ước nhất quán |
| **keepequal**, **dropequal** | So sánh chuỗi giá trị nguồn với **giá trị nhãn đích** | Giữ/bỏ đối tượng theo tính bằng nhau của các nhãn |

Một số action như **keepequal/dropequal** có ràng buộc cú pháp riêng về các trường được phép. Khi cấu hình, nên kiểm tra với **promtool** của phiên bản Prometheus đang triển khai thay vì dùng một mẫu YAML tùy ý.

**labeldrop/labelkeep tác động vào tên nhãn, không phải giá trị của nhãn.** Muốn loại metric có **debug="true"**, thường dùng **drop** với **source_labels: [debug]**, không dùng **labeldrop**. Xóa nhãn có thể làm hai chuỗi khác nhau trở nên trùng danh tính.

## 3. relabel_configs: chọn và sửa target *trước khi scrape*

Target relabeling được áp dụng sau khi service discovery cung cấp target cùng metadata, **trước khi gửi HTTP request**. Đây là nơi đúng để:

- Giữ hoặc bỏ toàn bộ target theo namespace, annotation, service, environment.
- Chọn hoặc sửa địa chỉ scrape **__address__**, scheme **__scheme__**, path **__metrics_path__**, query params **__param_***.
- Chuyển các nhãn khám phá nội bộ **__meta_*** thành nhãn ổn định để gắn vào time series.
- Gắn labels target như **service**, **team**, **cluster**, **namespace**, **pod**, sau khi kiểm soát số giá trị.
- Phân shard target bằng hashmod nếu hệ thống chủ động chọn mô hình sharding.

### 3.1. Metadata nội bộ và vòng đời của chúng

Trước target relabeling, Prometheus dùng một số nhãn đặc biệt:

| Nhãn | Nghĩa |
|---|---|
| **__address__** | Địa chỉ host:port của target dùng để scrape |
| **__scheme__** | HTTP hoặc HTTPS |
| **__metrics_path__** | Đường dẫn endpoint metrics |
| **__param_xxx** | Giá trị tham số URL phục vụ scrape |
| **__meta_...** | Metadata do cơ chế service discovery cung cấp |
| **__tmp_...** | Quy ước tên nhãn tạm để lưu trạng thái trung gian trong relabel |
| **job** | Tên job hoặc nhãn target được cấu hình |
| **instance** | Nhãn định danh target; thường được điền bằng giá trị địa chỉ scrape nếu chưa tự đặt |

Những nhãn bắt đầu với **__** được dùng nội bộ. Sau target relabeling, các nhãn nội bộ không thuộc tập được giữ **bị loại**; vì thế metadata **__meta_kubernetes_namespace** không tự xuất hiện trong local TSDB. Nếu muốn có **namespace**, phải tạo một nhãn bình thường trước khi chúng biến mất.

### 3.2. Chọn chỉ target production

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-prod-1:8080"]
        labels:
          environment: production
          service: checkout
      - targets: ["checkout-staging-1:8080"]
        labels:
          environment: staging
          service: checkout

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
~~~

Kết quả:

- **checkout-prod-1:8080** còn trong danh sách targets và sẽ được scrape.
- **checkout-staging-1:8080** bị loại khỏi danh sách active targets của job theo rule này, **không có HTTP scrape** cho target staging.
- Trên Prometheus này sẽ không có chuỗi **up** mới cho target staging bị loại vì nó không được scrape.

Đây **không phải** cách lấy metrics từ staging rồi chọn bỏ một phần mẫu. Đã loại target thì không quan sát được metrics của target đó trong job này.

### 3.3. Sử dụng Kubernetes service discovery

Ví dụ cấu hình để chỉ scrape những pod được gắn annotation **prometheus.io/scrape=true**, đồng thời biến metadata thành nhãn thường:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
        action: replace

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
        action: replace

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
        action: replace
~~~

Ví dụ giả định cluster Kubernetes, quyền RBAC và pod metrics ports đã được cấu hình phù hợp; discovery theo **role: pod** có thể sinh nhiều target liên quan tới các container/port. Để tránh scrape sai hoặc trùng, một hệ thống thật còn cần xử lý port/annotation hoặc cơ chế target selection rõ ràng.

Sau relabeling, local series có thể mang **namespace**, **pod**, **app**, chứ không mang các nhãn nguồn **__meta_kubernetes_***. Việc sao chép toàn bộ pod labels bằng **labelmap** mà không hạn chế có thể tạo rất nhiều nhãn và cardinality; chỉ giữ các nhãn thực sự phục vụ query/alerts.

### 3.4. Thay đổi địa chỉ/path dùng cho scrape

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
    regex: "(/.+)"
    target_label: __metrics_path__
    replacement: "$1"
    action: replace
~~~

Khi annotation khai báo path như **/custom-metrics**, Prometheus dùng path đó. Rule này không biến tên metric hoặc label của mọi sample; nó thay đổi **URL HTTP được scrape**. Để tránh đưa URL không tin cậy vào đường scrape, cần xem annotation có do đội đáng tin cậy kiểm soát không và giữ giới hạn network/RBAC.

Đối với mô hình blackbox exporter, **__param_target** và **__address__** thường được relabel để chuyển địa chỉ đích thành tham số probe; đây vẫn là target relabeling, không phải metric relabeling.

### 3.5. Target sharding khác high availability

Nếu có hai Prometheus chia đôi targets, có thể dùng:

~~~yaml
relabel_configs:
  - source_labels: [__address__]
    modulus: 2
    target_label: __tmp_shard
    action: hashmod

  - source_labels: [__tmp_shard]
    regex: "0"
    action: keep
~~~

Prometheus shard còn lại dùng **regex: "1"**. Mỗi địa chỉ target thường được phân vào đúng một shard theo hash. **Mô hình này chia tải chứ không tự tạo dự phòng**: nếu shard 0 hỏng, những targets của shard 0 sẽ không còn được scrape bởi shard 1.

Nếu cần vừa sharding vừa HA, mỗi shard cần replica dự phòng riêng hoặc một cơ chế khác đáp ứng mục tiêu phục hồi. Không đổi giá trị modulo khi đang vận hành nếu chưa dự tính tác động tới phân vùng mục tiêu và lịch sử series.

### 3.6. Dấu hiệu xác minh target relabeling

Trong Prometheus UI **Status → Targets**:

- **Active targets** chứa các targets được giữ lại và URL scrape cuối cùng.
- **Dropped targets** có thể hiển thị những targets bị loại, tùy cấu hình giữ thông tin dropped targets.
- Xem **labels** và **discovered labels** để biết metadata nguồn và labels cuối.
- Nếu target bị loại, tăng sample_limit hoặc sửa metric_relabel_configs **không khiến nó quay lại**; phải sửa **relabel_configs/discovery**.

Một target không được scrape vì **target relabel** không đồng nghĩa với **up=0**. Metric **up=0** chỉ có thể biểu diễn một target thực sự được thử scrape nhưng lần scrape thất bại.

## 4. metric_relabel_configs: chọn samples *trước local TSDB*

**metric_relabel_configs** được chạy sau khi một target đã được scrape và các samples đã có labels theo cơ chế scrape, nhưng **trước khi chúng được ghi vào TSDB cục bộ**. Nó phù hợp khi bạn vẫn cần scrape target và một số metric của nó, nhưng **không muốn lưu toàn bộ dữ liệu exporter đang xuất**.

Mỗi rule được áp dụng lên **những samples do target cung cấp**; thông thường **không áp dụng lên các series scrape tự sinh của Prometheus** như **up**, **scrape_duration_seconds**, **scrape_samples_scraped**. Đây là khác biệt quan trọng khi debug: có thể bỏ mọi metric ứng dụng ở bước metric relabeling mà vẫn thấy **up=1** vì HTTP scrape thành công.

### 4.1. Loại bỏ cả metric family debug

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-1:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

Nếu endpoint **/metrics** xuất:

~~~text
http_requests_total{route="/checkout"} 1530
debug_heap_objects{phase="temp"} 680
debug_experimental_latency_seconds{operation="x"} 0.42
~~~

thì **http_requests_total** được giữ, còn các samples có tên metric bắt đầu **debug_** bị loại **trước khi lưu vào local TSDB**. Vì thế local PromQL, recording rules, alerting rules và Grafana trỏ trực tiếp vào Prometheus không còn truy vấn được hai metric debug.

Việc bỏ metric ở đây **không thay đổi HTTP payload** exporter đã phát. Prometheus vẫn phải kết nối, nhận và xử lý phản hồi trước khi quyết định không lưu các samples đó.

### 4.2. Chọn giữ chỉ những metric có chủ đích

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "http_requests_total|http_request_duration_seconds_(bucket|sum|count)"
    action: keep
~~~

Rule này chỉ cho qua các tên metric khớp danh sách. **Cẩn thận:** một chiến lược allowlist quá hẹp có thể bỏ mất metric nghiệp vụ mới, Counter lỗi, memory/GC metrics và các series cần cho alerting. Nó chỉ phù hợp khi danh sách đã được quản trị rõ ràng.

Đây cũng là ví dụ regex khớp toàn chuỗi. **http_request_duration_seconds_bucket** khớp; **http_request_duration_seconds_created** không khớp, và **http_request_duration_seconds** chứa native histogram samples cũng không khớp. Khi client thay đổi kiểu metric, allowlist phải được rà soát.

### 4.3. Gán nhãn mới cho metric samples

~~~yaml
metric_relabel_configs:
  - source_labels: [status]
    regex: "5[0-9][0-9]"
    target_label: error_group
    replacement: server_error
    action: replace
~~~

Với sample có **status="503"**, quy tắc bổ sung **error_group="server_error"**. Những sample khác không khớp regex được giữ nguyên.

Tuy nhiên, rule **không xóa nhãn status gốc**, nên số series không nhất thiết giảm; nó còn có thể tăng chi phí index/label. Để kiểm soát cardinality nên thiết kế **status_class** ngay trong ứng dụng hoặc tạo metrics tổng hợp bằng recording rules. Không xóa **status** sau khi nhóm nếu điều đó khiến nhiều mẫu vốn khác nhau có **cùng tên metric và labelset trong một scrape**, dẫn tới duplicate samples hoặc ngữ nghĩa sai.

### 4.4. Có nên làm sạch đường dẫn URL bằng metric relabeling?

Ví dụ một exporter phát:

~~~text
http_request_duration_seconds_count{path="/orders/1001"} 1
http_request_duration_seconds_count{path="/orders/1002"} 1
~~~

Có thể định hình đường dẫn thành template, nhưng nếu thay hai **path** thành **/orders/{id}** ngay ở metric relabeling, cả hai series sau biến đổi có thể **đụng nhãn và timestamp** trong một lần scrape. Prometheus không có phép cộng các Counter độc lập trong bước relabel để hợp nhất chúng an toàn.

**Hướng ưu tiên:** ứng dụng/exporter phải xuất nhãn **route="/orders/{id}"** ngay từ đầu và tăng đúng một Counter tổng hợp. **metric_relabel_configs** là công cụ lọc/đổi nhãn, **không phải query engine** hay cơ chế aggregate metrics.

### 4.5. Quan hệ với sample_limit, cardinality và retention

- **sample_limit** của một scrape job được xét trên samples **sau metric relabeling**. Ví dụ exporter trả 7.000 samples, metric relabel bỏ 3.000, còn 4.000; với **sample_limit=5.000**, xét riêng sample_limit thì không vượt.
- **body_size_limit** xét response body HTTP sau giải nén; việc bỏ samples ở metric relabel **không giảm dung lượng HTTP đã được truyền/đọc**.
- Bỏ một metric khỏi local TSDB từ thời điểm thay đổi **không xóa lịch sử trước đó ngay lập tức**; các series cũ có thể còn trong retention, nhưng không tiếp tục có samples mới.
- Một job có hàng triệu samples do nhiều targets khác nhau vẫn có thể vượt tổng năng lực TSDB dù mỗi target dưới sample_limit riêng.
- Một nhãn như **request_id** tạo series churn liên tục không được “chữa” bằng việc chỉ tăng interval hoặc nâng sample_limit.

### 4.6. Khi nào *không* dùng metric_relabel_configs?

Không dùng nó để:

- **Bỏ nguyên target** khỏi discovery (hãy dùng relabel_configs).
- **Đổi endpoint URL scrape** (hãy đổi **__address__**/**__metrics_path__** ở target relabel).
- **Chỉ giấu metric khỏi một backend remote** trong khi local dashboard/alerts vẫn cần nó (hãy dùng write_relabel_configs).
- **Cộng/gộp histogram buckets hoặc Counter từ nhiều labels** (hãy thiết kế instrumentation, recording rules và PromQL phù hợp).
- **Thay đổi metadata chỉ trên Alertmanager** (hãy xem alert_relabel_configs).

## 5. write_relabel_configs: lọc *đúng đường gửi remote write*

**write_relabel_configs** được khai báo **bên trong từng mục remote_write**, được chạy trên samples chuẩn bị gửi tới endpoint đó **sau khi external labels được bổ sung**. Nó không chạm vào samples đã lưu tại local TSDB, không thay đổi kết quả local PromQL và không ngăn local recording/alerting rules dùng dữ liệu đó.

Một Prometheus có thể có nhiều remote_write endpoints. Mỗi mục có danh sách write_relabel_configs riêng, nên **cùng một sample local có thể gửi tới backend A nhưng không gửi tới backend B**.

### 5.1. Chỉ gửi một số metric family lên backend ngoài

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*|internal_.*"
        action: drop
~~~

Ví dụ này bỏ các metric bắt đầu **debug_** hoặc **internal_** khỏi **luồng remote write trên**, nhưng chúng vẫn có thể tồn tại trong local TSDB nếu không bị metric relabeling loại trước đó.

Đường URL chỉ là ví dụ; backend thật cần endpoint, authentication, TLS và cấu hình remote write tương thích. Nếu remote write lỗi, local Prometheus có thể vẫn scrape và truy vấn bình thường trong giới hạn tài nguyên của mình.

### 5.2. Điều kiện lọc theo external_labels

~~~yaml
global:
  external_labels:
    monitoring_cluster: production-vn
    prometheus_replica: prom-a

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [monitoring_cluster]
        regex: production-vn
        action: keep
~~~

Vì **external_labels được bổ sung trước write_relabel_configs**, rule có thể kiểm tra **monitoring_cluster**. Nhưng external label **chỉ được thêm nếu sample chưa có nhãn cùng tên**. Nếu một sample local đã mang **monitoring_cluster="staging"**, nó không bị ghi đè bởi **production-vn**, và rule **keep** sẽ bỏ sample đó.

Do đó việc **local PromQL không thấy external label** không phải bằng chứng write_relabel_configs không nhìn thấy nó. Đây là hai giai đoạn khác nhau.

### 5.3. Một Prometheus, hai remote endpoints với chính sách khác nhau

~~~yaml
remote_write:
  - url: https://metrics-platform.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

  - url: https://metrics-billing.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "business_transactions_total|business_revenue_total"
        action: keep
~~~

Trong ví dụ:

- Backend **metrics-platform** nhận các mẫu trừ metric debug.
- Backend **metrics-billing** chỉ nhận hai metric nghiệp vụ đã chọn.
- **Local TSDB không bị hai bộ lọc remote này sửa đổi**.
- Nếu một metric bị bỏ bởi **metric_relabel_configs từ đầu**, nó **không còn trong local TSDB** để bất kỳ đường remote write bình thường nào xuất tiếp.

Lưu ý phân biệt **chính sách dữ liệu** và **quyền truy cập**: lọc bằng metric name không thay thế cơ chế bảo mật/authentication ở backend. Số liệu tài chính/PII cần kiểm soát phù hợp hơn là chỉ dùng regex.

### 5.4. Thay đổi nhãn ở remote có thể tạo collision

Ví dụ:

~~~yaml
write_relabel_configs:
  - regex: "prometheus_replica"
    action: labeldrop
~~~

Nếu hai Prometheus HA cùng scrape target và cùng gửi tới một storage backend nhưng đều bỏ replica label ở đường gửi, backend có thể nhận **hai luồng samples khác nhau mang cùng tên/labels**, làm phát sinh duplicate hoặc out-of-order tùy cách backend nhận. Chỉ xóa replica label khi backend được thiết kế cụ thể để xử lý HA theo cách đó.

**Nguyên tắc:** ở backend remote, nhãn **cluster/replica** là thành phần của hợp đồng nhận dạng dữ liệu. Việc dedup HA phải phù hợp với cơ chế của Thanos, Grafana Mimir hoặc backend được lựa chọn; **write_relabel_configs không phải phép gộp số học**.

### 5.5. write relabel không giúp giảm tải ứng dụng và TSDB

Giả sử exporter trả 10.000 samples, local TSDB giữ đủ 10.000 nhưng write_relabel_configs chỉ gửi 2.000:

- Exporter vẫn tạo **10.000 samples**.
- HTTP scrape vẫn nhận và parse **10.000 samples**.
- Local TSDB vẫn lưu **10.000 samples** (trừ các bước lọc khác).
- Chỉ backend remote tương ứng nhận khoảng **2.000 samples**.

Nếu mục tiêu là giảm RAM/disk của local TSDB, cần giảm series tại nguồn, thay đổi target scope hoặc dùng metric_relabel_configs phù hợp. Chỉ write relabel không giải quyết được.

## 6. Một ví dụ tổng hợp với ba bộ quy tắc

Giả sử Prometheus A scrape hai checkout targets có nhãn environment khác nhau. Chỉ target production được thu; bỏ metrics debug khỏi TSDB; nhưng metric nội bộ **checkout_internal_cache_items** vẫn giữ local để điều tra, không gửi remote.

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    monitoring_cluster: prod-observability
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-prod-1:8080"]
        labels:
          environment: production
          service: checkout
      - targets: ["checkout-staging-1:8080"]
        labels:
          environment: staging
          service: checkout

    # Chỉ target production thực hiện HTTP scrape.
    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

    # Chỉ samples debug bị loại khỏi TSDB local.
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    # Các samples còn lại của local TSDB được chọn để gửi.
    # Nhãn external đã được bổ sung khi tới bước này.
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "checkout_internal_.*"
        action: drop
~~~

### 6.1. Theo dấu dữ liệu qua ba giai đoạn

Giả sử target production có các metrics sau (và exporter phản hồi hợp lệ):

~~~text
checkout_requests_total{route="/checkout"} 200
checkout_internal_cache_items 11
debug_request_detail{label="x"} 1
~~~

| Đối tượng | Target relabel | Metric relabel | Local TSDB | Write relabel / remote |
|---|---|---|---|---|
| **checkout-staging-1:8080** | **Bị loại**, không scrape | Không chạy cho target này | Không có sample từ job này | Không có sample |
| **checkout_requests_total** production | Target được giữ | Sample được giữ | **Có** | **Được gửi** với external labels nếu không trùng |
| **checkout_internal_cache_items** production | Target được giữ | Sample được giữ | **Có** | **Không gửi** vì checkout_internal_.* |
| **debug_request_detail** production | Target được giữ | **Bị loại** | **Không nhập** | **Không còn nguồn để gửi** |
| **up của target production** | Target được giữ | Metric relabel không loại up | **Có** nếu scrape được thực hiện | Có thể được gửi, vì write regex hiện tại không loại up |

### 6.2. Quan sát khác nhau giữa local và remote

**Tại local Prometheus A:**

~~~promql
checkout_internal_cache_items{job="checkout-api"}
~~~

Có thể trả dữ liệu vì metric được giữ local.

~~~promql
debug_request_detail{job="checkout-api"}
~~~

Rỗng cho samples mới vì đã bị lọc trước local TSDB, dù lịch sử cũ có thể còn trong retention nếu chính sách được thay đổi giữa chừng.

~~~promql
checkout_requests_total{monitoring_cluster="prod-observability"}
~~~

Có thể rỗng trên local TSDB nếu **monitoring_cluster** chỉ được cấu hình ở global.external_labels, không phải nhãn local.

**Tại backend remote:** **checkout_requests_total** có thể được truy vấn với **monitoring_cluster** và **prometheus_replica**; **checkout_internal_cache_items** sẽ không có những mẫu mới từ đường gửi trên. Nếu backend có nguồn khác hoặc dữ liệu lịch sử trước khi đổi quy tắc, vẫn có thể thấy một số samples cũ hoặc từ nơi khác.

### 6.3. Nếu thay vị trí drop thì sao?

Giả sử đổi rule **checkout_internal_.* action: drop** từ write_relabel_configs sang metric_relabel_configs:

- Metric nội bộ sẽ **không còn ghi vào TSDB local** nữa.
- Local dashboards/rules cần metric đó sẽ không có samples mới.
- Remote cũng không có samples mới.
- Mức lưu trữ TSDB local giảm so với cách drop ở remote, nhưng exporter vẫn gửi metric này trong payload scrape.

Nếu đổi sang relabel_configs với regex trên **__name__**, rule có thể không làm điều mong muốn vì **target chưa scrape**, chưa có label **__name__** của từng metric. Target relabel không thể quyết định bỏ một metric family cụ thể từ nội dung chưa thu.

## 7. Thứ tự, regex và nhãn quyết định kết quả thực tế

### 7.1. Các bước cùng tên nhưng không thể đổi chỗ tùy ý

Dù cả ba dùng **drop** và **keep**, chúng không được thay thế tùy tiện:

| Yêu cầu vận hành | Dùng bước nào? | Lý do |
|---|---|---|
| Không scrape bất kỳ pod nào ở namespace dev | **relabel_configs** | Loại cả target trước HTTP request |
| Vẫn scrape pod, nhưng không lưu metrics debug trong local TSDB | **metric_relabel_configs** | Chọn samples sau HTTP scrape, trước ingest |
| Giữ metrics nội bộ cho Grafana local, không gửi lên remote storage | **write_relabel_configs** | Chỉ lọc bản dữ liệu đưa ra ngoài |
| Đổi endpoint /metrics thành /custom-metrics | **relabel_configs** | Điều khiển nhãn **__metrics_path__** của target |
| Gắn namespace từ Kubernetes discovery thành nhãn trên mọi metric target | **relabel_configs** | Chuyển __meta_ thành nhãn thường trước khi bị loại |
| Loại series có label debug_mode=true khỏi local TSDB | **metric_relabel_configs** | Quyết định trên sample đã scrape |
| Chỉ xuất metrics của cluster production sang backend A | **write_relabel_configs** | Kiểm tra external label sau khi bổ sung |
| Loại nhãn replica trên alerts gửi Alertmanager | **alert_relabel_configs** | Là đường alert, không thuộc ba nhóm chính |

### 7.2. Quy tắc nối source_labels

~~~yaml
- source_labels: [environment, team]
  separator: ";"
  regex: "production;payments"
  action: keep
~~~

Với **environment=production**, **team=payments**, chuỗi nguồn là **production;payments** và rule giữ đối tượng.

Nếu **team** thiếu, chuỗi trở thành **production;**, **không khớp**. Nếu thay thứ tự source_labels thì chuỗi là **payments;production**, cũng không khớp. Việc source_labels thiếu trên sample hoặc target có thể tạo dữ liệu bị loại ngoài dự kiến.

### 7.3. Một rule keep và một rule drop nối tiếp

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "checkout_.*"
    action: keep

  - source_labels: [route]
    regex: "/health"
    action: drop
~~~

Bước đầu chỉ giữ tên metric bắt đầu **checkout_**. Bước hai bỏ các samples có **route="/health"**. Một sample đã bị loại ở bước đầu không được rule sau “phục hồi”. Nếu đặt **keep** ở bước sau rồi bỏ mọi thứ không khớp thì thứ tự và kết quả phải được kiểm thử có chủ đích.

### 7.4. labeldrop có thể gây duplicate

Giả sử samples đầu vào:

~~~text
checkout_requests_total{route="/pay",status="200"} 100
checkout_requests_total{route="/pay",status="201"} 50
~~~

Áp dụng:

~~~yaml
metric_relabel_configs:
  - regex: status
    action: labeldrop
~~~

cả hai trở thành:

~~~text
checkout_requests_total{route="/pay"} 100
checkout_requests_total{route="/pay"} 50
~~~

**Đây không phải phép cộng thành giá trị 150.** Hai samples có cùng danh tính sau relabel sẽ tạo dữ liệu trùng/không hợp lệ thay vì một Counter tổng đúng. Nếu cần tổng theo route, nên dùng:

~~~promql
sum by (route) (
  rate(checkout_requests_total[5m])
)
~~~

hoặc instrument một Counter tổng hợp ngay từ đầu. Dùng **labeldrop** chỉ khi bảo đảm không tạo collision có hại giữa các series vốn khác nhau.

## 8. Chi phí tài nguyên và giới hạn áp dụng

Relabeling giúp giảm tải nhưng phải nói rõ mục tiêu: giảm số **HTTP scrapes**, số **samples nhập local TSDB**, mức sử dụng **RAM/WAL**, hay số samples **gửi remote**.

### 8.1. Ví dụ định lượng

Giả sử 200 targets, mỗi target phát 1.500 samples mỗi 15 giây:

~~~text
Không lọc:
200 × 1.500 / 15 = 20.000 samples/giây local

Metric relabel loại 300 samples/target:
200 × (1.500 - 300) / 15 = 16.000 samples/giây local

Write relabel chỉ gửi một nửa phần đã được giữ local:
16.000 / 2 = 8.000 samples/giây gửi lên remote endpoint
~~~

Đây là ước tính khi mọi target scrape thành công, không tính series tự sinh, recording rules, mẫu thưa hoặc native histograms. Điểm cần nhớ:

- **metric_relabel_configs** giảm samples local và có thể giảm chi phí TSDB/WAL/remote; **exporter vẫn tạo đủ payload ban đầu**.
- **write_relabel_configs** giảm luồng remote, **local vẫn nhập 16.000 samples/giây** trong ví dụ.
- **relabel_configs** bỏ 50 targets thì không còn HTTP scrape các targets đó; giảm chi phí nhưng đồng thời **mất khả năng giám sát** chúng trong job này.

Không thể chuyển một rule từ write relabel lên metric relabel chỉ để tiết kiệm hơn nếu Grafana hoặc alerts local còn cần những samples đó.

### 8.2. Phân biệt với giới hạn scrape

**sample_limit** được xét trên samples sau metric relabeling của một target/lần scrape. Nhưng **body_size_limit** kiểm soát body HTTP sau giải nén. Một exporter xuất response 12 MB, dù metric relabel lọc gần hết samples, vẫn có thể bị chặn bởi **body_size_limit=8MB** vì response phải được đọc trước khi lọc metric.

**label_limit**, **label_name_length_limit**, **label_value_length_limit** cũng bảo vệ cấu trúc labels, không tự hạn chế số chuỗi phân biệt trên toàn Prometheus. Một nhãn request_id ngắn nhưng có hàng triệu giá trị vẫn tạo **series churn**. Sửa cách instrument metric và kiểm soát labels tại nguồn thường tốt hơn việc thêm nhiều relabel rules.

### 8.3. HA Prometheus và cardinality

Hai Prometheus HA có cùng target/metric relabeling có thể scrape cùng tập dữ liệu, mỗi máy ghi TSDB riêng. Để hai replica thay thế được nhau khi lỗi, nên kiểm tra sự nhất quán của cấu hình lọc, giới hạn và discovery.

External labels như **monitoring_cluster** và **prometheus_replica** giúp backend phân biệt nguồn; write relabel không tự **deduplicate** luồng A/B. Một query tổng hợp không có HA dedup có thể đếm gấp đôi throughput. Các nhãn như pod UID hoặc deployment ID thay đổi thường xuyên có thể làm remote storage gặp churn, kể cả khi local metric name ổn định.

## 9. Runbook: thiếu target, thiếu metric hay thiếu dữ liệu remote?

| Triệu chứng | Nghi ngờ đầu tiên | Kiểm tra |
|---|---|---|
| Target không có trong Active targets | Discovery, **relabel_configs** | Status → Targets: xem discovered labels, dropped targets, keep/drop |
| Target có mặt nhưng **up=0** | HTTP, timeout, parse, scrape limit | Xem Last Error và URL scrape |
| Target **up=1** nhưng metric X không có local | Exporter không xuất X hoặc **metric_relabel_configs** đã drop | So /metrics và PromQL local; kiểm tra regex |
| URL scrape không đúng | **relabel_configs** thay **__address__**, **__scheme__**, **__metrics_path__** | Xem URL cuối ở Targets |
| Metric local có nhưng remote không có | **write_relabel_configs**, queue hoặc receiver | Kiểm tra remote labels và trạng thái remote write |
| Backend có nhãn cluster sai | Trùng nhãn với **external_labels** | Kiểm tra label nguồn; external không ghi đè nhãn đã có |
| Query remote đếm gấp đôi traffic | Hai replicas cùng gửi nhưng chưa dedup | Kiểm tra replica labels và backend HA |
| Sau **labeldrop** có duplicate samples | Hai series bị đưa về cùng labelset | Sửa schema nhãn, không coi relabel là aggregation |
| Sau **keep** mất hết data | Regex không khớp hoặc source_labels thiếu | Ghép chuỗi nguồn, kiểm tra RE2 full match |
| Mất cảnh báo sau khi drop metric local | Recording/alerting rule phụ thuộc series bị loại | Xem rule và rollback thay đổi |
| Bỏ replica label ở write relabel nhưng alerts vẫn trùng | Alerting dùng **alert_relabel_configs** riêng | Xem tập nhãn cuối tại Alertmanager |

### 9.1. Quy trình điều tra an toàn

1. Xác minh target có được **discovery** hay bị loại trước scrape.
2. Kiểm tra **up**, lỗi scrape, endpoint, scheme/path và **scrape_samples_scraped**.
3. So sánh metric cụ thể tại endpoint **/metrics** với PromQL local.
4. Kiểm tra **metric_relabel_configs**, regex và thứ tự rule nếu local bị thiếu.
5. Kiểm tra dashboard, recording/alerting rules có còn đủ dữ liệu sau khi lọc không.
6. Nếu chỉ backend thiếu, kiểm tra **external_labels**, **write_relabel_configs**, hàng đợi remote write và receiver.
7. Với HA, xác minh hai sources có cùng nghĩa và backend dedup đúng cấu hình.

Đừng sửa **write_relabel_configs** để cứu metric đã bị loại bởi metric_relabel_configs trước đó. Đừng sửa **metric_relabel_configs** khi target không xuất hiện do rule **keep** ở giai đoạn discovery.

### 9.2. PromQL xác minh

**Target còn khỏe:**

~~~promql
up{job="checkout-api"}
~~~

**Số samples trước metric relabeling:**

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

**Số samples sau metric relabeling:**

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

**Số series có dữ liệu tức thời của metric:**

~~~promql
count(checkout_requests_total{job="checkout-api"})
~~~

**Tốc độ tạo series mới trong head:**

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Các metric **scrape_samples_scraped** và **scrape_samples_post_metric_relabeling** là thông số của mỗi lần scrape, không phải Counter samples/giây. Chúng không nên bị đưa trực tiếp vào **rate()** để ước tính tốc độ ingestion. Có thể xem các TSDB metrics riêng hoặc TSDB status API để điều tra cardinality.

## 10. Xác minh cấu hình và triển khai

### 10.1. Kiểm tra YAML, config đã load

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Lệnh này phát hiện nhiều lỗi cấu hình nhưng **không chứng minh regex sẽ giữ đúng targets**. Một keep rule hợp lệ về YAML vẫn có thể bỏ toàn bộ targets.

Khi cấu hình được áp dụng trên môi trường có quyền truy cập, kiểm tra:

~~~bash
curl -s 'http://localhost:9090/api/v1/targets?state=any'
curl -s 'http://localhost:9090/api/v1/status/config'
~~~

Các endpoint này trả dữ liệu hạ tầng; giới hạn quyền truy cập phù hợp. Ở Targets UI, quan sát **Active/Dropped targets**, discovered labels và URL đã được relabel. Số dropped targets được hiển thị có thể chịu giới hạn cấu hình giữ thông tin nên không nhất thiết bao gồm mọi target từng bị loại.

### 10.2. Kiểm tra regex với nhiều trường hợp

~~~yaml
# Chỉ giữ đúng production:
- source_labels: [environment]
  regex: production
  action: keep

# Giữ production hoặc staging:
- source_labels: [environment]
  regex: "production|staging"
  action: keep

# Drop metric names bắt đầu với debug_:
- source_labels: [__name__]
  regex: "debug_.*"
  action: drop
~~~

Nếu nhãn environment thiếu, một keep rule yêu cầu chính xác production sẽ bỏ đối tượng đó. Nếu cần mặc định an toàn, phải xác định trước rõ **giữ hay bỏ khi thiếu label**, không tự cho rằng nhãn luôn tồn tại.

### 10.3. Canary và rollback

Để tránh mất metrics sản xuất:

1. Ghi rõ số targets và metric families cần giữ, đặc biệt metrics phục vụ alerts.
2. Thử trên một nhóm targets hoặc một Prometheus canary.
3. So sánh **Active targets**, **up**, mẫu trước/sau metric relabel và **head series**.
4. Nếu dùng remote write, kiểm tra metric/label thực tế tại backend và backlog gửi.
5. Kiểm tra recording rules, alerting rules và các panel Grafana.
6. Rollback bộ lọc nếu ảnh hưởng metric cần thiết; không xóa TSDB/WAL để sửa sai relabeling.
7. Khi thay nhãn định danh như cluster/replica, lập kế hoạch chuyển query/rules trên backend ngoài vì series identity có thể thay đổi.

## 11. Bài thực hành: dự đoán dữ liệu đi qua ba giai đoạn

### 11.1. Bài toán

Có ba targets:

| Target | Environment | Metrics |
|---|---|---|
| checkout-prod-1:8080 | production | checkout_requests_total, checkout_cache_items, debug_trace_samples |
| checkout-prod-2:8080 | production | checkout_requests_total, checkout_cache_items |
| checkout-stage-1:8080 | staging | checkout_requests_total, debug_trace_samples |

Yêu cầu: **chỉ scrape production**, **không lưu debug vào local**, **giữ cache local**, **chỉ gửi requests_total lên remote**, và có external labels cho cụm/replica.

### 11.2. Cấu hình bài giải

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    monitoring_cluster: checkout-prod
    prometheus_replica: prom-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-prod-1:8080", "checkout-prod-2:8080"]
        labels:
          environment: production
      - targets: ["checkout-stage-1:8080"]
        labels:
          environment: staging

    relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop

remote_write:
  - url: https://metrics-storage.example.net/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: checkout_requests_total
        action: keep
~~~

Các hostname và remote endpoint là minh họa; cần thay bằng hệ thống lab có quyền truy cập, cấu hình TLS/xác thực phù hợp.

### 11.3. Đáp án kiểm tra

**Một:** Có bao nhiêu targets được scrape? **Hai** targets production; staging bị loại trước HTTP scrape.

**Hai:** Debug metric có trong local TSDB không? **Không có samples mới** sau rule drop; lịch sử trước thay đổi nếu có vẫn tuân retention.

**Ba:** checkout_cache_items có thể dùng cho Grafana local không? **Có** vì metric được giữ tại local TSDB.

**Bốn:** checkout_cache_items được gửi remote không? **Không** vì remote write chỉ giữ checkout_requests_total.

**Năm:** external labels có làm local query mang monitoring_cluster không? **Không tự động**, trừ khi label đã có từ nguồn/target/rule.

**Sáu:** checkout_requests_total gửi remote có các external labels không? **Có nếu các tên nhãn đó còn thiếu**, vì external labels được bổ sung trước write relabel.

**Bảy:** Nếu chuyển bộ lọc debug từ metric relabel sang write relabel thì sao? Debug có thể tồn tại local; không gửi remote theo quy tắc của endpoint. Trong bài này remote **keep** chỉ giữ checkout_requests_total nên các metric khác vẫn bị loại ở đường ra.

**Tám:** Nếu thay keep production thành metric_relabel_configs, staging có được HTTP scrape không? **Có**, và series tự sinh như **up** có thể còn; chỉ những samples exporter bị lọc trước TSDB.

**Chín:** Có thể lấy labeldrop để cộng hai Counter chỉ khác status thành một Counter tổng không? **Không**. Relabel không cộng values; cần instrumentation hoặc PromQL aggregation.

**Mười:** Thêm replica label có tự bật HA dedup không? **Không**, backend/query layer phải được cấu hình nhận diện các replicas.

### 11.4. Các bước kiểm chứng thực tế

1. Chạy exporter thí nghiệm có ít nhất một metric trong mỗi nhóm.
2. Chạy Prometheus lúc chưa có relabel và ghi nhận targets, metrics.
3. Thêm target relabel, xem Active/Dropped targets.
4. Thêm metric relabel, so sánh **scrape_samples_scraped** với **scrape_samples_post_metric_relabeling** và metric local.
5. Thêm remote write trên môi trường thử nghiệm, đối chiếu metric giữ local nhưng bị lọc trên backend.
6. Đổi có chủ đích regex production thành giá trị không khớp rồi kiểm tra targets bị loại; rollback lại.
7. Thử một tập labels có thể va chạm khi labeldrop để giải thích vì sao không dùng nó như aggregation.
8. Xác nhận dashboard/alerts không mất metrics quan trọng sau khi cấu hình được khôi phục.

## 12. Checklist và kết luận

Trước khi duyệt một thay đổi relabeling, kiểm tra:

- [ ] Mục tiêu là **target**, **sample local** hay **sample remote**?
- [ ] Nguồn nhãn có tồn tại ở **đúng giai đoạn** chưa (**__meta_*** trước scrape hay **__name__** sau scrape)?
- [ ] Regex RE2 có khớp toàn bộ chuỗi như mong muốn? Nên dùng **keep** hay **drop**?
- [ ] Các rule theo thứ tự có phụ thuộc kết quả rule trước không?
- [ ] Có nguy cơ **labeldrop/labelkeep** tạo duplicate series không?
- [ ] Metrics bị drop có đang dùng cho alerts, recording rules, Grafana không?
- [ ] External labels và backend HA dedup có được định cấu hình nhất quán không?
- [ ] Các ngưỡng sample_limit/body_size_limit và cardinality budget có được đo và kiểm tra không?
- [ ] Đã có canary, readback cấu hình thực tế, runbook và rollback chưa?

**Kết luận cần nhớ:**

- **relabel_configs** quyết định **target nào được scrape** và URL/nhãn target.
- **metric_relabel_configs** quyết định **samples nào được lưu ở local TSDB**.
- **write_relabel_configs** quyết định **samples nào được gửi đến một remote_write endpoint** sau external labels.
- Cả ba có cú pháp gần giống, nhưng **đổi vị trí một rule có thể biến thay đổi dữ liệu remote thành mất dữ liệu local hoặc ngừng scrape cả target**.
- Giải quyết cardinality từ instrumentation và service discovery, không lạm dụng labeldrop tạo collision.
- Kiểm tra bằng targets UI, PromQL local và query backend ngoài để biết chính xác dữ liệu bị thay đổi ở đâu.

**Tiêu chí hoàn thành:** người học phân loại được ba loại relabel, đọc được luồng tác động của một file YAML, kiểm thử target/metric/remote thật, tính chi phí cơ bản và xử lý tình huống mất target, mất metric hoặc remote thiếu dữ liệu mà không gây ảnh hưởng sang tầng khác.

## Tài liệu tham khảo

1. [Prometheus – Configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): source_labels, separator, regex và các action.
2. [Prometheus – Configuration: scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config): relabel_configs, metric_relabel_configs, discovery và scrape limits.
3. [Prometheus – Configuration: remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write): write_relabel_configs và external labels.
4. [Prometheus – Federation](https://prometheus.io/docs/prometheus/latest/federation/): giữ nhãn khi lấy dữ liệu từ Prometheus khác.
5. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): metric naming, labels và cardinality.
6. [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/): hạn chế metric/nhãn có chi phí quá cao.
7. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL và retention.
8. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): targets API và status config/TSDB.
9. [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): throughput và backlog khi gửi mẫu.
