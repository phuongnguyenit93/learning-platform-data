# Lọc đích theo môi trường, namespace hoặc nhãn dịch vụ trong Prometheus

## 1. Bài toán: khám phá nhiều target nhưng chỉ scrape đúng đối tượng

Một cụm Kubernetes có các namespace `commerce`, `payments`, `development` và `monitoring`. Trong đó có hàng trăm Pod, nhưng Prometheus phụ trách hệ thống production chỉ nên thu thập metrics từ các workload đã được bật monitoring, thuộc môi trường `production` và chạy các dịch vụ `checkout` hoặc `billing`.

Nếu để Prometheus scrape mọi target mà service discovery tìm thấy, các vấn đề có thể phát sinh:

- Thu thập nhầm môi trường development/staging, khiến dashboard production có số liệu không đúng phạm vi.
- Scrape Pod không có endpoint `/metrics`, gây nhiều target `DOWN` và lãng phí tài nguyên.
- Thu thập cả ứng dụng không thuộc quyền vận hành, làm tăng chi phí scrape và số series trong TSDB.
- Trùng target hoặc gộp nhầm metrics giữa các dịch vụ, khiến alerting rules và recording rules khó diễn giải.
- Chọn nhầm cổng HTTP nghiệp vụ thay vì cổng exporter metrics.
- Đưa quá nhiều metadata động từ Kubernetes thành nhãn metric, làm tăng cardinality.

**Service discovery (SD)** giúp Prometheus phát hiện target có thể scrape, nhưng **target relabeling** mới là lớp quan trọng để **giữ hoặc loại target** dựa trên metadata của môi trường, namespace, nhãn dịch vụ và cổng.

Bài học thuộc chương *Khám phá dịch vụ* trong module vận hành Prometheus. Trọng tâm là thiết kế các bộ lọc **trước khi scrape**, giải thích thứ tự áp dụng, đọc nhãn discovery, kiểm tra active/dropped targets và xây dựng quy tắc có thể vận hành an toàn.

### Sau bài học, bạn có thể

1. Phân biệt **discovered target**, **active target** và **dropped target**.
2. Xác định nhãn metadata của Kubernetes discovery và nhãn thông thường do `static_configs` hoặc `file_sd_configs` cung cấp.
3. Dùng `relabel_configs` với `action: keep` hoặc `action: drop` để lọc theo môi trường, namespace, nhãn ứng dụng và tên cổng.
4. Viết điều kiện logic **AND** bằng nhiều quy tắc và **OR** trong regex đúng chỗ.
5. Dùng `namespaces.names` để giới hạn phạm vi Kubernetes discovery và hiểu khác biệt với filtering bằng relabeling.
6. Giữ các nhãn cần thiết như `env`, `namespace` và `service` để truy vấn PromQL, nhưng tránh sao chép metadata không cần thiết.
7. Chẩn đoán target không xuất hiện, không scrape được, trùng target hoặc lọc sai.
8. Ước lượng tác động lên chi phí scrape, ingest, cardinality và chất lượng cảnh báo.

## 2. Vòng đời của một target và vị trí bộ lọc

```mermaid
flowchart TD
    A["scrape_configs: một job"] --> B["static_configs / file_sd_configs / kubernetes_sd_configs"]
    B --> C["Discovered targets: __address__, __meta_*, labels"]
    C --> D["relabel_configs theo thứ tự khai báo"]
    D --> E{"keep / drop?"}
    E -->|"Drop"| F["Dropped target: không scrape"]
    E -->|"Keep"| G["Nhãn target cuối: job, instance, namespace, env, service"]
    G --> H["HTTP scrape /metrics"]
    H --> I["Gộp nhãn target + nhãn exporter"]
    I --> J["metric_relabel_configs"]
    J --> K["TSDB → PromQL, Grafana, rules"]
```

Quy trình logic:

1. **Định nghĩa job:** Một entry trong `scrape_configs` đặt `job_name`, chu kỳ scrape, timeout và nguồn discovery.
2. **Khám phá target:** Static/file discovery hoặc Kubernetes SD trả về danh sách endpoint cùng thông tin mô tả.
3. **Target relabeling:** Prometheus áp dụng các quy tắc `relabel_configs` **theo đúng thứ tự**. Quy tắc `keep` giữ target khớp; `drop` loại target khớp.
4. **Hoàn thiện nhãn target:** Target còn lại nhận các nhãn dùng khi scrape. Nhãn nội bộ bắt đầu bằng `__` thường không trở thành nhãn metric sau bước relabeling, trừ các nhãn có ngữ nghĩa đặc biệt được xử lý nội bộ.
5. **Scrape và ingest:** Prometheus gọi endpoint còn active, đọc mẫu, áp dụng `metric_relabel_configs` rồi ghi TSDB.

**Một target đã bị loại ở bước 3 không bị HTTP scrape.** Đây là khác biệt lớn so với metric relabeling: metric relabeling không tiết kiệm chi phí network, response generation và parse của một target đã được scrape.

Các bộ lọc theo namespace, môi trường, nhãn dịch vụ thường thuộc **target relabeling** vì ta muốn chọn **endpoint nào** cần thu thập, không chỉ muốn loại một số mẫu sau thu thập.

## 3. Hiểu các nhóm nhãn được dùng để lọc

Một target có thể mang nhiều loại nhãn ở giai đoạn discovery.

| Nhóm nhãn | Ví dụ | Nguồn | Dùng như thế nào? |
| --- | --- | --- | --- |
| Nhãn target nội bộ | `__address__` | Discovery hoặc static target | Chứa địa chỉ kết nối ban đầu/cuối cùng để scrape |
| Kubernetes metadata | `__meta_kubernetes_namespace` | Kubernetes SD | Lọc/copy tại target relabeling |
| Kubernetes Pod label | `__meta_kubernetes_pod_label_environment` | Label `environment` của Pod | Lọc `production`/`staging` |
| Kubernetes Pod label | `__meta_kubernetes_pod_label_app` | Label `app` của Pod | Lọc dịch vụ như `checkout`/`billing` |
| Kubernetes port metadata | `__meta_kubernetes_pod_container_port_name` | Tên cổng container được phát hiện | Giữ riêng endpoint metrics |
| Nhãn bình thường | `env`, `service`, `team` | Static/file labels hoặc relabeling | Dùng trong PromQL sau scrape |
| Nhãn tự tạo từ job | `job` | `job_name`, có thể bị relabel | Phân biệt nhóm scrape |
| Nhãn tự tạo từ địa chỉ | `instance` | Thường lấy `__address__` cuối cùng nếu chưa đặt | Nhận diện target cụ thể |

### 3.1. Metadata __meta_* chỉ tồn tại trong giai đoạn target relabeling

Với Kubernetes discovery, Prometheus có thể nhận:

```text
__address__="10.42.1.23:9090"
__meta_kubernetes_namespace="commerce"
__meta_kubernetes_pod_name="checkout-7c86cd4c89-abc12"
__meta_kubernetes_pod_label_environment="production"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_observability_scrape="true"
__meta_kubernetes_pod_container_port_name="metrics"
```

Đây là **ví dụ metadata của một target đã được discovery**, không phải đoạn metric exporter xuất ở `/metrics`.

Các nhãn `__meta_*` được tạo để dùng trong target relabeling và sẽ bị loại khỏi bộ nhãn target sau xử lý nếu không được sao chép. Muốn truy vấn:

```promql
up{namespace="commerce",env="production",service="checkout"}
```

hãy tạo các nhãn `namespace`, `env`, `service` từ metadata bằng quy tắc `replace`. Không mong đợi `__meta_kubernetes_namespace` xuất hiện trực tiếp trong TSDB.

### 3.2. Môi trường không phải metadata Kubernetes mặc định

Kubernetes luôn biết namespace của một Pod, nhưng không mặc định biết nghiệp vụ của bạn gọi workload đó là `production` hay `staging`. “Môi trường” có thể được tổ chức bằng:

- Namespace riêng: `commerce-prod` và `commerce-staging`.
- Pod labels: `environment=production`.
- Namespace labels hoặc chính sách của hệ thống triển khai.
- Một nhãn được gắn trong file/static discovery bên ngoài Kubernetes.

**Phải xác định nguồn chân lý (source of truth).** Không nên tự suy `production` từ tên Pod hay một prefix không được quản lý chính thức. Nếu chọn lọc theo Pod label, Pod **phải thật sự có label đó**.

## 4. Cơ chế keep/drop và regex trong relabel_configs

Cấu trúc điển hình:

```yaml
relabel_configs:
  - source_labels: [environment]
    action: keep
    regex: production
```

Prometheus thực hiện:

1. Đọc giá trị các nhãn trong `source_labels`.
2. Nếu có nhiều nhãn, nối giá trị theo `separator`, mặc định `;`.
3. So khớp chuỗi kết quả với `regex` (cú pháp RE2).
4. Với `action: keep`, **chỉ giữ target khớp**; không khớp thì loại.
5. Với `action: drop`, **loại target khớp**; không khớp thì giữ.

Regex của relabeling được Prometheus **anchor hai đầu** theo mặc định. Vì vậy `regex: production` khớp đúng `production`, không tự khớp `production-canary` hoặc `preproduction`.

### 4.1. Lọc chính xác một giá trị

```yaml
- source_labels: [environment]
  action: keep
  regex: production
```

Chỉ giữ những target mà nhãn `environment` hiện có và có đúng giá trị `production`.

### 4.2. Lọc một trong nhiều giá trị (OR)

```yaml
- source_labels: [environment]
  action: keep
  regex: "(production|preproduction)"
```

Đây là **OR**: giữ target có environment là `production` **hoặc** `preproduction`.

### 4.3. Kết hợp nhiều điều kiện (AND)

```yaml
- source_labels: [environment]
  action: keep
  regex: production

- source_labels: [service]
  action: keep
  regex: checkout
```

Hai quy tắc áp dụng liên tiếp: chỉ những target **vừa production vừa checkout** mới sống sót sau cả hai. Một quy tắc `keep` không “khôi phục” target đã bị quy tắc trước loại bỏ.

### 4.4. Lọc cặp giá trị có quan hệ với nhau

Giả sử chỉ muốn:

- Namespace `commerce` với service `checkout`.
- Namespace `payments` với service `billing`.

Không muốn lấy `commerce/billing` hoặc `payments/checkout`. Có thể ghép hai giá trị rồi so khớp **cặp hợp lệ**:

```yaml
- source_labels: [namespace, service]
  separator: ";"
  action: keep
  regex: "(commerce;checkout|payments;billing)"
```

Nếu dùng hai quy tắc OR độc lập “namespace là commerce hoặc payments” và “service là checkout hoặc billing”, bạn sẽ giữ cả bốn tổ hợp. Đây là khác biệt giữa **OR bên trong từng chiều** và **điều kiện quan hệ giữa hai chiều**.

### 4.5. Lọc thiếu nhãn phải xử lý thế nào?

Nếu một source label không tồn tại, giá trị dùng khi ghép thường là chuỗi rỗng. Với `action: keep` và `regex: production`, target **không có nhãn** sẽ không khớp và bị loại. Đây thường là hành vi mong muốn khi chỉ cho phép scrape các workload được gắn nhãn rõ ràng.

Nếu dùng quy tắc `drop`:

```yaml
- source_labels: [environment]
  action: drop
  regex: staging
```

target không có nhãn `environment` sẽ **không bị loại**. Vì vậy, trong yêu cầu “chỉ scrape production”, `keep production` an toàn hơn việc chỉ `drop staging`, trừ khi đã có một cơ chế khác đảm bảo các nguồn đều được phân loại.

## 5. Ví dụ 1: lọc môi trường với static_configs

Đầu tiên hãy xét nguồn discovery tĩnh, không phụ thuộc Kubernetes.

```yaml
scrape_configs:
  - job_name: application-metrics
    scrape_interval: 30s
    static_configs:
      - targets:
          - "checkout-prod-01.internal:8080"
          - "checkout-prod-02.internal:8080"
        labels:
          environment: production
          service: checkout

      - targets:
          - "checkout-staging-01.internal:8080"
        labels:
          environment: staging
          service: checkout

      - targets:
          - "billing-prod-01.internal:8080"
        labels:
          environment: production
          service: billing

    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

      - source_labels: [service]
        action: keep
        regex: checkout
```

Kết quả của hai quy tắc liên tiếp:

| Target | environment | service | Kết quả |
| --- | --- | --- | --- |
| `checkout-prod-01.internal:8080` | production | checkout | Giữ |
| `checkout-prod-02.internal:8080` | production | checkout | Giữ |
| `checkout-staging-01.internal:8080` | staging | checkout | Loại bởi filter environment |
| `billing-prod-01.internal:8080` | production | billing | Loại bởi filter service |

Các target được giữ có thể có nhãn:

```text
job="application-metrics"
instance="checkout-prod-01.internal:8080"
environment="production"
service="checkout"
```

Vì `environment` và `service` là **nhãn thông thường** trong `static_configs.labels`, chúng đã có thể dùng để lọc và sẽ được lưu trong labelset của target nếu không bị quy tắc khác xóa/đổi.

### 5.1. Tránh tạo job mới cho từng instance

Nếu các instance dùng cùng chính sách scrape, không cần tạo `job_name` riêng cho từng máy. Một job chung với nhãn `service`, `environment` và `instance` phù hợp hơn để tổng hợp theo service và drill-down theo instance.

Nếu có nhu cầu scrape các môi trường bằng chu kỳ, auth hoặc endpoint khác nhau, tách job riêng cũng hợp lý; nhưng tên job và nhãn phải nhất quán với dashboard/rules.

## 6. Ví dụ 2: lọc môi trường và dịch vụ với file_sd_configs

`file_sd_configs` cho phép Prometheus đọc target groups từ các tệp JSON/YAML mà không phải sửa trực tiếp từng địa chỉ trong `prometheus.yml`. Thông tin nhãn của target group vẫn được dùng trong target relabeling.

Cấu hình scrape:

```yaml
scrape_configs:
  - job_name: file-discovered-apps
    file_sd_configs:
      - files:
          - "/etc/prometheus/targets/apps.json"
        refresh_interval: 1m

    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

      - source_labels: [service]
        action: keep
        regex: "(checkout|billing)"
```

Nội dung tệp `/etc/prometheus/targets/apps.json` **minh họa**:

```json
[
  {
    "targets": ["checkout-prod-01.internal:8080"],
    "labels": {
      "environment": "production",
      "service": "checkout",
      "team": "commerce"
    }
  },
  {
    "targets": ["checkout-dev-01.internal:8080"],
    "labels": {
      "environment": "development",
      "service": "checkout",
      "team": "commerce"
    }
  },
  {
    "targets": ["billing-prod-01.internal:8080"],
    "labels": {
      "environment": "production",
      "service": "billing",
      "team": "payments"
    }
  }
]
```

Hai target production thuộc checkout và billing được giữ; target development bị loại.

**Điểm cần nhớ:** file SD giúp thay đổi danh sách target động qua tệp, nhưng không tự biến nội dung file thành nguồn đáng tin. Quy trình sinh file cần kiểm soát nhãn, ngăn target trùng lặp, validate format và bảo vệ quyền ghi file. Prometheus theo dõi thay đổi của file SD và cập nhật target khi phát hiện thay đổi; `refresh_interval` là phần của cơ chế kiểm tra định kỳ, không phải `scrape_interval`.

### 6.1. Dùng nhãn nội bộ file_sd khi cần phân nguồn

File SD có thể cung cấp metadata về file nguồn cho target relabeling (ví dụ nhãn `__meta_filepath` theo tài liệu và phiên bản hỗ trợ). Tuy nhiên, nên dựa vào nhãn nghiệp vụ rõ nghĩa như `environment` và `service` do hệ thống sinh file quản lý, thay vì suy nghĩa môi trường từ đường dẫn hoặc tên file.

## 7. Ví dụ 3: lọc Kubernetes Pod theo namespace, environment và app

Giả sử một cluster có nhiều Pod. Một Prometheus chịu trách nhiệm scrape:

- Chỉ namespace `commerce` và `payments`.
- Chỉ Pod có label `environment=production`.
- Chỉ Pod có label `observability_scrape=true`.
- Chỉ các app `checkout` hoặc `billing`.
- Chỉ cổng container có tên `metrics`.
- Giữ lại các nhãn `namespace`, `env`, `service`, `pod` phục vụ truy vấn.

Đây là ví dụ cấu hình **Pod discovery**:

```yaml
scrape_configs:
  - job_name: kubernetes-app-pods
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics

    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - commerce
            - payments

    relabel_configs:
      # 1. Chỉ giữ target thuộc môi trường production.
      - source_labels: [__meta_kubernetes_pod_label_environment]
        action: keep
        regex: production

      # 2. Pod phải bật xuất metrics.
      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      # 3. Chỉ lấy các ứng dụng được cho phép.
      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: "(checkout|billing)"

      # 4. Chỉ chọn cổng metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      # 5. Sao chép metadata cần thiết thành nhãn thường.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_label_environment]
        target_label: env

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Cấu hình này cho phép Prometheus discovery thông qua Kubernetes API, sau đó lọc target trước scrape. Các nhãn nội bộ `__meta_*` tồn tại ở giai đoạn relabeling; nhãn cuối `env` và `service` có thể dùng trong PromQL.

**Điều kiện triển khai:** Pod phải thật sự mang các Kubernetes labels nêu trong ví dụ, có container port được đặt tên `metrics`, exporter phải nghe tại địa chỉ/cổng discovery và Prometheus phải có quyền đọc đối tượng Pod qua Kubernetes API. Nếu một trong các giả định không đúng, target có thể bị loại hoặc scrape thất bại.

### 7.1. Những Pod nào được giữ?

Giả sử Kubernetes SD phát hiện những target:

| Namespace | Pod label environment | Pod label app | observability_scrape | Port name | Kết quả |
| --- | --- | --- | --- | --- | --- |
| commerce | production | checkout | true | metrics | Giữ |
| commerce | staging | checkout | true | metrics | Loại bởi environment |
| commerce | production | catalog | true | metrics | Loại bởi app |
| payments | production | billing | true | metrics | Giữ |
| payments | production | billing | false | metrics | Loại bởi opt-in |
| payments | production | billing | true | http | Loại bởi port name |
| development | production | checkout | true | metrics | Không thuộc phạm vi namespace discovery |

Dòng cuối khác các dòng bị relabeling loại: vì đã giới hạn `namespaces.names`, Pod ở namespace `development` không thuộc tập được nguồn Kubernetes SD cung cấp cho job này. Trong các nguồn SD có cơ chế giới hạn phạm vi từ đầu, một đối tượng **không được discovery** sẽ không xuất hiện như một dropped target từ target relabeling.

### 7.2. Sau lọc, nhãn job và instance hình thành thế nào?

Giả sử một Pod được giữ có endpoint:

```text
10.42.1.23:9090
```

Target labelset có thể là:

```text
job="kubernetes-app-pods"
instance="10.42.1.23:9090"
namespace="commerce"
env="production"
service="checkout"
pod="checkout-7c86cd4c89-abc12"
```

`job` mặc định đến từ `job_name`. `instance` mặc định đến từ `__address__` sau target relabeling nếu chưa đặt riêng. Các nhãn `namespace`, `env`, `service`, `pod` được sao chép từ Kubernetes metadata.

**Lưu ý:** mỗi Pod có thể tạo nhiều target ứng viên theo các cổng/container được Kubernetes discovery mô tả. Quy tắc chọn port giúp tránh scrape nhầm HTTP app, admin port hoặc debug port không xuất metrics.

## 8. Namespace discovery và target relabeling khác nhau thế nào?

Có hai phương pháp thường gặp để giới hạn theo namespace.

### 8.1. Giới hạn ngay tại nguồn Kubernetes SD

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [commerce, payments]
```

Kubernetes SD chỉ tìm các đối tượng theo namespace được cấu hình. Điều này có thể giảm phạm vi cần discovery, đơn giản hóa quản trị và hỗ trợ phân quyền truy cập API nếu thiết kế RBAC tương ứng.

### 8.2. Discovery phạm vi rộng rồi keep theo namespace

```yaml
kubernetes_sd_configs:
  - role: pod

relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: "(commerce|payments)"
```

Cách này cho phép nguồn khám phá phạm vi rộng rồi loại target không khớp ở bước target relabeling. Nó hữu ích nếu cần quy tắc linh hoạt hoặc nhiều điều kiện phối hợp, nhưng thường đòi hỏi quyền và khối lượng discovery rộng hơn.

| Tiêu chí | Giới hạn `namespaces.names` | `keep` qua relabeling |
| --- | --- | --- |
| Thời điểm giới hạn | Ngay ở nguồn Kubernetes SD | Sau khi Kubernetes SD trả về target |
| Có thể giảm phạm vi watch/list? | Có, theo cấu hình và cơ chế discovery | Không giảm nhu cầu khám phá ban đầu của nguồn rộng |
| Có thể kết hợp label Pod? | Không phải cơ chế label-filter của Pod | Có, trong cùng `relabel_configs` |
| Target ngoài namespace xuất hiện ở dropped targets? | Thường không vì chưa được discovery | Có thể thấy là target bị drop, tùy giao diện/API |
| Quan hệ với RBAC | Phải có quyền cho namespace được đọc | RBAC vẫn quyết định Kubernetes API cho phép nhìn thấy gì |

**Không dùng relabeling như một biện pháp cấp quyền truy cập.** Relabeling chỉ quyết định có scrape endpoint hay không; nó không thu hẹp quyền Kubernetes API đang được cấp cho Prometheus.

## 9. Lọc theo nhãn của Kubernetes Service

Đến đây ta lọc theo label `app` trên **Pod**. Nhưng “nhãn dịch vụ” cũng có thể có nghĩa là label đặt trực tiếp trên đối tượng Kubernetes **Service**. Đây là hai loại metadata khác nhau.

Ví dụ Kubernetes Service có:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: commerce
  labels:
    monitoring: enabled
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9090
      targetPort: metrics
```

Một job với discovery role `service` có thể dùng metadata Service:

```yaml
scrape_configs:
  - job_name: kubernetes-service-ports
    kubernetes_sd_configs:
      - role: service

    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        action: keep
        regex: commerce

      - source_labels: [__meta_kubernetes_service_label_monitoring]
        action: keep
        regex: enabled

      - source_labels: [__meta_kubernetes_service_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_service_name]
        target_label: service

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
```

Ở đây `__meta_kubernetes_service_label_monitoring` và `__meta_kubernetes_service_name` thuộc metadata **Service**. Chúng không tự có khi bạn chọn Pod discovery nếu thông tin tương ứng không thuộc metadata Pod được role đó cung cấp.

### 9.1. Cẩn thận với Service VIP và metrics theo replica

Kubernetes `role: service` tạo target liên quan đến Service address/port. Nếu Service cân bằng tải giữa nhiều replica, mỗi lần scrape có thể đi đến **replica khác nhau**. Đối với counter có trạng thái riêng trên mỗi process, điều này có thể làm dữ liệu có vẻ bị reset hoặc biến động bất thường vì Prometheus tưởng đang quan sát cùng một target logic.

Khi cần đo đúng **từng replica**, thường chọn Pod discovery hoặc EndpointSlice/endpoint discovery với chính sách lọc và nhãn phù hợp. Khi mục tiêu là một endpoint metrics của Service thật sự cung cấp dữ liệu tổng hợp ổn định, scrape Service address có thể hợp lý.

**Nguyên tắc:** biết rõ target đại diện cho **một process/instance**, một endpoint aggregator hay một Service cân bằng tải trước khi quyết định cơ chế discovery. Đừng dùng các role thay thế cho nhau chỉ vì cả hai có trường `service` trong tên.

## 10. Kết hợp điều kiện phức tạp mà vẫn dễ đọc

Hãy xét bốn yêu cầu:

1. Môi trường phải là production.
2. Namespace được phép là commerce hoặc payments.
3. Dịch vụ phải là checkout hoặc billing.
4. Chỉ scrape khi nhãn opt-in `observability_scrape` bằng `true`.

Một bộ lọc rõ ràng:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_environment]
    action: keep
    regex: production

  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: "(commerce|payments)"

  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: "(checkout|billing)"

  - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
    action: keep
    regex: "true"
```

Các quy tắc riêng biệt phù hợp khi mỗi điều kiện có một ý nghĩa độc lập, dễ đọc và dễ chẩn đoán.

### 10.1. Không viết regex theo thói quen regex của công cụ khác

Relabeling của Prometheus sử dụng RE2 và khớp toàn chuỗi theo mặc định. Một số pattern có thể viết đơn giản hơn:

| Ý định | Regex gợi ý | Bình luận |
| --- | --- | --- |
| Chỉ production | `production` | Khớp đúng một giá trị |
| Production hoặc staging | `(production|staging)` | OR hai giá trị |
| Checkout hoặc billing | `(checkout|billing)` | OR hai dịch vụ |
| Bất kỳ giá trị không rỗng | `.+` | Chỉ khi thật sự muốn giữ mọi giá trị hiện có |
| Chứa chuỗi checkout | `.*checkout.*` | Chỉ dùng nếu yêu cầu thực sự là tìm chuỗi con |
| Namespace bắt đầu bằng prod- | `prod-.*` | Kiểm soát quy ước tên để tránh false positive |

Tránh các regex quá rộng như `.*` cho filter opt-in: nó có thể khớp cả giá trị rỗng, vô tình giữ target thiếu nhãn. Với yêu cầu “chỉ production”, nên whitelist cụ thể thay vì lọc gần đúng.

### 10.2. Nếu cần chọn từng cặp namespace–service

Giả sử production chỉ cho phép:

| Namespace | Service hợp lệ |
| --- | --- |
| commerce | checkout |
| payments | billing |

Quy tắc:

```yaml
- source_labels:
    - __meta_kubernetes_namespace
    - __meta_kubernetes_pod_label_app
  separator: ";"
  action: keep
  regex: "(commerce;checkout|payments;billing)"
```

Giá trị sau nối ví dụ `commerce;checkout` hoặc `payments;billing`. Không cần dùng hai regex OR độc lập nếu ý định là giới hạn **các cặp cụ thể**, không phải tích Descartes của hai danh mục.

### 10.3. Thứ tự filter và copy labels

Có thể đặt filter trước copy metadata để dễ đọc, sau đó chỉ những target được giữ mới có nhãn đầu ra cần thiết. Tuy nhiên, nếu một quy tắc sau đọc nhãn **được tạo bởi quy tắc trước**, thứ tự là bắt buộc.

Ví dụ:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_environment]
    target_label: env

  - source_labels: [env]
    action: keep
    regex: production
```

Nếu đảo hai quy tắc này, lúc `keep` chạy nhãn `env` chưa tồn tại (trừ khi một nguồn khác đã đặt nó), nên target có thể bị loại hết. Khi chọn đọc trực tiếp từ `__meta_*` trong filter, thứ tự đơn giản hơn và ít phụ thuộc hơn.

## 11. Nhãn nào nên giữ sau khi lọc?

Sau khi chọn đúng target, các nhãn cần thiết cho dashboard/alerts thường là:

| Nhãn đầu ra | Lấy từ đâu | Mục đích |
| --- | --- | --- |
| `job` | `job_name` hoặc relabeling | Xác định nhóm chính sách scrape |
| `instance` | `__address__` cuối hoặc định danh được chọn | Drill-down target cụ thể |
| `namespace` | `__meta_kubernetes_namespace` | Phân tích theo phạm vi Kubernetes |
| `env` | Pod label environment | Phân biệt production/staging khi cần |
| `service` | Pod label app hoặc Service metadata đúng role | Nhóm logical service |
| `pod` | `__meta_kubernetes_pod_name` | Điều tra từng replica |
| `team` (tùy nhu cầu) | Metadata được quản trị | Ownership dashboard/alert |

Ví dụ sao chép chọn lọc:

```yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace

- source_labels: [__meta_kubernetes_pod_label_environment]
  target_label: env

- source_labels: [__meta_kubernetes_pod_label_app]
  target_label: service

- source_labels: [__meta_kubernetes_pod_name]
  target_label: pod
```

Tránh tự động copy mọi Pod label hoặc annotation bằng một quy tắc quá rộng vì nhiều label chứa ID triển khai, build SHA, timestamp, mã cấu hình hoặc dữ liệu có cardinality cao. Chỉ giữ chiều mà người vận hành thực sự cần truy vấn và biết ai chịu trách nhiệm duy trì tập giá trị.

### 11.1. Phân biệt nhãn filter với nhãn lưu dữ liệu

Một nhãn metadata có thể **chỉ được dùng để quyết định giữ/loại target** mà không cần xuất hiện trên mọi series. Ví dụ `observability_scrape=true` là cờ opt-in; thường không cần sao chép thành nhãn `observability_scrape` trong TSDB vì tất cả target được giữ đều mang giá trị giống nhau.

Ngược lại, `namespace` và `service` có giá trị khi nhóm dữ liệu hoặc định tuyến alert, nên đáng để lưu.

### 11.2. Dùng labelmap khi nào?

`labelmap` có thể sao chép một nhóm nhãn discovery sang nhãn thông thường dựa trên regex tên nhãn. Tuy nhiên, một cấu hình sao chép toàn bộ `__meta_kubernetes_pod_label_.*` sẽ đưa nhiều metadata vào TSDB.

Trong môi trường production, thường an toàn hơn khi tạo từng nhãn cần thiết bằng `replace`, theo whitelist có chủ đích. Chỉ sử dụng `labelmap` sau khi rà soát tập Kubernetes labels có thể phát sinh và giới hạn cardinality.

## 12. Điểm khó trong Kubernetes discovery

Một cấu hình YAML hợp lệ chưa bảo đảm target xuất hiện. Cần kiểm tra cả nguồn metadata, role và quyền Kubernetes API.

### 12.1. Quyền Kubernetes API và RBAC

Kubernetes SD thường cần quyền `get`, `list` và `watch` đối với các đối tượng phù hợp role đang dùng (chẳng hạn pods, services hoặc endpointslices). Nếu tài khoản ServiceAccount của Prometheus không có quyền cần thiết, discovery có thể không trả target hoặc log báo lỗi.

Giới hạn namespace bằng `namespaces.names` không tự tạo quyền RBAC. Quyền truy cập phải được cấp bởi Role/ClusterRole và RoleBinding/ClusterRoleBinding theo mô hình tổ chức.

Thiết kế nên tuân theo **least privilege**: chỉ cấp quyền đọc tài nguyên, namespace và role mà Prometheus thực sự cần. Target relabeling **không phải** lớp bảo mật để hạn chế đọc Kubernetes API.

### 12.2. Pod label khác selector của Service

Kubernetes Service thường dùng `spec.selector` để chọn Pod theo labels, nhưng nhãn của đối tượng Service và nhãn Pod **không phải một bộ nhãn duy nhất**. Ví dụ Service có label `monitoring=enabled` không có nghĩa mọi Pod phía sau Service đều có Pod label `monitoring=enabled`.

Nếu job dùng `role: pod` và cần filter theo Pod label, hãy bảo đảm chính Pod được gắn nhãn đó. Nếu cần chọn dựa trên nhãn Service, hãy dùng một discovery role có metadata Service phù hợp hoặc thiết kế tầng discovery khác.

### 12.3. Tên label và nhãn __meta_ đã chuẩn hóa

Kubernetes label keys có thể chứa dấu chấm hoặc dấu gạch chéo, ví dụ `app.kubernetes.io/name`. Khi được Prometheus chuyển thành nhãn discovery, tên sẽ được **chuẩn hóa thành dạng dùng được trong tên nhãn Prometheus**.

Không nên đoán tên `__meta_*` phức tạp từ label key khi đang chẩn đoán. Hãy mở phần **Discovered Labels** của target trong giao diện Service Discovery hoặc dùng API targets để lấy tên thực tế của phiên bản đang chạy.

Bài thực hành dùng các label đơn giản `app`, `environment` và `observability_scrape` để người học quan sát rõ mối quan hệ.

### 12.4. Cổng metrics và số target trên mỗi Pod

Pod có thể khai báo nhiều container/cổng. Kubernetes Pod discovery có thể tạo target ứng viên theo các cổng container và metadata tương ứng. Bộ lọc:

```yaml
- source_labels: [__meta_kubernetes_pod_container_port_name]
  action: keep
  regex: metrics
```

giúp giữ những target có cổng container được đặt tên `metrics`.

Nếu ứng dụng không khai báo container port hoặc đặt tên cổng khác, target dự kiến có thể bị drop. Khi ấy cần sửa manifest/định nghĩa exporter hoặc thiết kế relabeling để tạo địa chỉ và cổng đúng; không nên xóa filter một cách mù quáng vì có thể scrape nhầm cổng khác.

### 12.5. Trạng thái Running không đồng nghĩa endpoint đã sẵn sàng

Có thể filter theo metadata pha của Pod trong một số use case, nhưng pha `Running` không đảm bảo endpoint `/metrics` thực sự trả HTTP 200. Nếu scrape fail, Prometheus vẫn ghi `up=0` cho active target. Cần phân biệt:

- **Target không được chọn**: không có lần scrape, thường không có `up` hiện hành cho target đó.
- **Target được chọn nhưng endpoint lỗi**: có target active và `up=0`.
- **Target được chọn, scrape tốt**: `up=1`, không đồng nghĩa toàn bộ nghiệp vụ khỏe mạnh.

Đừng dùng filter để “giấu” mọi target đang lỗi khỏi dashboards trừ khi đó là chính sách có chủ đích. Việc drop target chỉ vì đang lỗi có thể làm cảnh báo `up==0` im lặng thay vì phát hiện sự cố.

## 13. Kiểm tra active targets và dropped targets

Đây là bước bắt buộc khi thiết kế bộ lọc. Không chỉ nhìn vào một truy vấn PromQL rồi kết luận “không có lỗi”.

### 13.1. Kiểm tra cấu hình trước khi reload

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Nếu chưa cài `promtool` vào `PATH`, chạy binary theo đường dẫn thật, chẳng hạn `./promtool check config ./prometheus.yml`.

Kiểm tra cấu hình giúp phát hiện lỗi YAML và các quy tắc relabeling không hợp lệ. Nó **không chứng minh** Kubernetes API có quyền truy cập, metadata label có giá trị đúng hoặc endpoint được scrape thành công.

### 13.2. Kiểm tra từ giao diện Prometheus

Trong Prometheus UI, xem **Status → Targets** và **Service Discovery** (vị trí menu/tên mục có thể thay đổi theo phiên bản). Cần đối chiếu:

- **Discovered labels**: metadata trước khi target relabeling.
- **Target labels**: nhãn sau khi áp dụng relabeling cho target active.
- **Active targets**: target được giữ và Prometheus sẽ scrape.
- **Dropped targets**: target từng được discovery nhưng bị loại bởi relabeling; số lượng/chi tiết hiển thị có thể chịu giới hạn của cấu hình/phiên bản.
- **Last scrape / scrape error**: nguyên nhân thất bại của target đã active.

Nếu target không xuất hiện ở cả active và dropped, hãy kiểm tra nguồn discovery, namespace scope, RBAC, label selectors và các thông tin từ API Kubernetes. Có thể đối tượng chưa từng được Prometheus discovery.

### 13.3. Dùng HTTP API targets

Một ví dụ truy vấn API:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Tùy phiên bản và loại target, phản hồi cung cấp các trường như `activeTargets`, `droppedTargets`, `labels`, `discoveredLabels`, `scrapeUrl` và `lastError`.

Để xem riêng target active:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Để xem target bị loại:

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped'
```

Ví dụ những câu hỏi khi xem dữ liệu:

1. Target `commerce/checkout` có `__meta_kubernetes_pod_label_environment="production"` không?
2. Namespace discovery có chứa `commerce` không?
3. Pod có đúng label `observability_scrape=true` không?
4. Endpoint được discovery có cổng tên `metrics` không?
5. Rule `keep` nào có thể loại target này?
6. Target đã active thì `scrapeUrl` và `lastError` có phù hợp không?

**Lưu ý vận hành:** trong một hệ thống có nhiều dropped targets, Prometheus có thể giới hạn số đối tượng được giữ lại để hiển thị. Không nên dựa vào danh sách dropped hiển thị để kiểm kê chính xác mọi Pod trong cluster.

## 14. Xác minh kết quả bằng PromQL

Sau khi lọc target, PromQL giúp kiểm tra dữ liệu đã thực sự được scrape.

### 14.1. Xem trạng thái active targets theo service

```promql
up{job="kubernetes-app-pods"}
```

Giữ namespace, service và instance để điều tra:

```promql
up{
  job="kubernetes-app-pods",
  namespace="commerce",
  service="checkout"
}
```

Mỗi series `up` đang hiện hữu thường tương ứng một target được Prometheus theo dõi tại thời điểm truy vấn.

### 14.2. Đếm target theo namespace và service

```promql
count by (namespace, service) (
  up{job="kubernetes-app-pods"}
)
```

Biểu thức này đếm tất cả target có `up` đang tồn tại, **kể cả target đang DOWN (`up=0`)**. Nếu muốn đếm target scrape thành công:

```promql
count by (namespace, service) (
  up{job="kubernetes-app-pods"} == 1
)
```

Cần hiểu sự khác nhau giữa số target **được chọn** và số target **scrape thành công**.

### 14.3. Kiểm tra có lọt nhầm environment không

```promql
count by (env) (
  up{job="kubernetes-app-pods"}
)
```

Nếu bộ lọc production đúng và mọi target đều có nhãn `env` được sao chép, thông thường chỉ thấy `env="production"`. Nhưng truy vấn này chỉ nhìn thấy target **đã được giữ**; nó không chứng minh các target mà discovery không truy cập được đã được xử lý đúng.

Có thể làm kiểm tra chủ động:

```promql
count(
  up{
    job="kubernetes-app-pods",
    env!="production"
  }
)
```

Nếu trả giá trị dương, bộ nhãn target đang có target không khớp môi trường mong muốn (bao gồm trường hợp thiếu nhãn `env` theo semantics matcher). Khi kiểm chứng một bộ lọc, nên đối chiếu cấu hình và trạng thái target thay vì chỉ một con số.

### 14.4. Cảnh báo khi toàn bộ nhóm biến mất

```promql
absent(
  up{
    job="kubernetes-app-pods",
    namespace="commerce",
    service="checkout"
  }
)
```

Biểu thức trên có kết quả khi **không có bất kỳ** series `up` nào khớp nhóm đã nêu. Nhưng nếu kỳ vọng 5 replica mà chỉ còn 2, `absent()` không cảnh báo vì vẫn còn target. Khi cần bảo đảm số replica, hãy so sánh lượng target active với **nguồn inventory kỳ vọng** hoặc metric độc lập từ Kubernetes.

Và nhớ: khi target bị filter loại, nó **không tự sinh `up=0`**. Do đó, alert `up == 0` không đủ để phát hiện lọc nhầm hoặc mất toàn bộ nhóm target.

### 14.5. Tổng hợp metric nghiệp vụ sau lọc

Giả sử ứng dụng xuất `http_requests_total`:

```promql
sum by (namespace, service) (
  rate(http_requests_total{
    job="kubernetes-app-pods"
  }[5m])
)
```

Bộ nhãn namespace/service giúp tổng hợp throughput mà không phải biết IP hay tên Pod cụ thể. Đó là giá trị quan trọng của việc sao chép **đúng** nhãn metadata vào target sau khi lọc.

## 15. Hiệu năng và cardinality: filter giúp ở đâu?

Một hệ thống có 1.000 Pod nhưng chỉ 150 Pod thuộc production, bật monitoring và đúng app/cổng.

Nếu scrape toàn bộ 1.000 endpoint:

- Prometheus phải thực hiện nhiều HTTP requests hơn.
- Các exporter phải xây dựng và truyền nhiều mẫu hơn.
- TSDB phải xử lý dữ liệu của các môi trường không liên quan.
- Số series, chi phí query và remote write có thể tăng.

Nếu target relabeling chỉ giữ 150 endpoint, Prometheus **không scrape** 850 endpoint bị loại, nhờ đó giảm công việc HTTP và ingest của những endpoint ấy. Tuy nhiên, nếu Kubernetes SD vẫn discovery phạm vi rộng, Prometheus còn phải nhận và xử lý metadata trước bước lọc. Khi phù hợp, nên thu hẹp phạm vi namespace ở ngay nguồn SD.

### 15.1. Filter không thay thế thiết kế nhãn

Dù chỉ giữ 150 Pod, một metric chứa:

```text
http_requests_total{request_id="unique-for-every-request"}
```

vẫn có thể tạo số lượng series rất lớn vì `request_id` thay đổi theo request. Target filtering quyết định **đối tượng thu thập**; label cardinality trong từng endpoint vẫn là vấn đề riêng cần giải quyết bằng instrumentation và metric design.

### 15.2. Ước lượng thay đổi tải scrape

Nếu một target trả trung bình 500 sample/lần scrape và chu kỳ 30 giây:

```text
Trước filter:
  1000 target × 500 sample / 30s
  ≈ 16.667 sample/giây

Sau filter:
  150 target × 500 sample / 30s
  = 2.500 sample/giây
```

Đây là phép tính lý thuyết, giả định scrape thành công, số sample mỗi target tương đương và không tính các metric tự sinh khác. Mục tiêu là cho thấy giảm target có thể giảm tải **ingest**, không phải đưa ra cam kết mức tiết kiệm cố định cho mọi môi trường.

### 15.3. Không dùng drop để che lỗi exporter

Nếu Pod production có endpoint metrics bị lỗi, việc lọc nó ra khỏi discovery khiến query `up==0` không còn tín hiệu về lỗi đó. Filter nên mô tả **đối tượng nào thuộc phạm vi monitoring**, không mô tả “chỉ những endpoint đang khỏe mạnh”.

Điều tra lỗi scrape bằng Targets, logs và metric `up`; không biến các dấu hiệu lỗi tạm thời thành tiêu chí loại target mặc định.

## 16. Các lỗi cấu hình thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách điều tra và sửa |
| --- | --- | --- |
| Không có target active dù cluster có Pod | `keep` đọc metadata không tồn tại hoặc regex quá chặt | Xem discovered labels, so khớp đúng tên `__meta_*`/giá trị |
| Target ở staging vẫn được scrape | Chỉ `drop staging`, Pod khác thiếu nhãn môi trường | Dùng `keep production` (whitelist rõ ràng) |
| Có target đúng app nhưng sai namespace | Rule filter chỉ kiểm tra app | Thêm namespace filter hoặc `namespaces.names` |
| Bị lọc quá nhiều khi thêm hai quy tắc keep | Các quy tắc kết hợp bằng AND, không phải OR | Đặt OR trong regex cùng một chiều hoặc viết cặp hợp lệ |
| Chọn nhầm nhiều cổng của cùng Pod | Pod SD trả nhiều target ứng viên | Keep theo `__meta_kubernetes_pod_container_port_name=metrics` |
| Service label không khớp trong Pod SD | Nhãn nằm ở Kubernetes Service, không phải Pod | Dùng metadata đúng role hoặc gắn Pod label cần thiết |
| Đã copy nhãn nhưng `up{service="checkout"}` vẫn rỗng | Rule copy sau filter sai thứ tự, thiếu metadata, target chưa scrape | Xem relabel chain, labels cuối, Targets và `up` không có matcher |
| `up=1` nhưng counter có vẻ reset liên tục khi scrape Service | Service VIP cân bằng tải đến các replica khác nhau | Dùng Pod/EndpointSlice discovery theo instance, hoặc metrics aggregator đúng nghĩa |
| Không thấy target trong danh sách dropped | Đối tượng nằm ngoài namespace discovery, bị RBAC chặn hoặc UI giới hạn dropped targets | Kiểm tra nguồn SD/API Kubernetes và logs |
| CPU/ingest cao dù đã lọc production | Metrics vẫn có high cardinality hoặc scrape quá nhanh | Phân tích sample count, nhãn, scrape interval, TSDB head series |
| Alert `up==0` không báo thiếu service | Toàn bộ target đã bị loại khỏi discovery, không còn series up | Thêm giám sát sự hiện diện/số replica kỳ vọng |
| Sau khi thay nhãn từ `app` sang `service`, dashboard mất dữ liệu | Matcher dashboard/rules chưa cập nhật | Rà soát recording/alerting rules, Grafana và lịch sử series |

### 16.1. Quy trình kiểm tra từ trên xuống

Khi một target không xuất hiện:

1. **Kubernetes API:** Pod/Service có tồn tại và Prometheus có RBAC đọc nó không?
2. **Nguồn discovery:** Job dùng `role` nào? `namespaces.names` có bao gồm namespace mục tiêu?
3. **Metadata:** Đúng tên label `__meta_*` chưa? Có nhãn `environment`, `app`, `observability_scrape` và tên cổng phù hợp không?
4. **Relabeling:** Quy tắc `keep` nào đã loại target? Có nhầm logic AND/OR hoặc thứ tự quy tắc?
5. **Active target:** Nếu được giữ, `scrapeUrl` có đúng cổng/đường dẫn/TLS và có lỗi scrape không?
6. **TSDB:** `up` có series? Nhãn `namespace`, `env`, `service` có xuất hiện không?
7. **Dashboard/alert:** Truy vấn có matcher quá hẹp hoặc tên nhãn không còn đúng sau thay đổi?

Nếu `promtool check config` PASS nhưng target vẫn biến mất, đừng kết luận cấu hình lọc đã đúng: cú pháp hợp lệ không chứng minh metadata thực tế khớp filter.

## 17. Bài thực hành: chọn đúng Pod production, không bỏ sót dịch vụ

### 17.1. Bộ dữ liệu đầu vào giả lập

Giả sử Kubernetes discovery cung cấp bảy target ứng viên:

| Target | namespace | environment | app | observability_scrape | port |
| --- | --- | --- | --- | --- | --- |
| A | commerce | production | checkout | true | metrics |
| B | commerce | production | checkout | true | http |
| C | commerce | staging | checkout | true | metrics |
| D | payments | production | billing | true | metrics |
| E | payments | production | billing | false | metrics |
| F | commerce | production | search | true | metrics |
| G | development | production | checkout | true | metrics |

Yêu cầu:

- Chỉ `commerce` và `payments`.
- Chỉ `production`.
- Chỉ `checkout` hoặc `billing`.
- Chỉ target opt-in.
- Chỉ cổng `metrics`.

**Kết quả mong đợi:** A và D được giữ. B bị loại do port; C do environment; E do opt-in; F do app; G ngoài phạm vi namespace.

### 17.2. Viết cấu hình

Dùng cấu hình tham khảo:

```yaml
scrape_configs:
  - job_name: prod-business-apps
    scrape_interval: 30s
    scrape_timeout: 10s

    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [commerce, payments]

    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_environment]
        action: keep
        regex: production

      - source_labels: [__meta_kubernetes_pod_label_app]
        action: keep
        regex: "(checkout|billing)"

      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_label_environment]
        target_label: env

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service

      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Chạy `promtool check config`; xác minh RBAC và các labels thực tế trên Pod trước khi nạp. Sau reload, mở Service Discovery/Targets để xem A/D có active và các đối tượng bị relabeling loại ở trạng thái dropped theo khả năng hiển thị của hệ thống.

### 17.3. Thử nghiệm có kiểm soát

Thực hiện trên cluster thử nghiệm hoặc một namespace được phép thay đổi:

1. Đảm bảo một Pod có đủ nhãn và cổng `metrics`. Kiểm tra nó active và `up=1` sau scrape thành công.
2. Thay Pod label `environment` thành `staging` theo quy trình triển khai. Quan sát target không còn active trong job production.
3. Khôi phục label `environment=production` nhưng bỏ `observability_scrape`. Quan sát quy tắc whitelist loại target.
4. Đặt lại `observability_scrape=true` nhưng đổi `app` sang một giá trị ngoài whitelist. Kiểm tra target bị drop.
5. Kiểm tra truy vấn `count by (namespace, service)(up{job="prod-business-apps"})` và điều kiện thiếu service.
6. Khôi phục manifest/labels sau thử nghiệm và xác nhận số target active đúng với inventory.

Không dùng thử nghiệm đổi nhãn trên workload production đang phục vụ traffic thật nếu chưa có quy trình kiểm soát thay đổi.

### 17.4. Câu hỏi tự đánh giá

**Câu 1.** Một Pod có `environment=staging`, `app=checkout`. Hai quy tắc `keep production` và `keep checkout` có giữ nó không?

*Đáp án:* Không. Mỗi quy tắc keep phải khớp; logic là AND.

**Câu 2.** Dùng `drop staging` mà Pod không có nhãn environment, Pod đó được giữ hay loại?

*Đáp án:* Với duy nhất quy tắc drop này, Pod không có environment không khớp `staging` nên **được giữ**. Nếu chỉ muốn production, dùng whitelist `keep production`.

**Câu 3.** Khác biệt giữa `namespaces.names: [commerce]` và `keep` với `__meta_kubernetes_namespace=commerce` là gì?

*Đáp án:* Cách đầu giới hạn phạm vi ngay ở nguồn Kubernetes SD; cách sau loại target sau discovery. Phạm vi API/RBAC và khả năng quan sát dropped targets có thể khác nhau.

**Câu 4.** Tại sao dùng nhãn `__meta_kubernetes_service_label_monitoring` trong Pod discovery có thể làm rỗng toàn bộ kết quả?

*Đáp án:* Đó là metadata của Kubernetes Service, không chắc được cung cấp bởi role Pod. Source label vắng mặt tạo giá trị rỗng, không khớp whitelist.

**Câu 5.** Vì sao target bị lọc không làm `up=0`?

*Đáp án:* Target bị loại trước scrape; Prometheus không thực hiện HTTP scrape và không tạo một series `up` hiện hành phản ánh kết quả scrape của target ấy.

**Câu 6.** Khi muốn cảnh báo nếu service checkout kỳ vọng 4 replica nhưng chỉ có 2 target active, `absent(up{service="checkout"})` có đủ không?

*Đáp án:* Không. `absent` chỉ phát hiện khi không còn bất kỳ series khớp; cần so sánh số target kỳ vọng bằng nguồn inventory hoặc metric độc lập.

## 18. Những điểm cần ghi nhớ

- **Service discovery phát hiện target ứng viên; `relabel_configs` quyết định giữ/loại trước HTTP scrape.**
- `keep` chỉ giữ target khớp; `drop` loại target khớp. Nhiều `keep` liên tiếp tạo quan hệ **AND**; dùng regex `(a|b)` cho **OR** trong một điều kiện.
- Kubernetes namespace có thể giới hạn tại nguồn bằng `namespaces.names` hoặc tại relabeling qua `__meta_kubernetes_namespace`. Hai cách khác phạm vi discovery và RBAC, dù có thể cho cùng active targets.
- Pod label `environment`, `app` và `observability_scrape` trở thành các nhãn discovery như `__meta_kubernetes_pod_label_environment`, `__meta_kubernetes_pod_label_app` và `__meta_kubernetes_pod_label_observability_scrape`.
- **Pod labels khác Service labels**. Hãy chọn discovery role đúng với metadata cần dùng và với target mong muốn: Pod/endpoint theo replica hay Service VIP.
- Filter port `metrics` giúp tránh scrape nhầm cổng, nhưng chỉ hoạt động khi manifest khai báo đúng tên container port.
- Sao chép chọn lọc `namespace`, `env` và `service` sang nhãn thông thường để hỗ trợ PromQL, Grafana, recording/alerting rules. Tránh copy hàng loạt metadata gây high cardinality.
- Target bị drop **không tự có `up=0`**. Muốn kiểm tra thiếu workload kỳ vọng, cần xem discovery và/hoặc đối chiếu inventory, không chỉ alert `up==0`.
- Đọc **discovered labels**, **active/dropped targets**, `scrapeUrl`, `lastError` và truy vấn PromQL để xác minh filter. Cấu hình hợp lệ về cú pháp chưa đủ chứng minh chọn đúng target.

### Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `relabel_configs`, `file_sd_configs` và `kubernetes_sd_configs`.
- [Prometheus — Service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): các role và nhãn metadata Kubernetes.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `source_labels`, `regex`, `keep`, `drop`, `replace`.
- [Prometheus — HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): active/dropped targets và discovered labels.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ý nghĩa nhãn `job` và `instance`.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): lựa chọn labels có ý nghĩa và giới hạn cardinality.
