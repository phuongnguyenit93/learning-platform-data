# Phân biệt đích được khám phá, đích bị loại và đích đang được thu thập

## 1. Vì sao phải tách ba trạng thái của target?

Trong Prometheus, **service discovery** (SD, khám phá dịch vụ) tìm những endpoint *có khả năng* cung cấp metric. Tuy nhiên, không phải endpoint nào được tìm thấy cũng sẽ được scrape. Prometheus còn thực hiện **target relabeling** để chọn, bỏ, đổi địa chỉ và gắn nhãn trước khi đăng ký target vào lịch thu thập.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, việc phân biệt các giai đoạn này là nền tảng để vận hành scrape, discovery và relabeling, truy vấn PromQL, thiết kế recording/alerting rules, lưu dữ liệu TSDB và hiển thị trong Grafana. Nhiều sự cố có chung biểu hiện “không thấy metric”, nhưng cách khắc phục hoàn toàn khác nhau:

- Pod vẫn tồn tại trong Kubernetes, song không được phát hiện vì Prometheus dùng sai role, namespace hoặc quyền API.
- Pod được phát hiện, nhưng một quy tắc `keep`/`drop` đã **loại** target trước khi có lần scrape nào.
- Target đã **active**, song HTTP scrape thất bại do mạng, xác thực, URL, exporter hoặc timeout.
- Target đã scrape thành công (`up=1`), nhưng metric mong đợi không được exporter phát ra hoặc bị `metric_relabel_configs` loại trước khi ghi TSDB.

Mục tiêu bài học: diễn giải chính xác các trạng thái **discovered**, **dropped** và **active**, tìm nguyên nhân target biến mất khỏi đường scrape, sử dụng UI và HTTP API của Prometheus để kiểm tra, rồi thiết kế relabeling tránh vô tình loại nhầm workload.

## 2. Ba khái niệm chính

| Khái niệm | Giai đoạn | Prometheus có cố gắng scrape? | Thông tin thường có | Điều dễ nhầm |
| --- | --- | --- | --- | --- |
| **Discovered target** — đích được khám phá | Service discovery hoặc cấu hình tĩnh tạo danh sách ứng viên, **trước target relabeling** | **Chưa quyết định**; phải qua bước lọc | Địa chỉ, nhãn `job`, nhãn `__meta_*` nếu có, thông tin nguồn khám phá | “Được tìm thấy” không có nghĩa “sẽ được scrape” |
| **Dropped target** — đích bị loại | Bị loại trong quá trình xử lý target relabeling (`keep`, `drop`, ...) hoặc kiểm tra target tương ứng | **Không**, khi đã bị loại | Nhãn khám phá; có thể xem qua UI/API nếu dữ liệu dropped target được giữ lại | Không phải target `DOWN` hay `up=0` |
| **Active target** — đích còn lại để scrape | Đã vượt qua target relabeling và nằm trong tập target scraper quản lý | **Có kế hoạch/cố gắng scrape**, trừ lỗi hay giới hạn đặc biệt | URL cuối cùng, nhãn sau relabeling, health, lần scrape, lỗi gần nhất | “Active” **không đồng nghĩa** “UP” hoặc HTTP thành công |

**Quan hệ quan trọng:** *discovered* là trạng thái của ứng viên **trước** bước chọn lọc; *active* và *dropped* là hai kết quả chính sau bước đó. Một target có thể từng được khám phá rồi trở thành active; target khác có thể được khám phá rồi bị loại. “Discovered” không phải trạng thái sức khỏe mạng của endpoint.

```mermaid
flowchart TD
    SD[static_configs / file SD / Kubernetes SD / ...] --> D[Discovered targets<br/>Ứng viên + nhãn gốc]
    D --> R{Target relabeling<br/>relabel_configs}
    R -->|keep| A[Active targets<br/>Có URL và nhãn sau relabel]
    R -->|drop| X[Dropped targets<br/>Không lên lịch HTTP scrape]
    A --> S{Lần scrape gần nhất}
    S -->|Thành công| U[UP: up = 1]
    S -->|Thất bại| N[DOWN: up = 0]
    S -->|Chưa có kết quả| I[Unknown / chờ lần scrape đầu]
    U --> TS[Metric được ingest vào TSDB]
```

Đây là sơ đồ logic, không phải bảo đảm mọi target đều giữ nguyên trong UI mãi mãi. Service discovery có thể thay đổi danh sách khi Pod được tạo/xóa, nhãn đổi hoặc job được cấu hình lại. Những target không còn được nguồn SD trả về cũng không nhất thiết xuất hiện trong danh sách *dropped*.

## 3. Bước 1 — Discovery tạo tập ứng viên

Prometheus hỗ trợ nhiều nguồn khám phá:

| Nguồn | Cách hình thành target | Dữ liệu nhãn ban đầu |
| --- | --- | --- |
| `static_configs` | Danh sách host:port và nhãn do người vận hành cấu hình | `__address__`, `job`, nhãn khai báo tĩnh |
| `file_sd_configs` | Đọc các nhóm target từ file được cập nhật bên ngoài | Địa chỉ và nhãn trong nhóm target của file |
| `kubernetes_sd_configs` | Theo dõi API Kubernetes với một role như `pod`, `endpointslice`, `service` | Nhiều nhãn nội bộ `__meta_kubernetes_*` phản ánh tài nguyên và metadata |
| Cloud SD, ví dụ EC2 | Khám phá máy/instance qua API của nền tảng | Nhãn metadata do SD tương ứng cung cấp |

Với Kubernetes, lựa chọn **role** quyết định đối tượng khám phá. Ví dụ role `service` tìm endpoint theo service/port, trong khi role `pod` tìm Pod/port và role `endpointslice` tìm các endpoint trong EndpointSlice. Không nên suy ra rằng mọi role đều tự trả về từng ứng dụng đang hoạt động theo cùng một cách; cần kiểm tra role, nhãn và cấu hình relabel cụ thể.

### 3.1. Nhãn nội bộ trước khi lọc

Một target Kubernetes sau discovery có thể mang các nhãn minh họa:

```text
__address__="10.244.2.15:9090"
__scheme__="http"
__metrics_path__="/metrics"
job="checkout-pods"
__meta_kubernetes_namespace="shop"
__meta_kubernetes_pod_name="checkout-7dc9f9c5c9-2x6jf"
__meta_kubernetes_pod_annotation_prometheus_io_scrape="true"
__meta_kubernetes_pod_container_port_name="metrics"
```

Các nhãn bắt đầu bằng `__meta_*` do service discovery cung cấp để **ra quyết định lọc hoặc chuyển thành nhãn thông thường**. Phần lớn nhãn nội bộ bắt đầu bằng `__` bị loại khỏi tập nhãn cuối cùng sau target relabeling; chúng không tự nhiên trở thành các chiều truy vấn PromQL trong TSDB.

Ví dụ nếu muốn truy vấn `up` theo Pod, cần chuyển nhãn nội bộ thành nhãn bình thường:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
    action: replace
```

Sau bước đó, `pod` có thể xuất hiện trên các series của target còn được scrape. Việc chuyển nhãn chỉ hữu ích khi đúng nguồn discovery thực sự có nhãn `__meta_kubernetes_pod_name`.

## 4. Bước 2 — Target relabeling quyết định giữ hay loại

Trong `scrape_configs`, **`relabel_configs` chạy trước HTTP scrape**. Các quy tắc chạy theo thứ tự từ trên xuống. Chúng có thể:

- `keep`: giữ target nếu giá trị nguồn khớp regex; **loại** nếu không khớp.
- `drop`: **loại** target nếu giá trị nguồn khớp regex; giữ nếu không khớp.
- `replace`: tạo hoặc đổi nhãn/địa chỉ dựa trên biểu thức chính quy.
- `labeldrop`, `labelkeep`, `labelmap`: chỉnh tập tên nhãn; cần lưu ý không vô tình tạo target có nhãn không phân biệt được.

Target đã bị loại không được đăng ký để scrape và không gửi request tới `/metrics`. Nó cũng không có metric `up=0` mới chỉ vì bị loại. Việc loại target qua relabeling khác với việc một target active có scrape thất bại.

### 4.1. Ví dụ hoàn chỉnh với `static_configs`

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1:8080', 'api-2:8080']
        labels:
          environment: production
          monitor: 'true'
      - targets: ['api-3:8080']
        labels:
          environment: production
          monitor: 'false'
      - targets: ['api-4:8080']
        labels:
          environment: development
          monitor: 'true'

    relabel_configs:
      - source_labels: [monitor]
        regex: 'true'
        action: keep
      - source_labels: [environment]
        regex: production
        action: keep
```

Giả sử mạng tới `api-2:8080` đang lỗi, còn `api-1` hoạt động:

| Target | `monitor` | `environment` | Qua rule 1? | Qua rule 2? | Kết quả |
| --- | --- | --- | --- | --- | --- |
| `api-1:8080` | `true` | `production` | Có | Có | **Active, UP** nếu scrape thành công |
| `api-2:8080` | `true` | `production` | Có | Có | **Active, DOWN** nếu scrape thất bại |
| `api-3:8080` | `false` | `production` | **Không** | Không chạy tiếp | **Dropped** |
| `api-4:8080` | `true` | `development` | Có | **Không** | **Dropped** |

Trong ví dụ này, discovery tìm thấy **4 target**, relabeling giữ **2 active** và loại **2 dropped**. Chỉ hai target active nằm trong lịch scrape. Trạng thái UP/DOWN của hai target active chỉ được xác định qua kết quả thu thập, không qua regex của relabeling.

**Cẩn thận với giá trị nhãn vắng mặt:** nếu `source_labels` thiếu, giá trị dùng để so khớp thường là chuỗi rỗng. Do đó regex `true` trong `keep` sẽ loại cả target không có nhãn `monitor`. Một quy tắc `keep` tưởng chỉ lọc “nhãn không đúng” có thể vô tình loại toàn bộ một nhóm workload khi nhãn không được gắn như dự kiến.

### 4.2. `keep` và `drop` dễ bị hiểu đảo nghĩa

Ví dụ:

```yaml
relabel_configs:
  - source_labels: [environment]
    regex: production
    action: keep
```

Quy tắc trên **chỉ giữ** những target có `environment=production`, loại tất cả target còn lại. Trong khi:

```yaml
relabel_configs:
  - source_labels: [environment]
    regex: production
    action: drop
```

Quy tắc thứ hai **loại production** và giữ các giá trị khác. Nếu mục tiêu là “chỉ scrape môi trường production”, dùng `action: keep` với regex đúng; việc nhầm `drop` có thể khiến hệ thống giám sát toàn bộ môi trường sai.

### 4.3. Thay đổi địa chỉ không nhất thiết là loại target

Một `replace` có thể cập nhật `__address__`, `__scheme__` hoặc `__metrics_path__` để chỉ định nơi scrape thực tế. Target vẫn là **active** sau relabeling nhưng có thể gửi HTTP tới một URL khác với địa chỉ ứng viên lúc được khám phá. Vì vậy khi debug, cần so sánh **nhãn khám phá ban đầu** với **scrape URL cuối cùng**; đừng chỉ đối chiếu tên Pod và suy luận endpoint chính xác.

## 5. Bước 3 — Active target được lập lịch scrape và có health riêng

Một target active là target còn lại sau relabeling và được Prometheus quản lý trong scrape pool của job. Nó có thể mang một trong các trạng thái sức khỏe trong API/UI, thường gồm:

| Health | Ý nghĩa thường gặp | `up` trong PromQL | Hướng điều tra |
| --- | --- | --- | --- |
| **UP** | Lần scrape gần nhất thành công | `up=1` | Kiểm tra metric nghiệp vụ nếu có lỗi ứng dụng |
| **DOWN** | Lần scrape gần nhất thất bại | `up=0` khi series đã được ghi | DNS, port, TLS, auth, HTTP, timeout, định dạng exposition, giới hạn ingest |
| **UNKNOWN** | Chưa có kết quả scrape để xác định sức khỏe | Có thể chưa có series `up` | Kiểm tra thời điểm target mới được đăng ký và lịch scrape |

Một target active nhưng DOWN **vẫn là active**; không chuyển sang dropped chỉ vì HTTP lỗi. Trạng thái `up=1` cũng không nói ứng dụng nghiệp vụ khỏe mạnh hoàn toàn: endpoint `/metrics` có thể trả 200 khi API chính đang lỗi 500.

**Ví dụ kết quả PromQL** sau vài chu kỳ cho cấu hình ở phần 4:

```text
up{job="api",instance="api-1:8080",environment="production",monitor="true"} 1
up{job="api",instance="api-2:8080",environment="production",monitor="true"} 0
```

Bạn sẽ **không** thấy mẫu `up` mới được tạo cho `api-3` hoặc `api-4` bởi job này, vì chúng đã bị loại trước scrape. Nếu trước đây hai target ấy từng active, dữ liệu cũ có thể vẫn tồn tại trong TSDB theo retention, nhưng không nên coi dữ liệu lịch sử là tín hiệu đang được thu thập.

### 5.1. `target_limit` là trường hợp đặc biệt

Một job có thể đặt `target_limit` để kiểm soát số target sau relabeling. Nếu vượt giới hạn, Prometheus có thể đánh dấu các target thất bại **mà không thực sự scrape** (hành vi được tài liệu mô tả là có tính thử nghiệm và có thể thay đổi theo phiên bản). Vì vậy ngay cả “active” cũng nên hiểu là “được quản lý như target cần scrape”, thay vì cam kết HTTP GET luôn đã được gửi.

## 6. Bị loại khỏi discovery khác với bị relabeling loại

Có ba tình huống cần phân biệt rõ:

1. **Nguồn SD không trả về target:** chẳng hạn Pod đã bị xóa, namespace không nằm trong phạm vi khám phá, Prometheus thiếu quyền đọc API hoặc role discovery không phù hợp. Khi đó target **không vào tập discovered** hiện tại và không có cơ sở để xuất hiện trong danh sách dropped của lần discovery đó.
2. **Nguồn SD trả target nhưng relabeling loại:** target **được khám phá rồi dropped**, vì `keep` không khớp hoặc `drop` khớp. Có thể xem dấu vết nhãn đầu vào trong danh sách dropped nếu Prometheus còn giữ thông tin.
3. **Nguồn SD trả target, relabeling giữ nhưng scrape lỗi:** target **active và DOWN**; phải điều tra đường HTTP hoặc nội dung response, không phải xem lại regex giữ/loại như nguyên nhân chính.

Ví dụ trong Kubernetes: nếu Pod bị xóa hoàn toàn, không nên mong nó tồn tại vĩnh viễn trong danh sách dropped. Dropped được hiểu là **kết quả lọc của một ứng viên hiện có**, không phải kho lưu lịch sử mọi workload từng tồn tại.

### 6.1. Target đã biến mất thì dữ liệu TSDB ra sao?

Khi một target không còn được scrape (mất khỏi SD, bị relabeling loại hoặc được gỡ khỏi cấu hình), Prometheus có thể ghi *staleness markers* cho các series liên quan, với thời điểm và hành vi chịu ảnh hưởng của hoàn cảnh vòng đời target/restart. Instant query sau đó thường không tiếp tục coi giá trị cũ là hiện tại. Range query vẫn có thể thấy dữ liệu lịch sử trong thời gian retention.

Không có mẫu `up=0` mới cho một target đã bị gỡ khỏi scrape pool **không có nghĩa** target ấy hoạt động tốt. Ngược lại, `up=0` biểu thị một target còn đang được quản lý nhưng lần scrape gần nhất thất bại. Đây là lý do một dashboard chỉ tính `sum(up)` không đủ để chứng minh hệ thống đang giám sát đúng **số replica mong muốn**.

## 7. Dùng giao diện Prometheus để xác định target nằm ở đâu

Trong giao diện Prometheus, hai trang đặc biệt hữu ích:

**Status → Service Discovery:** xem các target/nhãn do nguồn discovery cung cấp và việc chúng được giữ hay bị loại trong quá trình relabeling. Tên mục và cách hiển thị có thể thay đổi giữa các phiên bản Prometheus; khi giao diện không cung cấp đủ thông tin, dùng HTTP API.

**Status → Targets:** xem các target **active**, URL scrape cuối cùng, nhãn sau relabeling, trạng thái sức khỏe, thời điểm scrape gần nhất, thời lượng và lỗi tương ứng. Đây là nơi đầu tiên để giải thích vì sao `up=0` hoặc endpoint scrape khác với kỳ vọng.

Quy trình kiểm tra:

1. Tìm đúng `job_name` và nguồn SD của job trong cấu hình đang được nạp.
2. Xem số **discovered** và nhãn gốc. Nếu không có ứng viên, kiểm tra nguồn SD hoặc quyền truy cập API trước.
3. Xem target có ở phần **dropped** hay không. Nếu có, kiểm tra từng quy tắc `relabel_configs` theo thứ tự, đặc biệt `keep`/`drop` và giá trị nhãn thiếu.
4. Nếu ở phần **active**, xem nhãn cuối cùng và URL scrape có đúng Pod:port/path/scheme không.
5. Xem health/lastError; nếu DOWN, kiểm tra đường HTTP, exporter và giới hạn scrape.
6. Nếu UP nhưng thiếu metric, kiểm tra exposition của exporter, bộ lọc `metric_relabel_configs` và truy vấn PromQL.

## 8. Dùng HTTP API để đối chiếu active và dropped

Prometheus cung cấp endpoint:

```http
GET /api/v1/targets
```

API trả cả `activeTargets` và `droppedTargets` theo mặc định. Có thể lọc bằng tham số `state`:

```bash
# Xem cả active và dropped
curl -s 'http://localhost:9090/api/v1/targets'

# Chỉ active
curl -s 'http://localhost:9090/api/v1/targets?state=active'

# Chỉ dropped
curl -s 'http://localhost:9090/api/v1/targets?state=dropped'
```

Kết quả rút gọn sau là **ví dụ minh họa** được đơn giản hóa để dễ đọc:

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "api-1:8080",
          "job": "api",
          "monitor": "true",
          "environment": "production"
        },
        "labels": {
          "job": "api",
          "instance": "api-1:8080",
          "monitor": "true",
          "environment": "production"
        },
        "scrapeUrl": "http://api-1:8080/metrics",
        "health": "up",
        "lastError": ""
      },
      {
        "discoveredLabels": {
          "__address__": "api-2:8080",
          "job": "api",
          "monitor": "true",
          "environment": "production"
        },
        "labels": {
          "job": "api",
          "instance": "api-2:8080",
          "monitor": "true",
          "environment": "production"
        },
        "scrapeUrl": "http://api-2:8080/metrics",
        "health": "down",
        "lastError": "connection refused"
      }
    ],
    "droppedTargets": [
      {
        "discoveredLabels": {
          "__address__": "api-3:8080",
          "job": "api",
          "monitor": "false",
          "environment": "production"
        },
        "scrapePool": "api"
      }
    ]
  }
}
```

`activeTargets` còn có thể cung cấp các trường như `scrapePool`, `lastScrape`, `lastScrapeDuration`, `scrapeInterval` và `scrapeTimeout`. `discoveredLabels` là nhãn **trước** relabeling; `labels` là nhãn **sau** relabeling. `scrapeUrl` cho biết URL thực tế Prometheus dùng để thu thập. `lastError` hữu ích với target DOWN; chỉ một chuỗi lỗi mẫu trong bài không nhất thiết trùng nguyên văn thông báo của phiên bản đang dùng.

Nếu đã có `jq`, có thể đọc nhanh:

```bash
curl -s 'http://localhost:9090/api/v1/targets?state=active' \
  | jq -r '.data.activeTargets[] | [.labels.job, .labels.instance, .health, .scrapeUrl, .lastError] | @tsv'
```

**Lưu ý về dropped target:** danh sách được trả lại có thể bị giới hạn bởi tùy chọn `keep_dropped_targets` của job, nếu cấu hình giới hạn. Giá trị `0` của tùy chọn này có nghĩa **không áp đặt giới hạn**, chứ không phải “không giữ target nào”. Vì vậy không nên lấy số phần tử trong `droppedTargets` làm số liệu audit tuyệt đối nếu đã bật giới hạn giữ lại, hoặc nguồn SD đã ngừng trả một số target.

Khi có nhiều ứng viên và muốn hạn chế bộ nhớ dùng để lưu metadata của target bị loại:

```yaml
scrape_configs:
  - job_name: api
    keep_dropped_targets: 100
    static_configs:
      - targets: ['api-1:8080']
```

Giới hạn này chỉ phục vụ việc **giữ thông tin dropped target trong bộ nhớ**; nó không làm một target đã bị relabeling loại trở thành active và không phải cơ chế giới hạn số mẫu trong TSDB. Với hệ thống lớn, cân đối giữa khả năng debug và sử dụng bộ nhớ.

## 9. Ví dụ Kubernetes: target được phát hiện nhưng bị rule loại

Giả sử một namespace `shop` có nhiều Pod: một số xuất metric qua cổng tên `metrics`, một số chỉ có cổng `http`, và một số không được phép scrape. Có thể dùng Kubernetes Pod discovery cùng target relabeling:

```yaml
scrape_configs:
  - job_name: shop-pods
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [shop]

    relabel_configs:
      # Chỉ lấy Pod được phép scrape.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: 'true'

      # Chỉ lấy container port có tên metrics.
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      # Chỉ lấy Pod ở pha Running.
      - source_labels: [__meta_kubernetes_pod_phase]
        action: keep
        regex: Running

      # Giữ metadata để tra cứu theo namespace và Pod.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Kết quả minh họa:

| Pod/port được discovery tạo | Annotation scrape | Tên port | Pod phase | Kết quả |
| --- | --- | --- | --- | --- |
| `checkout-a:metrics` | `true` | `metrics` | `Running` | **Active**; UP/DOWN phụ thuộc scrape |
| `checkout-b:http` | `true` | `http` | `Running` | **Dropped** do sai tên port |
| `checkout-c:metrics` | Thiếu | `metrics` | `Running` | **Dropped** do không khớp `true` |
| `checkout-d:metrics` | `true` | `metrics` | `Pending` | **Dropped** do không khớp `Running` |

Lưu ý ví dụ trên chỉ mô tả các ứng viên **nếu nguồn discovery tạo ra đúng target/port tương ứng**. Việc một Pod/port chưa được discovery sinh ra là tình huống trước relabeling. Đồng thời, `Running` không đồng nghĩa Pod đã `Ready` hoặc endpoint metric hoạt động. Có thể lọc `__meta_kubernetes_pod_ready` nếu chủ đích là chỉ scrape Pod ready, nhưng làm vậy có nguy cơ **loại Pod lỗi ra khỏi danh sách giám sát**, khiến cảnh báo `up` không còn thấy nó. Khi mục tiêu là phát hiện Pod lỗi, hãy cân nhắc giữ target để thấy scrape DOWN và kết hợp trạng thái workload từ Kubernetes/kube-state-metrics.

**Lưu ý RBAC:** Pod discovery đòi Prometheus được cấp quyền truy cập các tài nguyên Kubernetes phù hợp qua API; thiếu quyền có thể khiến discovery không trả target. Đây là lỗi khám phá, không phải quy tắc `keep`/`drop`.

## 10. Phân biệt target relabeling với metric relabeling

Hai giai đoạn này thường có cùng cú pháp nhưng khác hoàn toàn về đối tượng:

| Tiêu chí | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Đối tượng | Target và nhãn target | Mẫu/series của exporter |
| Thời điểm | **Trước HTTP scrape** | Sau khi nhận/parse metric, **trước ingest TSDB** |
| Dùng `drop` | Không scrape target | Vẫn scrape target, nhưng bỏ những mẫu khớp |
| Tác động lên `up` | Target bị loại sẽ không có `up` mới | `up` do Prometheus tạo vẫn được ghi nhận, không bị lọc như metric của exporter |
| Dấu hiệu kiểm tra | Target thuộc active hay dropped | Target UP nhưng thiếu một số metric trong TSDB |

Ví dụ target active, nhưng loại metric debug:

```yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ['api-1:8080']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

Target `api-1` vẫn có thể **active và UP**, dù không thấy các metric `debug_*` trong PromQL. Vì `metric_relabel_configs` chạy sau HTTP, nó cũng không giúp tránh chi phí exporter tạo và gửi những metric đã bị lọc. Đừng tìm một target trong dropped chỉ vì một metric của nó bị loại.

## 11. Khi nào dùng PromQL để giám sát, khi nào phải dùng API/discovery?

Đối với job `api` trong ví dụ:

```promql
# Liệt kê trạng thái từng target còn đang được scrape
up{job="api"}
```

```promql
# Đếm các series up hiện có trong kết quả tức thời
count(up{job="api"})
```

```promql
# Đếm target có lần scrape gần nhất thành công
sum(up{job="api"})
```

```promql
# Chỉ chọn những target có scrape thất bại
up{job="api"} == 0
```

```promql
# Trong khoảng 10 phút, xem tỷ lệ mẫu up=1 trên mỗi series
avg_over_time(up{job="api"}[10m])
```

Các chú thích bắt đầu bằng `#` nhằm giải thích ví dụ. Khi đưa vào dashboard, có thể chỉ cần phần biểu thức. Một số truy vấn tổng hợp trả kết quả rỗng khi không có series; không nên tự động giải nghĩa kết quả rỗng là “0 target lỗi”.

**Giới hạn của PromQL:** `up` chỉ phản ánh những target có series do scraper tạo, không cung cấp trực tiếp danh sách ứng viên bị relabeling loại. Ví dụ có 10 Pod trong Kubernetes nhưng relabeling giữ lại 2 target và cả hai `up=1`, thì `sum(up)=2` chỉ nói **2 target được scrape thành công**. Không chứng minh 8 Pod còn lại không cần giám sát. Cần so sánh với nguồn sự thật về số workload mong muốn và với API target/discovery.

Khi cần cảnh báo đủ số replica đang được giám sát, có thể kết hợp dữ liệu Kubernetes từ `kube-state-metrics` (nếu có) với tập target active; phải thống nhất nhãn namespace, deployment, pod/instance và ngữ nghĩa của metric, vì một Pod có thể có nhiều endpoint hoặc một ứng dụng có nhiều container. Không nên đặt điều kiện đếm cố định nếu autoscaling thường xuyên thay đổi số replica.

## 12. Sơ đồ điều tra khi “không thấy target/metric”

```mermaid
flowchart TD
    A[Không thấy metric / target mong đợi] --> B{Có ứng viên trong nguồn SD?}
    B -->|Không| C[Kiểm tra role, namespace, quyền SD,<br/>Pod/VM có tồn tại, cấu hình discovery]
    B -->|Có| D{Target có bị relabel drop?}
    D -->|Có| E[Đọc discoveredLabels và thứ tự<br/>keep/drop, regex, nhãn nguồn]
    D -->|Không| F{Active target có UP?}
    F -->|Không| G[Kiểm tra scrapeUrl, DNS, port,<br/>auth, TLS, timeout, exposition]
    F -->|Có| H{Metric có xuất hiện ở /metrics?}
    H -->|Không| I[Kiểm tra instrumentation / exporter]
    H -->|Có| J[Kiểm tra metric_relabel_configs,<br/>nhãn truy vấn, timestamp, ingest]
```

Một số lỗi phổ biến và cách suy luận:

| Triệu chứng | Khả năng cao | Cách xác nhận |
| --- | --- | --- |
| Không có target trong danh sách discovery | SD chưa phát hiện hoặc không có quyền truy cập nguồn | Kiểm tra job/role/namespace/API và log của Prometheus |
| Có trong discovery, xuất hiện ở dropped | Quy tắc relabeling đã loại | So sánh `discoveredLabels`, `keep`/`drop`, regex theo thứ tự |
| Active nhưng DOWN | Scrape thất bại | Xem `scrapeUrl`, `lastError`, timeout và response HTTP |
| Active và UP nhưng thiếu metric | Instrumentation hoặc `metric_relabel_configs` | So sánh body `/metrics` với dữ liệu trong PromQL |
| `up` từng có nhưng nay biến mất | Target rời SD/bị loại hoặc series stale | Kiểm tra danh sách active/dropped hiện tại và trạng thái workload |
| Lượng dropped targets đột nhiên tăng | Label/annotation thay đổi hoặc filter quá chặt | Đối chiếu bản deploy mới và nhãn metadata được khám phá |
| Trang API báo ít dropped hơn dự kiến | Giới hạn `keep_dropped_targets` hoặc ứng viên không còn được khám phá | Kiểm tra cấu hình giữ dropped và nguồn SD thực tế |
| Tất cả target active `up=1` nhưng deployment thiếu replica | Không đủ độ phủ, job lọc quá chặt hoặc replica không tồn tại | Đối chiếu số replica mong muốn, discovery, activeTargets và label |

## 13. Bài thực hành: tìm vì sao một số target không được thu thập

### 13.1. Đề bài

Bạn có job `payments`:

```yaml
scrape_configs:
  - job_name: payments
    scrape_interval: 20s
    scrape_timeout: 5s
    static_configs:
      - targets: ['pay-a:9100', 'pay-b:9100']
        labels: {environment: production, scrape: 'yes'}
      - targets: ['pay-c:9100']
        labels: {environment: production, scrape: 'no'}
      - targets: ['pay-d:9100']
        labels: {environment: development, scrape: 'yes'}
      - targets: ['pay-e:9100']
        labels: {environment: production}
    relabel_configs:
      - source_labels: [scrape]
        regex: 'yes'
        action: keep
      - source_labels: [environment]
        regex: production
        action: keep
```

Giả sử `pay-a` đang chạy bình thường nhưng `pay-b:9100` bị từ chối kết nối. Hãy trả lời:

1. Có bao nhiêu target discovered, bao nhiêu active và bao nhiêu dropped?
2. Target nào active và UP, target nào active và DOWN?
3. Vì sao `pay-e` bị loại dù môi trường là production?
4. Dùng API nào để xem nhãn trước/sau relabeling và health?
5. Nếu gỡ `pay-b` hoàn toàn khỏi `static_configs`, có còn được bảo đảm thấy nó trong droppedTargets hay không?
6. Nếu target `pay-a` vẫn UP nhưng exporter chỉ còn trả một nửa metric do một rule `metric_relabel_configs`, nó có chuyển từ active sang dropped không?

### 13.2. Lời giải

| Target | Rule `scrape=yes` | Rule `environment=production` | Kết quả |
| --- | --- | --- | --- |
| `pay-a` | Khớp | Khớp | **Active; UP** nếu scrape thành công |
| `pay-b` | Khớp | Khớp | **Active; DOWN** do kết nối bị từ chối |
| `pay-c` | Không khớp (`no`) | Không cần xét | **Dropped** |
| `pay-d` | Khớp | Không khớp (`development`) | **Dropped** |
| `pay-e` | Không khớp (thiếu nhãn, giá trị rỗng) | Không cần xét | **Dropped** |

Có **5 discovered → 2 active + 3 dropped**. `pay-e` bị loại bởi rule đầu tiên do thiếu nhãn `scrape`. Xem `/api/v1/targets?state=active` và `/api/v1/targets?state=dropped`, đối chiếu `discoveredLabels` với `labels` và `health` của active. Khi xóa `pay-b` khỏi cấu hình, nó không còn là ứng viên; vì vậy **không** được bảo đảm xuất hiện trong droppedTargets. Và `metric_relabel_configs` lọc metric của `pay-a` sau scrape nên **không biến** target `pay-a` thành dropped.

### 13.3. Kiểm tra cấu hình trước khi áp dụng

Với một file `prometheus.yml` đã lưu, có thể kiểm tra cú pháp:

```bash
promtool check config prometheus.yml
```

Nạp lại cấu hình bằng cơ chế deployment đang dùng, ví dụ SIGHUP hoặc HTTP POST `/-/reload` **nếu** `--web.enable-lifecycle` đã được bật và endpoint được bảo vệ phù hợp. Sau đó kiểm tra **Status → Configuration**, **Status → Service Discovery**, **Status → Targets** hoặc API để xác nhận kết quả thực tế. Không cần cố tình làm exporter production thất bại để kiểm tra câu hỏi trên; dùng môi trường thử nghiệm nếu muốn mô phỏng `up=0`.

## 14. Tác động vận hành: cardinality, TSDB và alerting

Chọn target đúng cũng là một quyết định về hiệu năng:

- **Discovered nhiều, dropped nhiều:** có thể tốn tài nguyên SD và lưu metadata dropped; nhưng các target đã bị loại không phát sinh HTTP scrape hoặc mẫu metric qua job đó.
- **Active nhiều:** Prometheus thực hiện nhiều scrape, tạo nhiều chuỗi thời gian và mẫu; chi phí tăng theo số target, số series trên target và tần suất scrape. Dùng nhãn có ý nghĩa, giới hạn cardinality và retention phù hợp với nhu cầu.
- **Active DOWN:** scraper vẫn cố gắng thu thập theo lịch và lưu kết quả tình trạng scrape; đây là tín hiệu quan trọng cho alerting rules như `up == 0`.
- **Target biến mất khỏi discovery:** cảnh báo chỉ dựa vào `up == 0` có thể **không phát hiện**. Cần đối chiếu số replica, mục tiêu SLO và độ phủ giám sát bằng nguồn trạng thái độc lập.
- **Metric bị loại sau scrape:** giảm số mẫu được lưu nhưng không giảm toàn bộ chi phí exporter tạo hoặc gửi body. Cần phân biệt target relabeling và metric relabeling khi tối ưu TSDB.

Một bài học quan trọng về thiết kế hệ thống: **không lọc hết những workload đang lỗi chỉ để biểu đồ `up` luôn xanh**. Ví dụ chỉ giữ Pod `Ready=true` có thể khiến Pod không sẵn sàng biến mất khỏi giám sát bằng `up`, trong khi chính những Pod đó cần được điều tra. Nếu muốn tránh scrape các Pod không ready, hãy thiết kế thêm cảnh báo về readiness, số replica và khám phá target để không bị mất tín hiệu.

## 15. Tóm tắt kiến thức cần nhớ

**Discovered** nghĩa là nguồn SD đã tạo ứng viên. **Dropped** nghĩa là target bị loại trong giai đoạn lọc target nên không được scrape. **Active** nghĩa là target còn trong scrape pool, có thể **UP**, **DOWN** hoặc chưa có kết quả. Target biến mất khỏi nguồn discovery **khác** target đang được khám phá nhưng bị relabeling loại. `up` chỉ quan sát sức khỏe scrape của những target đang được quản lý, không phải danh sách đầy đủ mọi workload trong hệ thống.

Khi không thấy metric, hãy điều tra **theo thứ tự discovery → target relabeling → active scrape → metric relabeling/TSDB**. Chọn đúng tầng sẽ tránh việc thay đổi PromQL hoặc Grafana khi vấn đề thực sự là Pod bị lọc khỏi lịch scrape.

### Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, discovery, target/metric relabeling, `keep_dropped_targets`, giới hạn target.
- [Prometheus — HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): cấu trúc `activeTargets`, `droppedTargets`, `discoveredLabels`, `labels`, `health` và tham số `state`.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): các khái niệm job, instance và metric `up`.
- [Prometheus — Relabeling concepts](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): thứ tự và cách áp dụng các hành động relabel.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant query, nhãn series và khoảng lookback.
