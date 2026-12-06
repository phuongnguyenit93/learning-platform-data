# Giữ hoặc loại đích bằng keep và drop

Một Prometheus sử dụng service discovery có thể phát hiện hàng trăm địa chỉ, nhưng không phải địa chỉ nào cũng cần được scrape. Một số target thuộc môi trường thử nghiệm, một số không cung cấp metrics, một số đã được giám sát bởi collector khác. Nếu scrape tất cả, hệ thống dễ tăng lưu lượng, số series trong TSDB, cardinality, chi phí remote write và khả năng báo động sai. **Target relabeling** cho phép quyết định **giữ** hoặc **loại** một target trước khi gửi HTTP request bằng hai action `keep` và `drop`.

Bài học thuộc chương **Tái gán nhãn** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Trong hành trình vận hành Prometheus từ discovery, scrape, thiết kế nhãn, PromQL đến recording/alerting rules và Grafana, đây là một quyết định nằm **trước ingestion**: nếu một target đã bị loại ở bước này, Prometheus **không scrape target đó**, nên không có samples mới từ nó để lưu TSDB hay gửi remote write.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác cách `keep` và `drop` quyết định target tồn tại hay bị loại.
2. Viết `relabel_configs` lọc theo nhãn cấu hình tĩnh, nhãn discovery của Kubernetes và nhãn nội bộ `__address__`.
3. Hiểu quy tắc `source_labels`, `separator`, regex RE2 neo hai đầu, giá trị rỗng của nhãn bị thiếu và thứ tự áp dụng nhiều rules.
4. Phân biệt **target-level** `keep`/`drop` với lọc **sample-level** trong `metric_relabel_configs` và `write_relabel_configs`, cũng như `labelkeep`/`labeldrop`.
5. Kiểm chứng target được giữ/bị loại qua giao diện Service Discovery, Targets, HTTP API và `up`; biết tại sao target bị drop **không đồng nghĩa với `up=0`**.
6. Áp dụng cấu hình theo nguyên tắc an toàn, tránh vô tình loại toàn bộ targets hoặc làm hỏng dashboard, SLO và cảnh báo.

## 2. keep và drop nằm ở đâu trong pipeline?

```mermaid
flowchart LR
    SD["Service discovery<br/>hoặc static_configs"] --> L["Label set của target<br/>__meta_*, __address__, job"]
    L --> R{"relabel_configs<br/>keep / drop"}
    R -->|"Giữ"| S["HTTP scrape /metrics"]
    R -->|"Loại"| X["Không scrape target"]
    S --> MR["metric_relabel_configs"]
    MR --> T["TSDB / PromQL / Rules"]
    T --> RW["remote_write<br/>write_relabel_configs"]
```

`relabel_configs` được áp dụng sau khi Prometheus khám phá một target và **trước khi bắt đầu scrape**. Các rules được xử lý lần lượt theo thứ tự khai báo:

- `action: keep`: chỉ **giữ** đối tượng nếu chuỗi được tạo từ `source_labels` **khớp** `regex`; không khớp thì **loại**.
- `action: drop`: **loại** đối tượng nếu chuỗi đó **khớp** `regex`; không khớp thì **giữ để xử lý tiếp**.
- Sau khi một rule loại target, các rule tiếp theo **không cứu lại target đó**.
- Với target sống sót, Prometheus hoàn tất các bước relabel, chuẩn hóa nhãn nội bộ rồi lập lịch scrape.

| Chuỗi nguồn so với `regex` | `action: keep` | `action: drop` |
|---|---|---|
| Khớp | Giữ, chuyển sang rule tiếp theo | **Loại** target |
| Không khớp | **Loại** target | Giữ, chuyển sang rule tiếp theo |

Hai action này không sửa giá trị nhãn. Nếu cần đổi `__address__`, `job` hoặc nhãn môi trường, sử dụng `replace` (hay action biến đổi phù hợp) ở bước relabel riêng.

## 3. Cấu trúc một rule và cách kiểm tra điều kiện

Một cấu hình điển hình:

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: "production"
```

Phương pháp Prometheus xử lý:

1. Lấy giá trị `environment` trong **label set của target đang được xử lý**.
2. Nếu không tồn tại, dùng chuỗi rỗng `""` làm giá trị nhãn đó.
3. So khớp chuỗi thu được với biểu thức RE2 trong `regex`.
4. Rule `keep` giữ target nếu **khớp**, loại nếu **không khớp**.

Ví dụ:

| Target | `environment` | Khớp `production`? | Kết quả |
|---|---|---|---|
| `api-prod-1:9100` | `production` | Có | Giữ |
| `api-prod-2:9100` | `production` | Có | Giữ |
| `api-stg:9100` | `staging` | Không | Loại |
| `api-unknown:9100` | Không có nhãn | Không, chuỗi nguồn là `""` | Loại |

Với `action: drop` và cùng regex `production`, kết quả **đảo ngược**: hai target production bị loại; staging và target thiếu nhãn vẫn được giữ.

### 3.1. Các trường cấu hình liên quan

| Trường | Tác dụng | Mặc định / chú ý |
|---|---|---|
| `action` | Loại thao tác, ví dụ `keep` hoặc `drop` | Mặc định là `replace`, vì thế **luôn khai báo `action`** khi muốn lọc |
| `source_labels` | Danh sách nhãn đầu vào, theo đúng thứ tự | Nhãn không tồn tại có giá trị rỗng |
| `separator` | Ký tự nối nhiều giá trị `source_labels` | Mặc định `;` |
| `regex` | Mẫu RE2 để đối chiếu chuỗi đã nối | Mặc định `(.*)`; với keep/drop **phải đặt regex có ý nghĩa** |
| `target_label` | Nhãn đích để ghi khi `replace`, `hashmod`, v.v. | **Không cần** cho `keep`/`drop` |
| `replacement` | Giá trị thay thế cho action ghi nhãn | Không có tác dụng quyết định keep/drop |

Trong file YAML dùng `regex: "true"` hoặc `regex: 'production|staging'`. Dấu ngoặc kép/đơn ở đây là cú pháp YAML, không phải một phần của nội dung regex. Nếu regex có ký tự dấu gạch chéo ngược (backslash), chú ý escaping của YAML: dùng nháy đơn thường thuận tiện hơn khi cần biểu thức có backslash.

### 3.2. Regex được neo ở cả hai đầu

Prometheus dùng RE2 và **tự neo regex ở đầu/cuối chuỗi**. Ví dụ với `source_labels: [environment]`:

| Regex | `production` | `production-east` | `preproduction` |
|---|---|---|---|
| `production` | Khớp | Không | Không |
| `production.*` | Khớp | Khớp | Không |
| `.*production.*` | Khớp | Khớp | Khớp |
| `production|staging` | Khớp | Không | Không |

Nếu muốn kết quả **chứa** một chuỗi con, dùng `.*production.*`. Nhưng trong bộ lọc môi trường, khớp một phần có thể **giữ nhầm** `preproduction`. Nên ưu tiên regex **khớp chính xác** nhãn chuẩn hóa, ví dụ `production` hoặc `production|staging`.

Không phải mọi cú pháp PCRE đều có trong RE2: không dùng lookaround hoặc backreferences kiểu PCRE rồi kỳ vọng Prometheus hiểu. Dùng bộ regex đơn giản, rõ ràng và kiểm thử với dữ liệu target thực tế.

### 3.3. Nhãn thiếu và regex khớp chuỗi rỗng

Giả sử discovery không cung cấp nhãn `prometheus_scrape` cho một target:

```yaml
# Sai về chủ đích nếu mục tiêu là chỉ scrape target có nhãn:
relabel_configs:
  - action: keep
    source_labels: [prometheus_scrape]
    regex: ".*"
```

Vì `.*` khớp **cả chuỗi rỗng**, target **thiếu nhãn** vẫn được giữ. Nếu mục tiêu là chỉ scrape những target ghi rõ đồng ý, dùng:

```yaml
relabel_configs:
  - action: keep
    source_labels: [prometheus_scrape]
    regex: "true"
```

Khi đó chỉ giá trị chính xác `true` được giữ; `false`, thiếu nhãn, `True` hoặc `yes` sẽ bị loại. Có thể dùng `.+` để kiểm tra nhãn **không rỗng**, nhưng nó **không xác nhận** nhãn đó có giá trị hợp lệ.

## 4. Thực hành với static_configs: chỉ giữ môi trường production

Một file `prometheus.yml` **độc lập**, có thể kiểm tra cấu hình bằng `promtool`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-prod-1:9100", "checkout-prod-2:9100"]
        labels:
          environment: production
          team: payments

      - targets: ["checkout-stg:9100"]
        labels:
          environment: staging
          team: payments

      - targets: ["checkout-dev:9100"]
        labels:
          environment: development
          team: payments

    relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: "production"
```

Kết quả sau target relabeling:

| Target | Nhãn | Giữ/loại |
|---|---|---|
| `checkout-prod-1:9100` | `environment=production` | **Giữ**, Prometheus scrape |
| `checkout-prod-2:9100` | `environment=production` | **Giữ**, Prometheus scrape |
| `checkout-stg:9100` | `environment=staging` | **Loại**, không scrape |
| `checkout-dev:9100` | `environment=development` | **Loại**, không scrape |

Nếu DNS, mạng hoặc exporter chưa tồn tại trong lab, các target production **được giữ** nhưng có thể hiển thị `DOWN` vì scrape không thành công. **Giữ target ≠ bảo đảm scrape thành công.**

Bạn không cần xóa staging/development khỏi `static_configs` để lọc: vẫn có thể khai báo chung rồi dùng `keep`. Tuy nhiên nếu danh sách tĩnh rất nhỏ, tách job hoặc chỉ khai báo target thực sự cần thiết đôi khi đơn giản hơn. Lọc ở target relabeling có giá trị đặc biệt khi danh sách đến từ **service discovery động**.

## 5. Dùng drop để loại đích không muốn thu thập

Khi đa số target được phép scrape, chỉ một số ít cần loại, `drop` diễn đạt ngắn gọn hơn một danh sách `keep` phức tạp.

Ví dụ **loại target đang bảo trì**, nhưng vẫn giữ những target không có nhãn bảo trì:

```yaml
scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-1:9100"]
        labels:
          maintenance: "false"
      - targets: ["node-2:9100"]
        labels:
          maintenance: "true"
      - targets: ["node-3:9100"]

    relabel_configs:
      - action: drop
        source_labels: [maintenance]
        regex: "true"
```

`node-2` bị loại; `node-1` và `node-3` vẫn được scrape nếu có thể kết nối. Tuy nhiên đây là **ví dụ theo chính sách vận hành đã định nghĩa**. Không tự động loại mọi node đang bảo trì trong production nếu đội trực vẫn cần giám sát: có những thời điểm giám sát quan trọng nhất là lúc thay đổi hệ thống.

Một ví dụ loại **hai môi trường thử nghiệm**:

```yaml
relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "sandbox|development"
```

Vì regex neo hai đầu, `development-eu` không khớp mẫu này. Nếu chuẩn tên thực sự có hậu tố vùng, mở rộng regex có chủ đích như `development(-[a-z0-9]+)?|sandbox(-[a-z0-9]+)?`, rồi kiểm thử xem có giữ/loại đúng những giá trị đang dùng.

## 6. Kết hợp keep và drop: nhiều điều kiện có thứ tự

Một bộ lọc thường cần **giữ môi trường production**, sau đó **loại các target của một nhóm bị loại trừ**, rồi **loại các target đang bảo trì**.

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: "production"

  - action: keep
    source_labels: [team]
    regex: "payments|checkout"

  - action: drop
    source_labels: [maintenance]
    regex: "true"
```

Đọc theo thứ tự:

1. Target không phải production bị loại ngay.
2. Trong số target còn lại, chỉ giữ team payments hoặc checkout.
3. Trong số còn lại, loại target có `maintenance=true`.

| Target | `environment` | `team` | `maintenance` | Kết quả |
|---|---|---|---|---|
| A | production | payments | false | Giữ |
| B | production | checkout | true | Loại ở rule 3 |
| C | staging | payments | false | Loại ở rule 1 |
| D | production | search | false | Loại ở rule 2 |
| E | production | payments | thiếu | Giữ |

Ở đây các `keep` liên tiếp hoạt động giống điều kiện **AND**: target phải qua **tất cả** bộ lọc keep. Các `drop` hoạt động như **điều kiện loại trừ**: chỉ cần khớp một rule drop thì target đã bị loại. Việc đặt rule `replace` trước `keep` có thể thay đổi dữ liệu mà `keep` nhìn thấy; luôn xác định chuỗi nhãn **tại đúng vị trí của rule**.

### 6.1. Kết hợp nhiều nhãn bằng separator

Bạn có thể yêu cầu **một tổ hợp cụ thể**:

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment, service]
    separator: ";"
    regex: "production;checkout"
```

Prometheus lấy các giá trị theo thứ tự `[environment, service]` và nối thành `production;checkout`. Đảo `source_labels` sẽ tạo `checkout;production` và không khớp regex cũ.

| `environment` | `service` | Chuỗi ghép | Kết quả |
|---|---|---|---|
| production | checkout | `production;checkout` | Giữ |
| production | catalog | `production;catalog` | Loại |
| staging | checkout | `staging;checkout` | Loại |
| *Thiếu* | checkout | `;checkout` | Loại |
| production | *Thiếu* | `production;` | Loại |

Nếu cần **nhiều tổ hợp hợp lệ**, nhóm regex cho rõ:

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment, service]
    separator: ";"
    regex: "(production;checkout|staging;checkout)"
```

Tránh biểu thức kiểu `production|checkout` trên chuỗi ghép: do regex neo hai đầu, biểu thức đó chỉ khớp **toàn chuỗi** là `production` hoặc `checkout`, không phải tổ hợp `production;checkout`.

## 7. Lọc target phát hiện từ Kubernetes

Kubernetes service discovery có thể tạo nhiều target từ Pod, Service hoặc Endpoints/EndpointSlice. Các nhãn nội bộ `__meta_kubernetes_*` cung cấp metadata để quyết định **target nào được scrape**.

Giả sử các Pod dùng annotation `prometheus.io/scrape: "true"` và container có port được đặt tên `metrics`. Có thể dùng:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"

      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: "metrics"

      - action: drop
        source_labels: [__meta_kubernetes_namespace]
        regex: "sandbox|load-test"

      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
```

**Giải thích từng bước:**

1. Rule đầu chỉ cho phép target từ Pod có annotation theo chính sách của ví dụ.
2. Rule thứ hai chỉ giữ port có tên `metrics` để tránh scrape nhầm port ứng dụng hoặc port healthcheck.
3. Rule thứ ba loại hai namespace bị loại trừ theo chính sách giả định.
4. Rule cuối sao chép namespace thành **nhãn thông thường `namespace`** trên samples đã scrape.

**Lưu ý triển khai:** đây không phải chính sách mặc định của Kubernetes hay Prometheus. Tên annotation `prometheus.io/scrape` phải **được tổ chức thực sự sử dụng**, và cấu hình Kubernetes RBAC/service account phải cho phép Prometheus khám phá Pod. Nếu ứng dụng không khai báo port tên `metrics`, rule thứ hai sẽ loại nó; cần điều chỉnh đúng topology thay vì giữ rule theo quán tính.

Các nhãn `__meta_kubernetes_*` được cung cấp **trong giai đoạn target relabeling** và không xuất hiện nguyên dạng trên time series sau khi scrape. Muốn dùng chúng trên Grafana/PromQL, sao chép giá trị sang nhãn thường trước khi chúng bị loại. Đừng dùng nhãn `__meta_kubernetes_pod_annotation_...` trong `metric_relabel_configs` rồi mong Prometheus vẫn còn giá trị discovery.

### 7.1. Vì sao nên ưu tiên filter theo metadata có chủ đích?

Không nên dùng `__address__` theo hostname/IP để phân biệt môi trường nếu service discovery đã có nhãn `__meta_kubernetes_namespace`, `__meta_kubernetes_pod_label_app` hay metadata ổn định khác. Địa chỉ pod/IP có thể thay khi reschedule; filter theo tên service/namespace/annotation được quản lý có thể dễ kiểm soát chính sách hơn.

Nếu một annotation không có ở tất cả Pod, `keep regex: "true"` sẽ **mặc định loại** Pod không opt-in. Đây là lựa chọn an toàn khi muốn chỉ scrape workload được phê duyệt, nhưng có thể bỏ sót metrics quan trọng nếu đội triển khai không biết phải thêm annotation. Cần có quy trình tài liệu hóa và kiểm thử.

## 8. Lọc dựa trên __address__ hoặc cổng

`__address__` là nhãn nội bộ mô tả địa chỉ target theo dạng `host:port`; dùng khi không có metadata phù hợp:

```yaml
relabel_configs:
  - action: keep
    source_labels: [__address__]
    regex: ".*:9100"
```

Rule này chỉ giữ địa chỉ kết thúc bằng `:9100`. Vì regex neo hai đầu, `node-1:9100` khớp nhưng `node-1:9101` không. Tuy nhiên rule **không chứng minh** endpoint đó thật sự là Node Exporter, chỉ lọc theo port. Nếu có yêu cầu phân biệt port/cấu hình chi tiết, dùng metadata discovery thay vì chỉ dựa vào chuỗi địa chỉ.

Nếu trước đó có `replace` đổi `__address__` từ địa chỉ mục tiêu sang địa chỉ Blackbox Exporter, một `keep` ở phía sau sẽ kiểm tra **địa chỉ exporter đã được thay**, không còn địa chỉ mục tiêu ban đầu. Với multi-target exporter, muốn lọc theo **URL cần probe** phải dùng `__param_target` hoặc nhãn tạm đã giữ URL trước khi rewrite.

Đừng lẫn nhãn `instance` với `__address__`: mặc định `instance` được đặt từ `__address__` sau target relabeling nếu chưa được định nghĩa. Nếu bạn thay `__address__` để chuyển hướng qua proxy/exporter, hãy chủ động đặt `instance` đúng với tài nguyên cần quan sát trước khi thay.

## 9. So sánh target keep/drop với các bộ lọc khác

Các action `keep` và `drop` có thể xuất hiện ở nhiều vị trí, nhưng **đối tượng bị loại khác nhau**.

| Vị trí cấu hình | Đối tượng được kiểm tra | Hệ quả của keep/drop |
|---|---|---|
| `scrape_configs[].relabel_configs` | **Target sau discovery, trước scrape** | Target không được scrape; không có samples mới từ target |
| `scrape_configs[].metric_relabel_configs` | **Sample đã được scrape và parse** | Chỉ bỏ/giữ samples trước ingest, **HTTP scrape vẫn diễn ra** |
| `remote_write[].write_relabel_configs` | **Series gửi tới remote storage** | Chỉ loại/giữ luồng gửi remote; **local TSDB vẫn có thể lưu** series đó |
| `alert_relabel_configs` | **Alerts chuẩn bị gửi tới Alertmanager** | Quyết định alert nào được gửi; **không quyết định target scrape** |
| `relabel_configs` trong Alertmanager discovery | **Target Alertmanager được khám phá** | Giữ/loại địa chỉ Alertmanager, **không liên quan target exporter** |

Ví dụ hai cấu hình trông giống nhau nhưng tác động khác nhau:

```yaml
# Cấu hình A: hoàn toàn không scrape target có environment=development.
relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "development"
```

```yaml
# Cấu hình B: vẫn scrape, nhưng loại samples có nhãn environment=development
# ở bước trước khi ingest.
metric_relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "development"
```

Cấu hình B vẫn cần mạng, CPU và xử lý HTTP response của target đã scrape. Nó cũng khác cấu hình C:

```yaml
# Cấu hình C: ở dưới một remote_write destination cụ thể.
write_relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "development"
```

Cấu hình C **không làm giảm số series trong local TSDB** của Prometheus Server. Việc quyết định nơi lọc tùy mục tiêu: muốn **không liên hệ target** dùng target relabel; muốn **chỉ lưu một số metrics** từ target dùng metric relabel; muốn **chỉ gửi một tập metrics** ra backend dùng write relabel.

### keep/drop không phải labelkeep/labeldrop

`keep` và `drop` quyết định **giữ hoặc loại nguyên đối tượng** (target, sample hoặc alert tùy vị trí). Trong khi đó:

- `labelkeep` chỉ **giữ những tên nhãn khớp regex**, loại các nhãn khác khỏi đối tượng.
- `labeldrop` **loại các nhãn có tên khớp regex**, không tự xóa cả target.

Ví dụ `labeldrop regex: "pod"` không tương đương `drop source_labels: [pod] regex: ".*"`. Rule thứ nhất xóa nhãn `pod`; rule thứ hai sẽ loại cả target nếu giá trị `pod` khớp `.*`, kể cả khi giá trị rỗng. Xóa nhãn định danh có thể khiến nhiều target/series mất khả năng phân biệt, gây xung đột hoặc kết quả tổng hợp sai.

`keepequal` và `dropequal` cũng là các action khác: chúng so sánh chuỗi nguồn với **giá trị của `target_label`**, không phải so với một regex tùy ý. Bài này tập trung vào `keep` và `drop` theo regex.

## 10. Ảnh hưởng đến up, staleness, TSDB và các cảnh báo

Một quy tắc `drop` trong `relabel_configs` có thể làm **một target biến mất khỏi tập targets đang được scrape**, chứ không làm `up` của nó chuyển thành 0.

| Tình huống | Trong Targets / Service Discovery | Trong PromQL |
|---|---|---|
| Target **được giữ**, scrape thành công | Active target, health **UP** | `up{job="...",instance="..."} = 1` |
| Target **được giữ**, HTTP scrape lỗi | Active target, health **DOWN**, có lastError | `up{...} = 0` |
| Target **bị drop** trước scrape | Có thể thấy trong Dropped Targets/Service Discovery tùy cấu hình | **Không có series `up` mới** cho target này |
| Target đã từng được scrape rồi mới bị drop | Active → dropped, tùy chu kỳ discovery/reload | Samples cũ có thể còn trong dữ liệu lịch sử; instant query sẽ ngừng thấy series sau khi xử lý staleness/lookback |

**Không đồng nhất “không có `up`” với “`up=0`”.** Một alert như:

```promql
up{job="checkout"} == 0
```

chỉ phát hiện target **vẫn được scrape nhưng lần scrape lỗi**. Nó **không tự phát hiện** một target bị lọc mất, không còn tồn tại trong discovery hoặc cả job vô tình chỉ còn 0 targets.

Nếu muốn phát hiện **cả job không còn series `up`**, có thể cân nhắc:

```promql
absent(up{job="checkout"})
```

Nhưng `absent(...)` trả kết quả khi **toàn bộ selector không có series**, không phát hiện thiếu một replica trong job còn nhiều replicas. Để phát hiện mất target cụ thể, cần có nguồn sự thật về **số target mong đợi**, số replicas từ Kubernetes/kube-state-metrics hoặc quy tắc định danh theo service ổn định.

Khi target bị loại, dữ liệu **cũ** trong TSDB không bị xóa ngay; nó được giữ theo chính sách retention. Các query range có thể vẫn hiển thị lịch sử trước khi drop, còn instant query phụ thuộc dấu stale và lookback. Không dùng API xóa dữ liệu để “dọn” target đã loại nếu chưa có yêu cầu và kế hoạch rất rõ.

## 11. Kiểm tra target đã bị loại ở đâu?

### 11.1. Xác minh cấu hình và reload

```bash
promtool check config prometheus.yml
```

Sau khi cập nhật cấu hình và reload Prometheus theo cách triển khai (ví dụ `SIGHUP` hoặc `systemctl reload prometheus` khi unit hỗ trợ), kiểm tra:

```promql
prometheus_config_last_reload_successful
```

`promtool check config` kiểm tra **cú pháp và tính hợp lệ cấu hình**, nhưng không biết bạn có vô tình viết regex quá rộng khiến loại hết targets hay không. `prometheus_config_last_reload_successful = 1` chỉ xác nhận reload thành công ở mức Prometheus, không chứng minh filter đúng ý nghiệp vụ.

### 11.2. Xem Service Discovery và Targets

Trên Prometheus UI, tìm **Service Discovery** và **Targets**. Tùy phiên bản, các trang thường có đường dẫn `/service-discovery` và `/targets`. Chú ý hai nhóm:

- **Active targets:** các target vẫn được giữ sau relabel, được lập lịch scrape.
- **Dropped targets:** các target đã bị loại bởi relabel; thông tin về chúng có thể bị giới hạn bởi `keep_dropped_targets` và số lượng target lớn.

Trước khi kết luận, so sánh nhãn **trước relabel** với nhãn **sau relabel**. Một target mất đi có thể vì `keep` không khớp do nhãn thiếu hoặc do một `drop` phía sau, không hẳn là do exporter lỗi.

### 11.3. Dùng HTTP API để kiểm tra

```bash
# Lấy danh sách active và dropped targets (theo phiên bản hỗ trợ).
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

JSON thường có hai mảng `activeTargets` và `droppedTargets`. Các trường `discoveredLabels` thể hiện nhãn từ discovery **trước** relabel, còn `labels` của active target cho biết nhãn thông thường **sau** relabel. `scrapeUrl`, `health`, `lastError` giúp điều tra những target vẫn active nhưng scrape không thành công.

Để khoanh vùng job:

```bash
curl -fsSG \
  --data-urlencode 'scrapePool=checkout' \
  'http://127.0.0.1:9090/api/v1/targets'
```

`keep_dropped_targets` trong `scrape_configs` giới hạn số target bị drop được **giữ trong bộ nhớ để quan sát**; `0` nghĩa là **không đặt giới hạn** theo tài liệu cấu hình hiện hành. Với discovery có rất nhiều target bị loại, cần cân bằng nhu cầu debug và bộ nhớ. API không bảo đảm giữ toàn bộ lịch sử dropped targets theo thời gian.

Một số phiên bản có API thử nghiệm `/api/v1/targets/relabel_steps` để thấy từng rule và kết quả. Endpoint này được tài liệu ghi rõ là **experimental**, có thể thay đổi/biến mất; không phụ thuộc vào nó làm giao diện tích hợp production ổn định.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Sau reload không còn target nào | `keep` quá chặt, thiếu nhãn, regex sai, nhiều rules AND | So `discoveredLabels` và từng rule; thử một target có nhãn chắc chắn |
| `drop` dường như không có tác dụng | Regex không khớp chính xác, sai tên `source_labels`, target đã thay nhãn trước đó | Xem giá trị nhãn tại đúng bước relabel; nhớ regex neo hai đầu |
| Target thiếu annotation nhưng vẫn được scrape | `keep regex: ".*"` khớp cả chuỗi rỗng | Dùng `regex: "true"` hoặc biểu thức chỉ nhận giá trị cụ thể |
| Job production vô tình scrape staging | Dùng `regex: ".*production.*"` làm khớp `preproduction` hoặc đặt rule trên nhãn sai | Chuẩn hóa label và dùng regex chính xác |
| Target chỉ biến mất trong PromQL, không hiển thị DOWN | Target bị relabel drop/discovery mất thay vì scrape lỗi | Kiểm tra active/dropped targets; phân biệt thiếu `up` và `up=0` |
| `up=1` nhưng vẫn không thấy metric cần tìm | Target còn nhưng metric đã bị lọc tại `metric_relabel_configs` hoặc exporter không xuất | Kiểm tra exporter, metric relabeling và query selector |
| Target bị loại sai sau khi đổi `__address__` | Rule `keep/drop` đang đọc địa chỉ **đã được rewrite** | Đổi thứ tự rules hoặc lưu giá trị trước rewrite vào `__tmp_*`/nhãn phù hợp |
| Scrape gấp đôi cùng endpoint | Hai job/collector cùng giữ target | Kiểm tra nhãn `job`/`instance`, nguồn SD và sở hữu scrape |
| Dropped targets tăng quá lớn | Discovery sinh quá nhiều đối tượng không cần scrape | Thử lọc sớm, giới hạn `keep_dropped_targets` khi cần, quan sát tài nguyên |
| Sau filter dashboard báo giảm traffic | Đã loại một phần replica/target cần theo dõi | Đối chiếu target mong đợi và SLO; rollback nếu filter sai |

### Thứ tự rules và nhãn tạm

Khi cần biến đổi nhãn trước rồi lọc, có thể dùng `__tmp_` để giữ giá trị tạm:

```yaml
relabel_configs:
  - action: replace
    source_labels: [environment]
    target_label: __tmp_environment
    regex: "(.*)"

  - action: keep
    source_labels: [__tmp_environment]
    regex: "production"
```

Đây là ví dụ minh họa việc một rule sau sử dụng giá trị do rule trước tạo. Vì chỉ muốn lọc theo `environment`, thực tế **không cần** bước trung gian này; một `keep source_labels: [environment]` đơn giản hơn. Nhãn `__tmp_` có ích khi kết quả phải qua nhiều bước biến đổi trước khi lọc, và được Prometheus dành riêng cho relabeling.

Nếu cần giữ lại giá trị làm nhãn cuối cùng trên series, dùng tên nhãn thông thường như `environment`, không kỳ vọng nhãn `__tmp_` tự xuất hiện trong PromQL.

## 13. An toàn triển khai và khả năng quan sát sau lọc

Quy tắc lọc target ảnh hưởng đến cả hệ thống:

- **Scrape load:** giảm số HTTP requests, CPU exporter, lượng samples vào TSDB, băng thông remote write.
- **Cardinality:** nếu loại các target không cần, số series ingest giảm theo thời gian, nhưng dữ liệu lịch sử vẫn còn theo retention.
- **SLO và dashboards:** traffic/latency từ các target bị loại **không còn tham gia** tổng hợp, nên biểu đồ có thể nhìn “đẹp” hơn dù coverage giảm.
- **Alerting:** alert chỉ dựa `up == 0` có thể **im lặng** khi target bị loại. Cần kiểm tra target count mong đợi.
- **Discovery:** metadata có thể đổi khi deployment/rollout; bộ lọc theo annotation, namespace hay tên port cần được quản lý như một phần contract triển khai.
- **High availability:** nếu hai Prometheus chạy HA, phải xác định chính sách target filtering nhất quán và việc backend khử trùng lặp. Không dùng rule lọc khác nhau mà không đánh giá khoảng trống quan sát.

### Quy trình thay đổi có kiểm soát

1. **Xác định mục tiêu:** muốn giảm chi phí scrape, loại môi trường thử nghiệm, chỉ thu các service được opt-in hay chia tải giữa collector?
2. **Đo baseline:** ghi nhận danh sách targets active, số targets UP/DOWN, số samples/scrape, tỷ lệ `up` và các dashboard/SLO quan trọng.
3. **Viết filter nhỏ và rõ:** dùng nhãn ổn định với regex chính xác, ưu tiên whitelist `keep` khi cần opt-in; dùng `drop` cho ngoại lệ nhỏ.
4. **Đối chiếu nhãn:** xác minh tên thật trong `discoveredLabels` của mục tiêu trước khi viết regex.
5. **Kiểm tra trước khi reload:** `promtool check config`; có phương án rollback YAML.
6. **Reload và kiểm tra:** `prometheus_config_last_reload_successful`, active/dropped targets và `up` trong ít nhất vài chu kỳ scrape.
7. **Kiểm tra tác động:** so số lượng targets mong đợi với active, so số series và traffic, kiểm tra SLO, rules, Grafana và remote storage.
8. **Theo dõi trong các đợt rollout sau:** target mới được phát hiện phải mang nhãn/annotation phù hợp, tránh một lần đổi convention khiến toàn bộ workload bị loại.

Không coi việc Prometheus chấp nhận YAML là đủ điều kiện để đưa filter vào production. **Tính đúng đắn là coverage của những target cần giám sát**, không chỉ mức giảm CPU hoặc cardinality.

## 14. Bài thực hành: lọc bốn targets và xác minh bằng API

**Điều kiện:** một Prometheus Server có thể truy vấn PromQL, `promtool` cùng phiên bản, quyền xem `/targets` và `/service-discovery`. Bài tập chỉ chạy trong lab. Bạn có thể dùng exporter thử nghiệm; hostname sau đây là giá trị minh họa, không phải endpoint công khai có sẵn.

### Phần A — Lập danh sách

Tạo `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout_lab
    static_configs:
      - targets: ["prod-a:9100"]
        labels: {environment: production, team: payments, maintenance: "false"}
      - targets: ["prod-b:9100"]
        labels: {environment: production, team: payments, maintenance: "true"}
      - targets: ["stg-a:9100"]
        labels: {environment: staging, team: payments, maintenance: "false"}
      - targets: ["prod-c:9100"]
        labels: {environment: production, team: search, maintenance: "false"}

    relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: "production"
      - action: keep
        source_labels: [team]
        regex: "payments"
      - action: drop
        source_labels: [maintenance]
        regex: "true"
```

**Dự đoán trước khi chạy:** chỉ `prod-a:9100` được giữ. `prod-b` bị rule bảo trì loại, `stg-a` bị rule môi trường loại, `prod-c` bị rule nhóm loại.

### Phần B — Kiểm tra và quan sát

1. Chạy `promtool check config prometheus.yml`. Nếu có lỗi YAML hoặc tên action sai, sửa trước khi reload.
2. Reload Prometheus theo cơ chế vận hành, kiểm tra `prometheus_config_last_reload_successful`.
3. Xem `/service-discovery` và `/targets`: **một active target**, ba dropped targets (tùy giới hạn hiển thị).
4. Gọi `/api/v1/targets?state=any` để xem `activeTargets` và `droppedTargets`; đối chiếu target với bảng dự đoán.
5. Nếu `prod-a` không chạy exporter thật, nó có thể hiện **DOWN**, nhưng vẫn là **active target**. Bài tập về relabel không yêu cầu phải có `up=1` để xác nhận target đã được giữ.

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

### Phần C — Thay đổi chính sách và kiểm tra khác biệt

1. Bỏ rule `drop maintenance=true`: dự kiến `prod-a` và `prod-b` được giữ.
2. Đổi rule environment thành `regex: "production|staging"`: dự kiến `stg-a` cũng được giữ, nhưng `prod-c` vẫn bị rule team loại.
3. Thêm một target production **thiếu nhãn `team`**: dự kiến bị loại bởi rule `keep team=payments`.
4. Đổi rule team thành `regex: ".*"`: target thiếu nhãn team có thể **được giữ**, chứng minh rủi ro của regex khớp chuỗi rỗng.
5. Khôi phục chính sách ban đầu, kiểm tra số active target trở lại đúng một. Ghi lại tác động tới `up` và dashboard trong từng bước.

### Phần D — Câu hỏi tự đánh giá

1. **`keep` với `regex: "payments"` gặp nhãn `team=search` sẽ làm gì?** Loại target.
2. **`drop` với `regex: "production"` gặp `environment=staging` sẽ làm gì?** Giữ target để xử lý rules tiếp theo.
3. **Hai rule `keep` liên tiếp có nghĩa điều kiện OR không?** Không; target phải vượt qua cả hai, tương đương AND trong trường hợp chỉ có phép lọc.
4. **`regex: "prod"` có khớp `production` không?** Không; regex được neo hai đầu, trừ khi dùng mẫu có `.*` thích hợp.
5. **Nhãn thiếu sẽ được giữ với `keep regex: ".*"` không?** Có; `.*` khớp chuỗi rỗng.
6. **Target bị drop có `up=0` không?** Không do thao tác drop; nó không được scrape và về sau sẽ không có series `up` hiện hành cho target đó.
7. **Dùng `metric_relabel_configs` với `drop` có loại HTTP scrape không?** Không; nó chỉ lọc samples sau scrape.
8. **`labeldrop` có giống `drop`?** Không; `labeldrop` loại nhãn theo **tên nhãn**, còn `drop` loại toàn bộ đối tượng khi giá trị nguồn khớp regex.

## 15. Checklist kiểm tra trước production

| Kiểm tra | Đạt khi |
|---|---|
| Phạm vi | Chỉ áp dụng `relabel_configs` cho job có chính sách lọc target rõ ràng |
| Source labels | Tên nhãn thực sự tồn tại ở bước target relabeling; metadata Kubernetes được kiểm tra từ SD |
| Regex | RE2 đúng, neo hai đầu; không mở quá rộng bằng `.*` khi cần opt-in |
| Nhãn thiếu | Đã kiểm thử một target không có nhãn nguồn |
| Thứ tự rules | Các bước `replace`/`keep`/`drop` không làm thay đổi ý nghĩa bất ngờ |
| Coverage | Số active targets so với số target **đáng lẽ** phải scrape khớp kế hoạch |
| Quan sát | Đã kiểm tra Service Discovery, Targets/API và `up` qua nhiều chu kỳ |
| Cảnh báo | Có phát hiện mất cả job hoặc mất replica, không chỉ `up == 0` |
| Dashboard/SLO | Không có dữ liệu quan trọng bị loại khiến kết quả tổng hợp thiếu |
| Rollback | Có phiên bản cấu hình trước thay đổi, quy trình reload và xác minh rõ |

## 16. Tài liệu tham khảo

- [Prometheus — Configuration / Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): định nghĩa `keep`, `drop`, `source_labels`, `separator`, regex neo hai đầu và cấu hình target relabeling.
- [Prometheus — HTTP API / Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): `activeTargets`, `droppedTargets`, `discoveredLabels` và `scrapePool`.
- [Prometheus — HTTP API / Relabel steps](https://prometheus.io/docs/prometheus/latest/querying/api/#relabel-steps): endpoint debug thử nghiệm cho các bước relabel.
- [Prometheus — Kubernetes discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): các nhãn metadata của Pod, namespace và container ports.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ý nghĩa nhãn `job`, `instance` và metric tự sinh `up`.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent()` để phát hiện selector không có series.
- [PromLabs — Keeping and dropping objects](https://training.promlabs.com/training/relabeling/writing-relabeling-rules/keeping-and-dropping-objects/): ví dụ minh họa keep/drop ở nhiều vị trí relabeling.

**Ghi nhớ:** **`keep` = chỉ giữ target khớp**, **`drop` = loại target khớp**. Trong `scrape_configs[].relabel_configs`, chúng chạy **trước HTTP scrape** nên quyết định một target có được giám sát hay không. Muốn áp dụng chính xác, luôn kiểm tra nhãn nguồn, giá trị rỗng, regex neo hai đầu, thứ tự rules và **active/dropped targets** sau reload; đừng dựa riêng vào biểu đồ `up` để xác nhận coverage.
