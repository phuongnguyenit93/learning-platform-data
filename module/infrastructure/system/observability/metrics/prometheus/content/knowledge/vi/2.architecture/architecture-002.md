# Vai trò của mục tiêu thu thập, job, instance và bộ khám phá dịch vụ trong Prometheus

## 1. Bài toán: Prometheus biết phải thu thập metrics ở đâu bằng cách nào?

Trong mô hình **pull**, Prometheus chủ động gửi yêu cầu HTTP đến các endpoint xuất metrics theo một chu kỳ (scrape). Khi hệ thống chỉ có một máy chủ, ta có thể điền trực tiếp địa chỉ `host:port` vào cấu hình. Nhưng một hệ thống vận hành thực tế có thể chứa hàng chục node, nhiều bản sao của cùng ứng dụng và các Pod Kubernetes liên tục được tạo hoặc thay thế. Prometheus cần một cách để:

- Xác định **endpoint cụ thể** cần scrape (**target**).
- Nhóm các endpoint có cùng chính sách thu thập vào một **job**.
- Nhận diện **mỗi endpoint** khi lưu và truy vấn dữ liệu qua nhãn **`instance`**.
- Theo dõi các endpoint thay đổi theo thời gian bằng **service discovery (SD)**.
- Chuyển thông tin hạ tầng từ SD thành bộ nhãn có ích, đồng thời loại các endpoint không cần thiết bằng **target relabeling**.

Đây là nền tảng cho các chủ đề tiếp theo của Prometheus: thiết kế nhãn, truy vấn PromQL, recording/alerting rules, lưu trữ TSDB, dashboard Grafana, hiệu năng và cardinality. Nếu nhầm khái niệm target, job và instance, dashboard dễ gộp sai dữ liệu, cảnh báo sai đối tượng hoặc bỏ sót thành phần đã biến mất khỏi discovery.

### Mục tiêu học tập

Sau bài học, bạn có thể giải thích vòng đời từ discovery đến chuỗi thời gian, đọc được ý nghĩa nhãn `job` và `instance`, viết một cấu hình scrape có SD/relabeling cơ bản, và phân biệt được **target bị lỗi scrape** với **target đã biến mất khỏi danh sách discovery**.

## 2. Bốn khái niệm và mối quan hệ

| Khái niệm | Ý nghĩa chính | Ví dụ | Câu hỏi mà nó trả lời |
| --- | --- | --- | --- |
| **Target** (mục tiêu thu thập) | Một endpoint mà Prometheus dự định gọi HTTP để lấy metrics, kèm bộ nhãn và cấu hình scrape sau xử lý | `http://10.20.0.15:9100/metrics` | “Scrape ở đâu?” |
| **Job** | Một cấu hình scrape trong `scrape_configs`; thường đại diện cho một loại workload hoặc cách thu thập chung | `job_name: node-exporter` | “Endpoint thuộc nhóm/chính sách thu thập nào?” |
| **Instance** | Nhãn đích `instance` dùng để nhận diện một target trong các chuỗi thời gian; mặc định lấy từ địa chỉ scrape sau target relabeling | `instance="10.20.0.15:9100"` | “Metrics này đến từ endpoint nào?” |
| **Service discovery** | Cơ chế lấy và cập nhật danh sách target ứng viên từ nguồn tĩnh hoặc động | `static_configs`, `file_sd_configs`, `kubernetes_sd_configs` | “Khi hạ tầng thay đổi, tìm các endpoint bằng cách nào?” |

**Quan hệ một-nhiều thường gặp:** một job có nhiều target; mỗi target có một tập nhãn đích, trong đó phổ biến nhất là `job` và `instance`. Một target có thể xuất hàng trăm hoặc hàng nghìn chuỗi thời gian vì mỗi tên metric và tổ hợp nhãn tạo nên một series riêng.

Ví dụ: job `node-exporter` gồm hai target:

```text
job="node-exporter"
├── instance="node-a.internal:9100" → http://node-a.internal:9100/metrics
└── instance="node-b.internal:9100" → http://node-b.internal:9100/metrics
```

Hai target có cùng `job` nhưng `instance` khác nhau. Khi Prometheus nhận một mẫu có tên `node_memory_MemAvailable_bytes`, các nhãn đích được gắn cùng những nhãn do exporter cung cấp. Ví dụ minh họa:

```promql
node_memory_MemAvailable_bytes{job="node-exporter",instance="node-a.internal:9100"}
```

Lưu ý: **job không phải tiến trình ứng dụng**, **instance không nhất thiết là một máy chủ vật lý**, và **target không đồng nghĩa với mọi Pod hoặc Service có trong cụm**. Target được xác định bởi cách cấu hình discovery, chọn endpoint và relabeling. Một Pod nhiều cổng có thể sinh nhiều target ứng viên; một endpoint có thể bị loại trước khi scrape.

## 3. Target: đơn vị thực sự được scrape

Một target thường có các thành phần:

- Địa chỉ kết nối, chẳng hạn `10.20.0.15:9100`, được Prometheus biểu diễn nội bộ bằng nhãn `__address__`.
- Scheme `http` hoặc `https` và đường dẫn, mặc định là `/metrics`; nội bộ tương ứng `__scheme__` và `__metrics_path__`.
- Thời gian scrape (`scrape_interval`), giới hạn chờ (`scrape_timeout`), tùy chọn xác thực và TLS lấy từ cấu hình job/target.
- Bộ **target labels** dùng để phân loại dữ liệu, ví dụ `job`, `instance`, `cluster`, `namespace`, `service`.

Mỗi lần scrape, Prometheus yêu cầu endpoint, giải mã định dạng metrics, gắn nhãn đích và lưu các mẫu hợp lệ. Một lần scrape thành công nghĩa là đã kết nối, đọc và xử lý phản hồi theo điều kiện của Prometheus; **nó không bảo đảm ứng dụng có logic nghiệp vụ khỏe mạnh**.

Prometheus tự sinh những metric như:

| Metric | Dùng để hiểu điều gì? |
| --- | --- |
| `up{job="...",instance="..."}` | `1` khi lần scrape gần nhất thành công, `0` khi thất bại. |
| `scrape_duration_seconds` | Thời gian thực hiện lần scrape gần nhất. |
| `scrape_samples_scraped` | Số mẫu lấy được trước metric relabeling trong lần scrape gần nhất. |
| `scrape_samples_post_metric_relabeling` | Số mẫu còn lại sau metric relabeling. |

**Phân biệt hai tình huống quan trọng:**

1. **Target vẫn được discovery và đang được scrape, nhưng endpoint lỗi:** thường thấy `up=0`, kèm thông tin lỗi tại trang Targets.
2. **Target không còn trong tập active targets do SD hoặc relabeling loại bỏ:** Prometheus không tiếp tục scrape endpoint đó; series `up` tương ứng có thể trở thành *stale* rồi không còn xuất hiện trong instant query. Không nên mặc định rằng target biến mất sẽ có `up=0`.

Ví dụ một Pod bị xóa khỏi Kubernetes: target có thể biến mất khỏi danh sách active targets sau khi discovery cập nhật. Một cảnh báo chỉ viết `up == 0` sẽ không bao phủ đầy đủ trường hợp thiếu toàn bộ target dự kiến.

## 4. Job: nhóm chính sách thu thập và nhãn phân loại

`job_name` là định danh duy nhất cho một entry trong `scrape_configs` của một cấu hình Prometheus. Mỗi job thường định nghĩa cùng bộ quy tắc: chu kỳ scrape, đường dẫn metrics, xác thực, nguồn SD và relabeling. Trong cấu hình thông thường, Prometheus gắn nhãn `job` theo `job_name` lên target và các series thu được, trừ khi cấu hình nhãn/relabeling thay đổi hành vi đó.

Ví dụ nên dùng các job khác nhau khi:

- Exporter của node mở cổng `9100`, còn ứng dụng mở `/actuator/prometheus` ở cổng khác.
- Một nhóm target cần kết nối HTTPS và thông tin xác thực riêng.
- Nhóm khác cần `scrape_interval` ngắn hơn để phục vụ mục tiêu giám sát.
- Một cơ chế discovery hoặc bộ relabeling riêng có khả năng xác định target chính xác hơn.

Không nhất thiết tạo một job riêng cho **mỗi** Pod, node hoặc instance. Điều đó làm cấu hình khó quản lý và mất lợi ích từ discovery. Ngược lại, không nên gộp các target khác chính sách bảo mật hoặc scrape vào một job chỉ vì chúng thuộc cùng một hệ thống.

`job` là một nhãn dữ liệu hữu ích để lọc và tổng hợp:

```promql
up{job="node-exporter"}

count by (job) (up)

sum by (job) (up == bool 0)
```

Câu lệnh thứ ba đếm số target có lần scrape gần nhất thất bại trong mỗi job **còn tồn tại series `up`**. Nó không phát hiện một job bị mất hoàn toàn tất cả target. Kết quả `sum` là `0` khi các target còn được quan sát đều khỏe mạnh.

## 5. Instance: danh tính của target trên chuỗi thời gian

Trong trường hợp phổ biến, nếu không đặt nhãn `instance` ở bước relabeling, Prometheus tự gán `instance` bằng giá trị `__address__` **sau target relabeling**, ví dụ `"node-a.internal:9100"`.

Đây là **danh tính của endpoint được scrape**, không mặc định là danh tính bền vững của ứng dụng. Với Kubernetes, Pod IP và tên Pod có thể đổi khi Pod được thay thế; một ứng dụng logic như `checkout` vì vậy có nhiều instance theo thời gian.

Cần phân biệt hai lớp định danh:

| Lớp | Nhãn gợi ý | Dùng khi |
| --- | --- | --- |
| Định danh target cụ thể | `job`, `instance`, có thể thêm `pod`/`node` | Tìm instance đang lỗi, kiểm tra đường scrape, điều tra một replica |
| Định danh workload ổn định | `cluster`, `namespace`, `service`, `app` | Tính tỷ lệ lỗi/throughput của ứng dụng, dashboard tổng hợp và cảnh báo ở cấp dịch vụ |

Không nên tùy tiện đặt tất cả replica có cùng một giá trị `instance` nếu điều đó khiến các series mang nhãn giống hệt nhau giữa các target. Xung đột nhãn có thể gây dữ liệu trùng lặp hoặc khó quy trách nhiệm. Nếu cần địa chỉ dùng để scrape khác danh tính muốn truy vấn (ví dụ qua một proxy), phải thiết kế relabeling và nhãn nhận diện sao cho từng luồng mẫu vẫn phân biệt được.

Nhãn `job` và `instance` là **nhãn target theo quy ước của Prometheus**, nhưng không phải bất biến tuyệt đối: `relabel_configs` có thể thay đổi chúng; `honor_labels` ảnh hưởng cách giải quyết xung đột giữa nhãn target và nhãn từ exporter. Khi exporter tự phát ra `job` hoặc `instance`, hãy xem kỹ quy tắc xung đột nhãn để tránh dashboard truy vấn sai.

## 6. Từ discovery đến dữ liệu trong TSDB

```mermaid
flowchart TD
    A["Nguồn target: static, file, Kubernetes, cloud..."] --> B["Service discovery: target ứng viên và nhãn __meta_*"]
    B --> C["relabel_configs: keep/drop, đổi địa chỉ, thêm nhãn"]
    C --> D{"Target có được giữ lại?"}
    D -->|Không| E["Dropped target: không scrape"]
    D -->|Có| F["Active target: xác định URL và nhãn cuối"]
    F --> G["HTTP scrape định kỳ"]
    G --> H["Giải mã metrics, gắn nhãn target"]
    H --> I["metric_relabel_configs"]
    I --> J["TSDB: lưu các time series"]
    G --> K["up và các scrape metrics"]
    J --> L["PromQL, rules, Grafana"]
    K --> L
```

Các bước chính:

1. **Discovery** tìm target ứng viên. Tùy nguồn, mỗi ứng viên được đính kèm nhãn tạm như `__meta_kubernetes_namespace` hoặc thông tin nhãn từ file.
2. **Target relabeling** (`relabel_configs`) chạy **trước khi scrape**. Nó có thể giữ/loại target, đổi `__address__`, `__metrics_path__` hoặc ánh xạ metadata thành nhãn thông thường như `namespace`, `app`.
3. **Prometheus chốt active target** và chu kỳ scrape. Các nhãn nội bộ có tiền tố `__` không được giữ như nhãn metric thông thường sau bước target relabeling, ngoại trừ các nhãn đặc biệt được xử lý theo vai trò nội bộ.
4. **Scrape** truy cập endpoint, sinh `up` và các metric liên quan đến scrape, rồi xử lý các mẫu exporter cung cấp.
5. **Metric relabeling** (`metric_relabel_configs`) chạy **sau scrape, trước ingest** đối với các mẫu lấy từ endpoint. Nó có thể bỏ bớt metric hoặc chuẩn hóa nhãn metric, nhưng không quyết định target có được scrape hay không. Các series Prometheus tự tạo như `up` không chịu tác động của metric relabeling theo cách các mẫu exporter chịu tác động.
6. **TSDB** lưu chuỗi thời gian; PromQL, alerting/recording rules và Grafana sử dụng các chuỗi đã lưu.

Một điểm hay bị bỏ qua: metadata của discovery như `__meta_kubernetes_pod_name` chỉ phục vụ việc chọn và biến đổi target. Muốn tên Pod xuất hiện trên series để dùng trong PromQL, phải **sao chép nó sang nhãn thường**, chẳng hạn `pod`, qua `relabel_configs`.

## 7. Ví dụ 1: cấu hình tĩnh cho hai node exporter

Giả sử hai máy chạy node exporter trên cổng `9100`. Cấu hình Prometheus:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: node-exporter
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - node-a.internal:9100
          - node-b.internal:9100
        labels:
          env: production
          team: platform
```

Sau khi tải cấu hình, Prometheus có hai active targets:

| Target URL | Nhãn tiêu biểu |
| --- | --- |
| `http://node-a.internal:9100/metrics` | `job="node-exporter", instance="node-a.internal:9100", env="production", team="platform"` |
| `http://node-b.internal:9100/metrics` | `job="node-exporter", instance="node-b.internal:9100", env="production", team="platform"` |

Có thể kiểm tra:

```promql
up{job="node-exporter", env="production"}

scrape_duration_seconds{job="node-exporter"}

sum by (env, job) (up == bool 0)
```

Nếu một máy đang offline nhưng vẫn có trong cấu hình, target vẫn được Prometheus thử scrape, và `up` của target đó thường bằng `0`. Nếu chủ động xóa máy khỏi `targets`, series `up` của máy đó sẽ biến mất dần theo cơ chế staleness; không còn một mục tiêu phải scrape nữa.

**Giới hạn của `static_configs`:** khi thêm hoặc gỡ hàng trăm máy, danh sách trong cấu hình dễ lạc hậu. Khi danh sách endpoint thay đổi liên tục, cần cơ chế SD cập nhật tự động.

## 8. Ví dụ 2: file service discovery khi danh sách target được hệ thống khác quản lý

`file_sd_configs` cho phép Prometheus đọc danh sách target từ file JSON hoặc YAML. Công cụ triển khai hoặc hệ thống inventory có thể cập nhật file đó khi thay đổi máy chủ, giúp tách vòng đời target khỏi tệp cấu hình Prometheus chính.

Trích đoạn `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/checkout/*.json
        refresh_interval: 1m
```

Nội dung minh họa của `/etc/prometheus/targets/checkout/prod.json`:

```json
[
  {
    "targets": [
      "checkout-a.internal:8080",
      "checkout-b.internal:8080"
    ],
    "labels": {
      "service": "checkout",
      "env": "production",
      "team": "commerce"
    }
  }
]
```

Mỗi địa chỉ trong `targets` trở thành một target ứng viên. Các nhãn `service`, `env`, `team` được gắn vào các target thuộc nhóm tương ứng; `job` mặc định là `checkout` và `instance` mặc định là địa chỉ target.

Khi file thay đổi hợp lệ, Prometheus cập nhật danh sách target mà không cần sửa từng `static_configs`. `refresh_interval` là chu kỳ kiểm tra bổ sung; file SD còn có khả năng theo dõi thay đổi file. Việc file có nội dung đúng **không bảo đảm endpoint hoạt động**: SD và khả năng scrape là hai lớp cần quan sát riêng.

## 9. Ví dụ 3: Kubernetes discovery và target relabeling

Trong Kubernetes, Prometheus có thể dùng `kubernetes_sd_configs` để lấy danh sách ứng viên từ Kubernetes API. Ví dụ dưới đây dùng `role: pod` và quy ước: chỉ Pod có nhãn `observability_scrape: "true"`, với cổng container được **khai báo tên** `metrics`, mới được scrape.

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    scrape_interval: 30s
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      # Chỉ giữ các Pod được chọn theo nhãn.
      - action: keep
        source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        regex: "true"

      # Chỉ giữ target ứng với cổng container tên metrics.
      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: "metrics"

      # Đưa metadata tạm thành nhãn dùng được trong PromQL.
      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - action: replace
        source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

      - action: replace
        source_labels: [__meta_kubernetes_pod_label_app]
        regex: "(.+)"
        target_label: app
```

Giả sử một Pod thuộc namespace `commerce`, có nhãn `app=checkout` và `observability_scrape=true`, khai báo cổng `metrics` bằng `9090`, địa chỉ Pod IP là `10.42.4.20`. Target sau relabeling có thể là:

```text
URL:       http://10.42.4.20:9090/metrics
job:       kubernetes-pods
instance:  10.42.4.20:9090
namespace: commerce
pod:       checkout-7d8f9b6c5d-abc12
app:       checkout
```

Nếu Pod bị thay thế, discovery cập nhật target mới cùng `app=checkout` nhưng thường khác `pod`, `instance`. Vì vậy truy vấn ở cấp ứng dụng nên nhóm theo các nhãn ổn định:

```promql
sum by (namespace, app) (
  rate(http_requests_total{job="kubernetes-pods", app="checkout"}[5m])
)
```

Đây là truy vấn minh họa với giả định ứng dụng có xuất counter `http_requests_total`.

**Các điều kiện cần hiểu trước khi triển khai:**

- `role: pod` khám phá các target dựa trên Pod và cổng container được khai báo. Nếu Pod có nhiều cổng, phải lọc đúng cổng; nếu không, Prometheus có thể scrape cả những endpoint không xuất metrics. Ví dụ trên cố ý chỉ giữ cổng tên `metrics`.
- Prometheus cần quyền đọc danh sách và theo dõi tài nguyên Kubernetes phù hợp với role SD; cấp quyền bằng RBAC theo nguyên tắc tối thiểu.
- Đường dẫn mặc định là `/metrics` và scheme mặc định là `http`. Nếu ứng dụng xuất ở đường dẫn hoặc giao thức khác, phải cấu hình/relabel phù hợp và xử lý xác thực/TLS.
- `__meta_kubernetes_*` là metadata nội bộ; không nên biến **toàn bộ** metadata thành nhãn. Chỉ đưa các trường cần để lọc, truy vấn và chẩn đoán vào dữ liệu lưu trữ.
- Nếu dùng Prometheus Operator, tài nguyên `ServiceMonitor` và `PodMonitor` cung cấp cách khai báo mục tiêu ở mức cao hơn. Chúng thuộc hệ sinh thái Operator và cuối cùng vẫn dẫn đến cấu hình scrape/SD của Prometheus; không phải các trường trực tiếp của cấu hình Prometheus lõi.

## 10. Target relabeling khác metric relabeling ở điểm nào?

| Tiêu chí | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Thời điểm | Trước khi kết nối target | Sau khi nhận metrics từ exporter, trước khi lưu |
| Đối tượng xử lý | Target và nhãn discovery | Các mẫu metric được scrape |
| Tác dụng thường gặp | Chọn endpoint, đổi địa chỉ/path, thêm nhãn `namespace`/`app` | Bỏ metric ít giá trị, chuẩn hóa nhãn metric, giảm số series ingest |
| Có loại bỏ cả target không? | Có, với `action: drop` hoặc `keep` | Không |
| Có ngăn HTTP scrape không? | Có, nếu target bị loại | Không |
| Có phù hợp để xóa nhãn `__meta_*` khỏi metric không? | Không cần: nhãn nội bộ được xử lý khi tạo target | Không, vì nhãn discovery tạm không đi theo mẫu theo mặc định |

Ví dụ, cấu hình relabel:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: "production|commerce"
```

Nó giữ **target** thuộc các namespace khớp biểu thức chính quy. Trong khi đó:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_gc_.*"
```

Ví dụ này yêu cầu không ingest các mẫu exporter có tên metric bắt đầu `go_gc_`, dù Prometheus vẫn scrape endpoint. Việc loại metric cần đánh giá kỹ vì có thể làm mất tín hiệu chẩn đoán sự cố. Ngoài ra, hai nhóm rules có thể có cú pháp tương tự nhưng được thực thi ở hai giai đoạn khác nhau.

**Quy tắc nhận diện nhanh:** muốn thay đổi *endpoint nào được kết nối* thì dùng target relabeling; muốn thay đổi *mẫu nào được lưu* thì xem metric relabeling.

## 11. Kiểm tra hoạt động và tìm nguyên nhân sự cố

Bắt đầu từ trang **Status → Targets** của Prometheus. Tùy phiên bản giao diện, có thể xem active targets, dropped targets, nhãn sau relabeling, trạng thái scrape, thời điểm scrape gần nhất và lỗi. API `/api/v1/targets` cũng hỗ trợ kiểm tra bằng công cụ tự động.

| Triệu chứng | Kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Không thấy target kỳ vọng | Nguồn SD có trả ứng viên không? Bộ lọc `keep`/`drop` có loại nhầm không? | Xem discovered labels, RBAC/quyền truy cập, tên nhãn/annotation, biểu thức regex và cổng được khai báo |
| Target có mặt nhưng `up=0` | Lỗi scrape gần nhất là timeout, DNS, kết nối bị từ chối, 401/403 hay TLS? | Kiểm tra URL, network policy/firewall, endpoint `/metrics`, xác thực, certificate và timeout |
| `up=1` nhưng thiếu metric | Exporter thật sự có xuất metric đó không? Metric relabeling có loại nó không? | Kiểm tra nội dung endpoint, nhãn lọc PromQL, cấu hình exporter và `metric_relabel_configs` |
| Nhiều series trùng ý nghĩa | Có scrape cùng endpoint qua hai job hoặc hai đường SD? | Rà soát trùng target, nhãn phân biệt, bộ lọc cổng và quy tắc relabeling |
| Series tăng mạnh, truy vấn chậm | Có nhãn giá trị thay đổi liên tục hay nhiều Pod/target tạo mới? | Giảm nhãn không cần thiết, giới hạn đối tượng scrape, tổng hợp theo nhãn workload ổn định, theo dõi cardinality |

Các truy vấn kiểm tra:

```promql
# Target hiện đang có lần scrape gần nhất thất bại
up == 0

# Số target lỗi theo job; job không còn target có thể không xuất hiện
sum by (job) (up == bool 0)

# Thời gian scrape lớn nhất mỗi job
max by (job) (scrape_duration_seconds)

# Cảnh báo thiếu toàn bộ series up của job node-exporter
absent(up{job="node-exporter"})
```

`absent(up{job="node-exporter"})` chỉ giúp nhận biết **không còn bất kỳ series `up` nào khớp job đó**. Nó không phát hiện riêng từng node đã biến mất khi job vẫn có các node khác. Muốn cảnh báo một target bắt buộc phải tồn tại, cần so sánh với danh sách đối tượng kỳ vọng (inventory) hoặc tạo tín hiệu hiện diện độc lập; chỉ dựa vào `up==0` là chưa đủ.

### Một quy trình kiểm tra ngắn

1. Chạy `promtool check config /etc/prometheus/prometheus.yml` để phát hiện lỗi cú pháp và cấu hình trước khi áp dụng.
2. Áp dụng cấu hình qua cơ chế reload được phép trong môi trường (SIGHUP hoặc endpoint `/-/reload` khi đã bật `--web.enable-lifecycle`).
3. Xem trang Targets để xác nhận số lượng active/dropped, URL, nhãn `job`/`instance` và lỗi scrape.
4. Truy vấn `up`, `scrape_duration_seconds` và một metric thực tế của exporter; xác minh nhãn đúng kỳ vọng.
5. Tạo và xóa thử một instance trong môi trường thử nghiệm để kiểm tra discovery, thời gian cập nhật, sự thay đổi của `up` và hành vi cảnh báo.

## 12. Lựa chọn nhãn và ảnh hưởng đến TSDB, PromQL, alerting, Grafana

Mỗi tổ hợp **metric name + label set** định nghĩa một chuỗi thời gian. Khi target có thêm nhãn, các chuỗi của target cũng mang nhãn đó. Với workload có nhiều replica và các nhãn tăng nhanh theo thời gian, số series và tốc độ thay đổi series tăng theo, tạo áp lực lên bộ nhớ, TSDB và truy vấn.

Một số thực hành nên áp dụng:

- Dùng `job` theo loại công việc scrape; dùng `instance` để điều tra endpoint; thêm `cluster`, `namespace`, `service`/`app` để tổng hợp theo workload.
- Duy trì nhãn có số giá trị hữu hạn, có ý nghĩa vận hành; không đưa request ID, user ID, session ID hoặc timestamp vào nhãn metric. Với nhãn `pod` và địa chỉ Pod, chú ý số lượng giá trị thay đổi khi triển khai/restart.
- Để hiển thị tổng quan ở Grafana, truy vấn `sum by (cluster, namespace, service) (...)` khi nghiệp vụ yêu cầu; để chẩn đoán replica lỗi, giữ khả năng drill-down theo `instance`/`pod`.
- Với alerting, quyết định rõ cảnh báo **một target scrape lỗi**, **một service mất toàn bộ target**, hay **SLO nghiệp vụ suy giảm**. Ba mục tiêu này cần tín hiệu và logic khác nhau.
- Bảo vệ endpoint metrics và quyền SD bằng cấu hình mạng, TLS/xác thực khi cần. Tránh đưa token, mật khẩu, thông tin cá nhân hoặc giá trị nhạy cảm vào nhãn.

Một ví dụ alerting rule để báo target đã được discovery nhưng scrape liên tục thất bại:

```yaml
groups:
  - name: prometheus-targets
    rules:
      - alert: ScrapeTargetDown
        expr: up == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: 'Prometheus không scrape được {{ $labels.job }} / {{ $labels.instance }}'
```

Rule trên **không phát hiện target đã biến mất khỏi SD**, và khoảng `for: 5m` được đánh giá theo chu kỳ evaluation của Prometheus, chứ không dựa vào việc một HTTP request mất đúng 5 phút.

## 13. Bài tập áp dụng

Hệ thống có ứng dụng `payment` triển khai ba replica trên Kubernetes. Mỗi replica có một cổng tên `metrics`, dùng đường dẫn `/metrics` và có nhãn Kubernetes `observability_scrape=true`. Sau một lần rollout, một replica cũ bị xóa, hai replica cũ còn lại hoạt động và một replica mới được tạo.

1. Dự đoán điều gì xảy ra với target/`instance` của replica bị xóa và replica mới khi SD cập nhật.
2. Vì sao `up == 0` có thể không cảnh báo replica cũ đã biến mất?
3. Đề xuất nhãn nào nên dùng để vẽ request rate của toàn dịch vụ, nhãn nào để xem riêng một replica.
4. Nếu `up=0` cho replica mới, xác định ba kiểm tra đầu tiên tại Targets và endpoint.
5. Nếu hệ thống tình cờ scrape hai lần cùng một cổng metrics qua hai job, nêu rủi ro khi cộng metrics và cách kiểm tra nguồn trùng.

**Gợi ý trả lời:** (1) target cũ rời active targets, instance mới xuất hiện theo địa chỉ endpoint mới; (2) target bị loại khỏi lịch scrape không đồng nghĩa có mẫu `up=0`; (3) tổng hợp theo `namespace`/`app` hoặc `service`, điều tra theo `instance`/`pod`; (4) xem URL, lỗi HTTP/network/TLS và cổng/path; (5) cùng workload có thể bị tính hai lần nếu truy vấn gộp cả hai job, nên kiểm tra target URL, job và bộ lọc SD/relabeling.

## 14. Những điều cần ghi nhớ

- **Target** là endpoint Prometheus định kỳ scrape; **job** là cấu hình/chính sách chung cho nhóm target; **instance** là nhãn định danh endpoint của dữ liệu thu thập.
- **Service discovery** liên tục cung cấp target ứng viên, còn **target relabeling** quyết định ứng viên nào được giữ và những nhãn nào đi vào chuỗi thời gian.
- **Metric relabeling** xảy ra sau scrape, trước khi ingest; nó không thay thế bước lựa chọn target.
- **`up=0` mô tả scrape thất bại của target vẫn đang được quan sát**; target biến mất cần logic kiểm tra sự hiện diện phù hợp.
- Thiết kế `job`, `instance` và nhãn workload tốt giúp PromQL, Grafana, cảnh báo, TSDB và quản trị cardinality chính xác hơn.

### Tài liệu tham khảo

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) (các mục `scrape_config`, `relabel_config`, `file_sd_config` và `kubernetes_sd_config`).
- [Prometheus — Understanding metric types and data model](https://prometheus.io/docs/concepts/data_model/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
