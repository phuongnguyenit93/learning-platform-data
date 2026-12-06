# labelmap, labelkeep và labeldrop trong quản lý tập nhãn

## Mục tiêu bài học

Trong Prometheus, một chuỗi thời gian được nhận diện bởi **tên metric và toàn bộ tập nhãn**. Các nhãn như `job`, `instance`, `method`, `status_code`, `service`, `namespace` cho phép lọc và nhóm trong PromQL, nhưng quá nhiều nhãn, nhãn có giá trị thay đổi liên tục hoặc nhãn đặt sai cũng làm tăng số series, tiêu thụ RAM/TSDB và tạo ra dashboard khó hiểu.

Prometheus cung cấp **relabeling** để xử lý nhãn theo quy tắc. Ba action trọng tâm của bài thuộc chương **Tái gán nhãn** là:

- **`labelmap`**: tìm các **tên nhãn** khớp regex và **sao chép giá trị** sang nhãn mới được đặt tên qua `replacement`.
- **`labelkeep`**: **giữ lại** các nhãn có **tên** khớp regex, xóa tất cả nhãn còn lại trong tập đang xử lý.
- **`labeldrop`**: **xóa** những nhãn có **tên** khớp regex, giữ các nhãn còn lại.

Bài thuộc mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, liên kết thiết kế tập nhãn với scrape, discovery, relabeling, truy vấn PromQL, recording/alerting rules và chi phí TSDB. Sau bài này, bạn có thể dự đoán chính xác tập nhãn trước/sau mỗi action, chọn đúng nơi áp dụng, kiểm tra regex và phát hiện nguy cơ mất tính duy nhất của series.

## 1. Vì sao cần quản lý tập nhãn?

Giả sử metric của một dịch vụ là:

~~~text
http_requests_total{
  job="checkout",
  instance="10.1.0.7:8080",
  method="POST",
  route="/pay",
  status_code="200",
  team="payments",
  pod_uid="7a3b...",
  build_sha="ad972f"
} 1250
~~~

Các nhãn có vai trò khác nhau:

| Nhóm | Ví dụ | Khi nào nên giữ |
|---|---|---|
| Định danh target | `job`, `instance` | Tìm instance lỗi, giữ các series target khác nhau có thể phân biệt |
| Chiều phân tích nghiệp vụ kỹ thuật | `method`, `route`, `status_code` | Query tỷ lệ lỗi, lưu lượng và latency theo nhóm |
| Phân quyền/trách nhiệm | `service`, `team`, `environment` | Dashboard và cảnh báo theo service/team |
| Metadata vận hành nhiều biến động | `pod_uid`, `build_sha`, `container_id` | Chỉ giữ khi có use case quan trọng, hiểu tác động series churn |
| Định danh từng sự kiện | `request_id`, `transaction_id`, `user_id` | **Không đưa vào metrics labels**; dùng logs/traces hoặc nguồn nghiệp vụ |

Mỗi tổ hợp tên và giá trị nhãn khác nhau tạo một series riêng. Nếu biến `request_id` với hàng triệu giá trị thành nhãn, số series có thể tăng mạnh dù cùng một metric. Nhưng **xóa nhãn hàng loạt lúc ingest không tự biến nhiều mẫu thành một phép tổng hợp hợp lệ**: các series từng khác nhau chỉ bởi nhãn bị xóa có thể trở thành **cùng một label set** và tạo duplicate samples.

### 1.1. Các vị trí có thể dùng relabeling

~~~mermaid
flowchart TD
    SD["Service discovery / static_configs"] --> TR["Target relabeling: relabel_configs"]
    TR --> SCRAPE["HTTP scrape /metrics"]
    SCRAPE --> MR["Metric relabeling: metric_relabel_configs"]
    MR --> TSDB["TSDB: time series"]
    TSDB --> QUERY["PromQL và recording/alerting rules"]
    TSDB --> WR["write_relabel_configs: remote write"]
    WR --> REMOTE["Kho metrics từ xa"]
    QUERY --> AR["alert_relabel_configs"]
    AR --> AM["Alertmanager"]
~~~

| Cấu hình | Xử lý đối tượng | Ảnh hưởng |
|---|---|---|
| `scrape_configs[].relabel_configs` | **Nhãn target**, sau discovery, trước scrape | Quyết định target nào được scrape, nhãn nào đi cùng target/series |
| `scrape_configs[].metric_relabel_configs` | **Nhãn sample của exporter**, sau scrape, trước ghi TSDB | Thay nhãn của metrics ứng dụng, không áp dụng cho metrics tự sinh như `up` |
| `remote_write[].write_relabel_configs` | **Nhãn sample trước khi gửi đi** | Có thể thay tập nhãn ở remote storage; dữ liệu local đã lưu không bị thay đổi bởi bước này |
| `alerting.alert_relabel_configs` | **Nhãn alert**, sau khi thêm external labels, trước gửi Alertmanager | Tác động routing/dedup của alert, không đổi nhãn mọi series trong TSDB |

Ba action `labelmap`, `labelkeep`, `labeldrop` có cùng ngữ nghĩa lõi ở các nơi dùng relabeling, nhưng **kết quả vận hành khác nhau** vì chúng chạy ở các giai đoạn khác nhau. Ví dụ `labeldrop` trong target relabeling có thể xóa nhãn target gắn lên cả series `up`; trong metric relabeling, nó không xóa nhãn của series `up` tự sinh.

## 2. Cơ chế chung: ba action đều xét tên nhãn

Một quy tắc relabeling thường có dạng:

~~~yaml
- action: labeldrop
  regex: "build_sha|pod_uid"
~~~

Với ba action đang học, regex được áp dụng trên **tên của từng nhãn** trong label set; các giá trị nhãn không được đem ra so khớp theo cách của `keep`, `drop` hoặc `replace`.

| Action | So khớp với | Kết quả |
|---|---|---|
| `labelmap` | **Tên** của mọi nhãn đang có | Nhãn khớp được **copy giá trị** sang một tên mới; nhãn nguồn vẫn tồn tại tại bước đó |
| `labeldrop` | **Tên** của mọi nhãn đang có | Nhãn có tên khớp bị xóa |
| `labelkeep` | **Tên** của mọi nhãn đang có | Nhãn có tên **không** khớp bị xóa |
| `replace` | Giá trị ghép từ `source_labels` | Có thể ghi hoặc đổi **một nhãn đích** |
| `keep` / `drop` | Giá trị ghép từ `source_labels` | Giữ hoặc loại **target/sample** theo nơi áp dụng |

**Điểm dễ nhầm:** `labelkeep` **không** phải `keep`. `labelkeep` loại **nhãn**, không phải lọc toàn bộ target. `labeldrop` **không** phải `drop`. Để chỉ scrape pod có annotation `prometheus.io/scrape=true`, dùng `keep` với `source_labels` phù hợp, không dùng `labelkeep`.

### 2.1. Regex RE2 và tính chất khớp toàn bộ

Prometheus dùng **RE2 regex** và mặc định regex trong relabeling được neo ở hai đầu chuỗi. Cách diễn giải:

| Regex | Tên nhãn khớp | Không khớp |
|---|---|---|
| `team` | `team` | `team_owner`, `my_team` |
| `team|service` | `team`, `service` | `team_name` |
| `team.*` | `team`, `team_owner` | `my_team` |
| `.*team.*` | `team`, `my_team`, `team_owner` | `service` |
| `__meta_kubernetes_pod_label_(app|team)` | `__meta_kubernetes_pod_label_app`, `__meta_kubernetes_pod_label_team` | `__meta_kubernetes_pod_label_version` |

Dấu ngoặc `(...)` tạo **capture group**. Trong `labelmap`, `replacement: '$1'` lấy nội dung group thứ nhất để đặt tên label mới. Nhớ dùng chuỗi YAML có dấu nháy đơn khi giá trị chứa ký tự `$`, nhằm giữ nguyên giá trị như cấu hình mong đợi.

Không cần thêm `^` và `$` trong regex thông thường vì Prometheus đã neo biểu thức ở cả hai đầu. Nếu muốn tìm tên nhãn **chứa** một đoạn ở giữa, dùng `.*đoạn.*`. Thử các mẫu regex trên tập nhãn giả định trước khi áp dụng production.

### 2.2. Thứ tự quy tắc là thứ tự thực thi

Các relabeling rules trong một danh sách chạy **từ trên xuống dưới**. Quy tắc sau nhìn thấy label set mà quy tắc trước đã thay đổi:

~~~yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team)"
    replacement: "$1"

  - action: labeldrop
    regex: "team"
~~~

Nếu label nguồn `__meta_kubernetes_pod_label_team="platform"`, rule `labelmap` tạo bản sao `team="platform"`. Rule `labeldrop` ngay sau đó xóa `team`. Việc bật cả hai action không có nghĩa cuối cùng sẽ còn nhãn mới.

Nếu đảo thứ tự, `labeldrop` chỉ xóa nhãn `team` đang có trước; `labelmap` chạy sau có thể tạo lại nhãn `team` từ nguồn metadata. Hãy review **toàn bộ pipeline** thay vì từng rule rời rạc.

## 3. labelmap: biến metadata discovery thành nhãn bình thường

### 3.1. Ý nghĩa

`labelmap` quét **tên các nhãn nguồn**; khi tên khớp `regex`, nó **sao chép giá trị của nhãn ấy** sang **tên nhãn mới** được tính từ `replacement`.

Ví dụ một label set tạm từ Kubernetes discovery:

~~~text
__address__="10.1.0.7:8080"
job="kubernetes-pods"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_label_version="v2"
~~~

Quy tắc:

~~~yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team)"
    replacement: "$1"
~~~

Ngay sau rule, hai nhãn mới được thêm:

~~~text
app="checkout"
team="platform"
~~~

Các nhãn nguồn `__meta_kubernetes_pod_label_app` và `__meta_kubernetes_pod_label_team` **vẫn còn trong quá trình relabeling**. Sau khi kết thúc target relabeling, các nhãn nội bộ `__*` không thuộc nhóm được giữ sẽ bị Prometheus loại bỏ, vì vậy `app` và `team` là bản sao cần có để dùng trong TSDB/PromQL.

**Lưu ý:** `__meta_kubernetes_namespace` không khớp biểu thức trên. Nếu muốn nhãn `namespace`, hãy thêm rule `replace` cụ thể:

~~~yaml
- source_labels: [__meta_kubernetes_namespace]
  target_label: namespace
  action: replace
~~~

### 3.2. Vì sao chọn lọc tên label?

Một cấu hình phổ biến là:

~~~yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(.+)"
  replacement: "$1"
~~~

Cấu hình này sao chép **mọi pod label** thành metric labels. Điều đó có thể kéo theo `pod-template-hash`, nhãn theo phiên bản triển khai, nhãn do controller thêm hoặc nhãn mang giá trị động. Hệ quả: series churn, chi phí lưu trữ, dashboard thiếu ổn định và thậm chí rò rỉ metadata không mong đợi.

Trong vận hành, thường tốt hơn là **allowlist** các nhãn thực sự phục vụ lọc/nhóm/định tuyến:

~~~yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(app|team|environment)"
  replacement: "$1"
~~~

Trong Kubernetes, tên nhãn nguyên gốc có thể được **chuẩn hóa** trong tên `__meta_*` (một số dấu/ký tự trở thành `_`). Hãy xem **Discovered Labels** ở trang Targets để xác nhận tên metadata thực sự được phát hiện trước khi đặt regex.

### 3.3. Ví dụ job Kubernetes

Giả sử Pod discovery đã chọn được các Pod có endpoint metrics phù hợp. Một phần job có thể như sau:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      # Chỉ giữ target có annotation cho phép scrape.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"

      # Sao chép nhãn app và team có chủ đích.
      - action: labelmap
        regex: "__meta_kubernetes_pod_label_(app|team)"
        replacement: "$1"

      # Lấy namespace từ metadata của discovery.
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
        action: replace
~~~

Đây là **ví dụ minh họa relabeling**; để scrape thành công trong cluster thật còn cần cấu hình discovery role/port/path, RBAC, mạng, TLS và chính sách chọn pod phù hợp. Không giả định một container/pod luôn expose `/metrics` tại port mặc định.

### 3.4. Nguy cơ đè nhãn và tạo nhãn không hợp lệ

Vì `labelmap` tạo nhãn đích theo tên suy ra, có một số rủi ro:

- **Đè tên nhãn đã có:** ví dụ label set đã có `team="api"` nhưng metadata cũng tạo nhãn `team="platform"`. Tại cùng một bước relabel, đích có thể bị ghi đè; cần xác định nguồn sự thật rõ ràng.
- **Nhiều nguồn cùng map về một tên:** nếu tên sau chuẩn hóa/capture trùng nhau, thứ tự và hành vi sẽ khó dự đoán; nên giới hạn chính xác những tên được chấp nhận.
- **Nhãn mới tăng cardinality:** `labelmap` không tổng hợp giá trị, chỉ copy. Sao chép `instance_id` hoặc `request_id` vẫn tạo các tổ hợp nhãn mới.
- **Ký tự tên label:** theo phiên bản/giao thức, bộ công cụ khác nhau có ràng buộc với tên label; cần kiểm tra tính tương thích của client, remote storage và dashboard.

**Nguyên tắc:** chỉ copy những nhãn có ý nghĩa lâu dài và tập giá trị hữu hạn, đồng thời xác minh tên/giá trị cuối cùng bằng Targets và PromQL.

## 4. labeldrop: bỏ những nhãn có tên khớp

### 4.1. Ý nghĩa và ví dụ

`labeldrop` áp dụng regex lên **tên nhãn**. Với tập nhãn:

~~~text
__name__="http_requests_total"
job="checkout"
instance="10.1.0.7:8080"
method="POST"
status_code="200"
build_sha="ad972f"
pod_uid="7a3b..."
team="payments"
~~~

Quy tắc trong `metric_relabel_configs`:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "build_sha|pod_uid"
~~~

Sau rule, các nhãn `build_sha`, `pod_uid` bị xóa; các nhãn khác được giữ. Khi truy vấn `http_requests_total`, bạn vẫn có thể nhóm theo `job`, `instance`, `method`, `status_code` hoặc `team`.

Không cần khai báo `source_labels` hoặc `target_label` cho `labeldrop`, vì action này xét tất cả **tên nhãn** hiện tại. Đặt `source_labels` rồi kỳ vọng regex so sánh **giá trị** của label là hiểu sai cơ chế.

### 4.2. labeldrop không phải phép tổng hợp

Giả sử exporter xuất hai sample cùng timestamp:

~~~text
orders_processed_total{job="checkout",instance="a:8080",customer_id="c1"} 17
orders_processed_total{job="checkout",instance="a:8080",customer_id="c2"} 9
~~~

Nếu dùng:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "customer_id"
~~~

Cả hai sample giờ cùng label set:

~~~text
orders_processed_total{job="checkout",instance="a:8080"}
~~~

Prometheus **không cộng** 17 + 9 thành 26 bằng cách xóa nhãn. Trong cùng lần scrape, các sample trùng series/timestamp có thể bị từ chối hoặc làm scrape không còn kết quả hợp lệ. Nếu hai metric là những lát cắt cần tổng hợp, hãy instrument một counter **đã cộng đúng từ nguồn** hoặc thiết kế metric phù hợp, thay vì dựa vào `labeldrop`.

Ở các bước khác, ví dụ `write_relabel_configs`, gộp nhãn có thể tạo trùng series **tại hệ thống remote**, dù TSDB cục bộ vẫn giữ labels gốc. Hãy xét mọi nhãn phân biệt series trước khi drop.

### 4.3. Khi nào labeldrop phù hợp?

Có thể dùng cho nhãn mang tính bổ sung không cần trong truy vấn và không phải chiều phân biệt giữa các sample, ví dụ `build_sha` trên mỗi replica nếu trong một thời điểm mỗi target chỉ xuất một tập metric duy nhất. Dù vậy, việc xóa nhãn `build_sha` vẫn khiến các giai đoạn deploy liên tiếp của cùng target nối chung một series; chỉ làm vậy nếu ngữ nghĩa metric chấp nhận được.

Các nhãn cần cân nhắc kỹ trước khi xóa:

- `instance`, `pod`, `namespace`: có thể khiến dữ liệu từ các target khác nhau trùng label set.
- `method`, `status_code`, `route`: có thể làm các lát cắt của một metric nghiệp vụ trùng nhau trong cùng scrape.
- `le` của classic histogram: nếu xóa, các bucket khác nhau có thể trùng series, làm mất khả năng tính `histogram_quantile()`.
- `quantile` của summary: xóa có thể làm các phân vị khác nhau trùng series.
- `__name__` trong metric relabeling: là nhãn đặc biệt giữ tên metric; nếu bị xóa, sample không còn định danh metric như trước.

Với phần lớn yêu cầu “bớt labels”, xử lý tại **instrumentation hoặc exporter** thường rõ ràng và ít rủi ro hơn xóa nhãn tùy tiện lúc ingest.

## 5. labelkeep: dùng danh sách cho phép các tên nhãn

### 5.1. Ý nghĩa

`labelkeep` giữ các nhãn có **tên** khớp regex và xóa **mọi nhãn không khớp**. Nó phù hợp khi bạn biết chính xác tập tên nhãn được phép đi tiếp, nhưng là action có ảnh hưởng rộng.

Ví dụ chỉ giữ một số nhãn sau khi scrape:

~~~yaml
metric_relabel_configs:
  - action: labelkeep
    regex: "__name__|job|instance|service|method|status_code|route|le|quantile"
~~~

Tập nhãn trước:

~~~text
__name__="http_requests_total"
job="checkout"
instance="10.1.0.7:8080"
service="checkout"
method="POST"
route="/pay"
status_code="200"
team="payments"
build_sha="ad972f"
~~~

Tập nhãn sau:

~~~text
__name__="http_requests_total"
job="checkout"
instance="10.1.0.7:8080"
service="checkout"
method="POST"
route="/pay"
status_code="200"
~~~

Hai nhãn `team` và `build_sha` bị xóa vì không có tên trong danh sách cho phép. Điều này **khác** `labeldrop`: với `labelkeep`, mỗi nhãn mới phát sinh trong tương lai cũng bị xóa **nếu chưa được đưa vào allowlist**.

### 5.2. Vì sao nên giữ __name__, le và quantile?

Trong `metric_relabel_configs`, các ví dụ dùng regex có `__name__` để giữ tên metric. Những nhãn đặc biệt khác cần lưu ý:

| Tên nhãn | Ý nghĩa | Nếu bị xóa bừa bãi |
|---|---|---|
| `__name__` | Tên metric | Sample mất định danh metric đúng, có nguy cơ bị loại hoặc trở thành không hợp lệ |
| `job` | Nhận diện job | Các metrics từ nhiều job có thể trùng nhau |
| `instance` | Phân biệt target | Series từ các instance khác nhau có thể trùng label set |
| `le` | Biên bucket của **classic histogram** | Không còn phân biệt bucket, truy vấn `histogram_quantile()` không dùng được như trước |
| `quantile` | Phân vị của **summary** | Các phân vị khác nhau có thể trở thành cùng một series |
| `method`, `route`, `status_code` | Chiều đo của ứng dụng | Các tổ hợp quan sát khác nhau có thể trùng series, làm query/rules sai |

`labelkeep` **không hiểu ngữ nghĩa từng loại metric** để tự giữ những labels quan trọng. Một regex dùng chung cho nhiều ứng dụng có thể phù hợp với counter nhưng phá vỡ classic histogram hoặc summary nếu quên `le`/`quantile`.

### 5.3. labelkeep ở target relabeling đòi hỏi thận trọng hơn

Ví dụ không an toàn:

~~~yaml
relabel_configs:
  - action: labelkeep
    regex: "job|service|team"
~~~

Ở giai đoạn target relabeling, label set có thể chứa `__address__`, `__scheme__`, `__metrics_path__` và metadata nội bộ của discovery. Xóa `__address__` hoặc các nhãn điều khiển khác quá sớm có thể khiến target không còn địa chỉ scrape đúng. Xóa metadata trước các rule `replace`/`keep` phía sau cũng làm chúng không còn nguồn dữ liệu.

Do đó, **không dùng một whitelist nhỏ áp trực tiếp lên target labels** nếu chưa hiểu các nhãn nội bộ và thứ tự xử lý. Thường dễ kiểm soát hơn khi:

1. Dùng `keep` để chọn đúng target.
2. Dùng `replace` hoặc `labelmap` để tạo các nhãn ổn định.
3. Để Prometheus tự loại các nhãn metadata nội bộ sau giai đoạn target relabeling.
4. Nếu cần tối giản nhãn ứng dụng, đánh giá `metric_relabel_configs` theo **từng metric/job**, giữ các nhãn định danh và histogram cần thiết.

`labelkeep` áp dụng lên **tên nhãn**; nó không đảm bảo “giữ metric đúng loại” hoặc “giữ target khỏe”. Hãy chọn nó khi bạn có hợp đồng schema của label set và test được mọi metric bị ảnh hưởng.

## 6. Ví dụ kết hợp labelmap, labeldrop và labelkeep

Xét một target có bộ metadata sau discovery:

~~~text
job="kubernetes-pods"
__address__="10.1.0.7:8080"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_label_build_sha="ad972f"
__meta_kubernetes_pod_label_version="v2"
~~~

Giả sử có rule:

~~~yaml
relabel_configs:
  - action: labelmap
    regex: "__meta_kubernetes_pod_label_(app|team|build_sha)"
    replacement: "$1"

  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace

  - action: labeldrop
    regex: "build_sha"
~~~

Bảng tiến trình:

| Bước | Nhãn bổ sung hoặc bị xóa | Nhãn quan trọng còn lại |
|---|---|---|
| Trước relabel | Chỉ có target metadata | `__address__`, `job`, `__meta_*` |
| Sau `labelmap` | Thêm `app="checkout"`, `team="platform"`, `build_sha="ad972f"` | Metadata nguồn vẫn có |
| Sau `replace` | Thêm `namespace="payments"` | Có thể query theo namespace |
| Sau `labeldrop` | Xóa bản sao `build_sha` | `app`, `team`, `namespace` còn |
| Kết thúc target relabeling | Các nhãn nội bộ `__meta_*` bị loại tự động | Target giữ `job`, `instance` (theo cơ chế mặc định), `app`, `team`, `namespace` và nhãn cần thiết |

Nếu muốn bỏ `build_sha`, tốt hơn là **không copy nó ngay từ đầu**. Ví dụ này cố ý đưa vào rồi drop để minh họa thứ tự và sự khác biệt giữa các action.

Kế tiếp ứng dụng scrape xuất:

~~~text
http_requests_total{method="POST",status_code="200",route="/pay",debug_trace="trace-123"} 1250
~~~

Target labels được gắn vào sample. Nếu trong `metric_relabel_configs` thêm:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "debug_trace"

  - action: labelkeep
    regex: "__name__|job|instance|app|team|namespace|method|status_code|route|le|quantile"
~~~

Kết quả mong đợi cho **sample minh họa**: metric vẫn mang `job`, `instance`, `app`, `team`, `namespace`, `method`, `status_code`, `route`; nhãn `debug_trace` không còn. Nếu có nhãn khác ngoài allowlist, nó cũng bị loại.

**Không hiểu đây là mẫu cấu hình production dùng trực tiếp cho mọi metrics.** Với metric từ thư viện khác có thêm labels mang ngữ nghĩa (như `handler`, `grpc_code` hoặc `device`), whitelist có thể xóa nhãn cần thiết, khiến sample trùng nhau. Phải kiểm tra các metrics thực được xuất trước khi áp dụng.

### 6.1. Vì sao không nên dùng cả labeldrop và labelkeep mặc định?

Hai action có thể xuất hiện trong cùng danh sách, nhưng chọn **một chính sách rõ ràng** thường đơn giản hơn:

- Nếu chỉ có 2–3 nhãn biết chắc là không cần, ưu tiên `labeldrop` với regex chính xác.
- Nếu nguồn dữ liệu có hợp đồng nhãn nhỏ, ổn định và cần **chặn mọi nhãn mới**, cân nhắc `labelkeep` với kiểm thử đầy đủ.
- Nếu nhãn nguồn không ổn định nhưng chỉ muốn sao chép một vài nhãn discovery có ý nghĩa, dùng `labelmap` với regex allowlist hoặc `replace` riêng.

Mỗi rule bổ sung làm việc review khó hơn. Đặc biệt, dùng `labelmap` sao chép hàng loạt rồi `labelkeep` để dọn dẹp có thể vô tình loại cả các nhãn thiết yếu của target/sample.

## 7. Thiết kế chính sách nhãn dựa trên câu hỏi PromQL

Một nhãn nên được giữ nếu nó phục vụ một trong các mục đích:

- **Định danh:** `instance`, `namespace`, `pod` khi cần phân tích lỗi theo replica.
- **Phân tích vận hành:** `service`, `method`, `route`, `status_code`, `provider` khi phục vụ dashboard và SLO.
- **Phân quyền và cảnh báo:** `team`, `environment`, `cluster` khi phục vụ định tuyến và tổng hợp theo nhóm.
- **Khả năng phân biệt các bucket/quantile:** `le` và `quantile` khi metric type yêu cầu.

Ví dụ PromQL tính tỷ lệ lỗi theo `service` trước và sau khi bỏ nhãn `team`:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
/
clamp_min(
  sum by (service) (rate(http_requests_total[5m])),
  1e-9
)
~~~

Truy vấn này không cần `team` nếu mọi metric đều có `service` và nhóm đúng. Nhưng alert định tuyến theo `team` sẽ mất thông tin nếu xóa nhãn ấy. Do đó, một nhãn có thể **không cần trong một dashboard** nhưng **cần ở bước alerting/routing**.

### 7.1. Đặt hành động relabeling đúng giai đoạn

| Nhu cầu | Cấu hình phù hợp | Lý do |
|---|---|---|
| Chọn pod có annotation scrape | `relabel_configs` với `keep` | Tránh gửi request tới target không cần |
| Chuyển Kubernetes pod label `app` thành nhãn `app` | `relabel_configs` với `labelmap` | Metadata `__meta_*` sắp bị xóa sau target relabeling |
| Loại label debug của metrics ứng dụng trước TSDB | `metric_relabel_configs` với `labeldrop` | Giảm nhãn/sample khi ingest |
| Giữ whitelist labels của một job có schema cố định | `metric_relabel_configs` với `labelkeep` | Giữ schema nhãn đã được thử nghiệm |
| Loại nhãn chỉ ở remote storage | `write_relabel_configs` với `labeldrop` | Dữ liệu local giữ nguyên; remote nhận label set đã điều chỉnh |
| Làm hai Prometheus HA gửi alert có cùng nhãn | `alert_relabel_configs` với `labeldrop` trên nhãn replica | Chỉ ảnh hưởng alert gửi tới Alertmanager; không đổi TSDB |

Ví dụ alert relabeling:

~~~yaml
global:
  external_labels:
    cluster: prod-eu
    replica: prom-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: "replica"
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

Khi có HA với hai Prometheus khác nhau chỉ ở `replica`, bỏ nhãn này trước khi gửi alert có thể giúp Alertmanager nhận các nhãn đồng nhất để dedup. **Chỉ làm vậy khi cả hai thực sự giám sát cùng tập dữ liệu và có cùng ngữ nghĩa alert**. Nếu bỏ `cluster` hoặc `environment`, alert của hai hệ thống độc lập có thể bị gộp sai.

### 7.2. Các lớp nhãn đặc biệt

- `__meta_*`: metadata tạm được service discovery cung cấp; thường tự bị xóa sau target relabeling.
- `__address__`, `__scheme__`, `__metrics_path__`: các nhãn điều khiển địa chỉ/giao thức/đường dẫn scrape ở giai đoạn target.
- `__tmp*`: nhãn trung gian dùng giữa các rule trong một danh sách relabeling; Prometheus không tự dùng namespace này cho mục đích khác.
- `__name__`: nhãn đặc biệt của **metric name** khi xử lý metric series; đừng xóa nó bằng một `labelkeep` quá hẹp.
- `le`, `quantile`: nhãn **thông thường nhưng quan trọng về ngữ nghĩa** đối với classic histograms và summaries.

Không áp dụng một allowlist giống nhau cho **mọi stage**: target relabeling có các nhãn điều khiển chưa tồn tại khi metric ingest; metric relabeling có `__name__` và labels do ứng dụng xuất; alert relabeling chỉ có nhãn của alert.

## 8. Cardinality và giới hạn của việc xóa nhãn

### 8.1. Ước lượng series

Giả sử một metric có:

- 4 giá trị `method`,
- 5 giá trị `status_code`,
- 3 giá trị `region`,
- 10 giá trị `service`.

Nếu mọi tổ hợp tồn tại, tối đa **4 × 5 × 3 × 10 = 600 series** cho một metric ở phạm vi đang xét. Thêm một nhãn `user_id` có 100.000 giá trị có thể nâng khả năng kết hợp lên rất lớn. Thực tế, số series tùy thuộc vào **các tổ hợp nhãn thực sự xuất hiện**, số target và chu kỳ sống của series.

`labelmap` không tạo thêm series ngay lập tức nếu chỉ sao chép một nhãn có giá trị xác định trong mỗi target, nhưng có thể khiến **nhiều giá trị metadata mới đi vào identity** và tăng series churn khi metadata thay đổi. Ngược lại, `labeldrop` hoặc `labelkeep` có thể làm số bộ nhãn giảm, **nhưng không tự thực hiện aggregation đúng**.

### 8.2. Rủi ro tạo collision

Một time series là cặp **metric name + tập labels**. Khi loại nhãn phân biệt các sample hoặc target, hai series có thể trở thành một:

~~~text
queue_depth{job="worker",instance="pod-a",queue="fast"} 7
queue_depth{job="worker",instance="pod-a",queue="slow"} 12
~~~

Nếu bỏ `queue`, hai sample có cùng identity `queue_depth{job="worker",instance="pod-a"}` ở cùng timestamp. Prometheus không thể tự quyết định giá trị 7, 12 hay 19; một phần dữ liệu có thể bị từ chối như duplicate. Trong trường hợp cần tổng số queue, instrument gauge tổng hoặc query `sum without (queue) (queue_depth)` để tính sau khi các series hợp lệ được lưu.

Tương tự, bỏ `instance` có thể khiến hai target ghi vào cùng identity với timestamp khác nhau hoặc gần nhau, làm khó phân tích reset counter và dẫn đến dữ liệu không thể tin cậy. Việc giữ được **tính duy nhất của series** là ràng buộc chính khi áp dụng `labeldrop`/`labelkeep`.

### 8.3. Giảm chi phí ở đúng nơi

- **Trước scrape:** bỏ target không cần bằng `keep`/`drop` ở `relabel_configs` giúp giảm request và ingest.
- **Tại exporter:** bỏ các metric/labels động ngay từ nguồn giúp giảm chi phí tạo payload và băng thông mạng.
- **Sau scrape:** `metric_relabel_configs` làm giảm dữ liệu đi vào TSDB nhưng response vẫn đã được truyền.
- **Trước remote write:** `write_relabel_configs` có thể giảm dữ liệu gửi đi, song không làm giảm chi phí đã phát sinh trong TSDB local.
- **Khi query:** `sum by (...)`/`sum without (...)` tổng hợp dữ liệu **sau khi ingest**, vẫn tiêu thụ tài nguyên lưu trữ cho các series gốc.

Mọi lựa chọn đều phải cân bằng độ hữu ích của labels, chi phí và tính chính xác của dữ liệu.

## 9. Kiểm tra kết quả relabeling trước khi triển khai

### 9.1. Kiểm tra cú pháp bằng promtool

Với file `prometheus.yml` được chuẩn bị ở môi trường thử nghiệm:

~~~bash
promtool check config prometheus.yml
~~~

Dùng **promtool cùng phiên bản Prometheus định triển khai** để parser và các options thống nhất. Nếu có service discovery, lệnh sau giúp xem kết quả discovery và target relabeling theo tên job:

~~~bash
promtool check service-discovery prometheus.yml kubernetes-pods
~~~

Cần có quyền/truy cập tới hạ tầng discovery cần thiết; lệnh có thể không lấy được target thực nếu chạy ở ngoài cluster. Một kết quả **check config PASS chỉ chứng minh cấu hình hợp lệ về cú pháp/kiểu**, không chứng minh các labels và samples sau relabeling đúng ngữ nghĩa.

### 9.2. Xem nhãn trước và sau target relabeling

Trong giao diện Prometheus, vào **Status → Targets**, chọn target thuộc job đang kiểm tra và xem:

- **Discovered Labels**: các nhãn nhận được từ discovery, gồm `__meta_*`.
- **Labels**: tập nhãn cuối cùng trên target sau relabeling.
- **Endpoint** và **Last Scrape Error**: xác nhận địa chỉ scrape và tình trạng runtime.

Có thể kiểm tra API:

~~~bash
curl -fsS http://localhost:9090/api/v1/targets
~~~

API trả thông tin target, gồm `discoveredLabels` và `labels`. So sánh hai đối tượng này để biết `labelmap` đã tạo những nhãn mong muốn và `labeldrop`/`labelkeep` đã loại nhãn nào. `localhost:9090` chỉ đúng khi chạy lệnh từ nơi truy cập được server Prometheus; trong container khác, phải dùng DNS/URL tương ứng.

Nếu dùng `labelmap` nhưng không thấy `app`/`team`:

1. Xem nhãn `__meta_*` có thật trong discovery không.
2. Đối chiếu regex với **tên** nhãn, đặc biệt dấu gạch dưới do Kubernetes chuẩn hóa.
3. Kiểm tra rule `labelkeep` hoặc `labeldrop` phía sau có xóa nhãn vừa tạo không.
4. Xác nhận thay đổi được reload thành công và đang xem đúng job/target.

### 9.3. Kiểm tra nhãn của samples đã ingest

Để xem series đã được Prometheus lưu với những nhãn nào:

~~~promql
http_requests_total{job="checkout"}
~~~

Hoặc truy vấn HTTP API và kiểm tra tên/nhãn:

~~~bash
curl -G -fsS \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  http://localhost:9090/api/v1/series
~~~

API trả về các label sets của những series khớp. Không kết luận rằng mỗi series hiện vẫn có sample trong instant query chỉ vì nó xuất hiện trong mọi phạm vi thời gian của API; hãy đặt `start`/`end` theo khoảng muốn điều tra và đối chiếu PromQL tại thời điểm kiểm tra.

Để đếm số series của một metric đang hiện diện:

~~~promql
count(http_requests_total{job="checkout"})
~~~

Phân tích số series theo service:

~~~promql
count by (service) (http_requests_total{job="checkout"})
~~~

Các phép đếm này là **số phần tử vector tại thời điểm truy vấn**. Không phải tổng số series đã từng tồn tại trong lịch sử TSDB, và không thay việc đánh giá series churn khi labels thay đổi.

### 9.4. Đo tác động tới scrape và TSDB

Một số metrics tự sinh hữu ích:

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

~~~promql
scrape_series_added{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

**Chú ý:** `labeldrop` và `labelkeep` thường chỉ thay đổi **tên/giá trị nhãn hiện diện**, không nhất thiết thay đổi số sample trước/sau relabeling. Vì vậy, thấy `scrape_samples_scraped` bằng `scrape_samples_post_metric_relabeling` **không chứng minh labels không bị thay đổi**. Nếu xóa nhãn khiến nhiều series đụng nhau, scrape có thể bị lỗi hoặc sample bị từ chối; hãy xem `up`, Last Scrape Error và logs.

### 9.5. Quy trình rollout an toàn

1. **Kiểm kê:** Liệt kê nhãn từ discovery và instrumentation, dashboards/alerts phụ thuộc vào nhãn, các metric kiểu classic histogram/summary.
2. **Mô phỏng:** Viết bảng nhãn **trước → sau** cho ít nhất một target và một metric đại diện; bao gồm trường hợp hai series chỉ khác nhau bởi nhãn định xóa.
3. **Kiểm tra YAML:** Chạy `promtool check config`, kiểm tra regex/action đúng chỗ và thứ tự các rule.
4. **Thử staging/canary:** Bật ở một job hoặc tập target nhỏ, so sánh Labels và Discovered Labels, theo dõi `up`, số samples và series.
5. **Đánh giá truy vấn:** Chạy lại PromQL của dashboard, recording/alerting rules, kiểm tra kết quả `by/without` và nhãn định tuyến của alert.
6. **Quan sát TSDB:** So sánh active series, series churn, memory và remote write với baseline trước triển khai.
7. **Mở rộng:** Khi tương thích được xác nhận, triển khai dần. Lưu cấu hình cũ để rollback và xác nhận lại dữ liệu sau reload.

Prometheus có thể reload cấu hình bằng SIGHUP, hoặc qua `POST /-/reload` nếu được bật và kiểm soát truy cập. **Không tự giả định file trên disk đã trở thành cấu hình active** nếu chưa reload và xác nhận qua API/Targets.

## 10. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| Không thấy nhãn `app` sau `labelmap` | Regex không khớp tên `__meta_*` thật hoặc rule chưa reload | Xem Discovered Labels và so regex theo tên |
| `labelmap` tạo quá nhiều labels | Dùng regex `(.+)` cho toàn bộ pod labels | Đổi thành allowlist các nhãn cần thiết |
| Nhãn `team` vừa tạo lại biến mất | `labeldrop` hoặc `labelkeep` chạy sau đã loại nó | Đọc quy tắc theo đúng thứ tự |
| `labeldrop` không xóa nhãn | Regex khớp **giá trị** kỳ vọng thay vì tên, hoặc đang ở stage khác | Kiểm tra tên label và vị trí `metric_relabel_configs`/`relabel_configs` |
| Sau `labelkeep`, metric biến mất hoặc scrape lỗi | Mất `__name__`, label định danh hoặc label điều khiển target | Giữ các nhãn cần thiết, kiểm tra target/sample |
| Histogram không tính được p95 | Đã xóa `le` của classic histogram hoặc phá label set bucket | Giữ `le`, kiểm tra các series `_bucket` |
| Dữ liệu bị duplicate hoặc tranh chấp series | Hai series khác nhau trước đây chỉ bởi nhãn vừa xóa | Khôi phục nhãn phân biệt hoặc instrument metric tổng hợp tại nguồn |
| `up=1` nhưng metric không như kỳ vọng | Metric relabel thay labels hoặc drop sample; `up` tự sinh không chịu tác động tương tự | Xem raw endpoint, series đã ingest và rule |
| Giá trị tổng theo service bất thường | Xóa chiều `instance`/`status_code`/`route` hoặc dùng aggregation sai | Khôi phục labels cần thiết; sửa query theo dữ liệu gốc |
| Cảnh báo của nhiều cluster bị gộp | `alert_relabel_configs` xóa `cluster` hoặc label phân biệt | Chỉ bỏ nhãn `replica` của đúng nhóm HA |
| Remote storage khác Prometheus local | `write_relabel_configs` chỉ áp dụng trước remote write | So sánh nhãn ở local và remote |
| Head series/churn tăng sau labelmap | Copy nhãn có giá trị đổi theo pod/version/deployment | Giảm số nhãn được map và ổn định instrumentation |

### 10.1. Thứ tự debug khi không thấy metric

Đầu tiên xem target còn tồn tại và `up=1` không. Sau đó kiểm tra metric gốc trên endpoint `/metrics`, rồi tìm nó trong instant query, kiểm tra cấu hình `metric_relabel_configs` và kết quả sau khi ingest. Nếu lỗi chỉ xảy ra ở hệ thống lưu trữ từ xa, xem `write_relabel_configs` và trạng thái remote write.

Một rule `labelkeep` có thể xóa nhãn khiến **PromQL selector cũ không còn khớp**, dù metric vẫn được ingest. Ví dụ, dashboard truy vấn `http_requests_total{team="payments"}` sẽ không có dữ liệu nếu `team` đã bị xóa. Cần phân biệt lỗi query selector với sự cố scrape thật.

## 11. Bài tập thực hành có đáp án

### Bài A — labelmap trên metadata Kubernetes

Cho nhãn tạm:

~~~text
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_label_build_sha="abc"
~~~

Và cấu hình:

~~~yaml
- action: labelmap
  regex: "__meta_kubernetes_pod_label_(app|team)"
  replacement: "$1"
~~~

**Câu hỏi:** Tên và giá trị nhãn mới nào được tạo, và có tạo `build_sha` không?

**Đáp án:** Tạo `app="checkout"` và `team="platform"`, không tạo `build_sha` vì regex chỉ cho phép `app` và `team`. Các nhãn metadata nguồn vẫn còn trong bước relabeling, rồi bị loại tự động sau target relabeling nếu không thuộc nhóm nhãn nội bộ được giữ.

### Bài B — labeldrop có cộng hai sample không?

Input:

~~~text
jobs_total{service="queue",queue="fast"} 10
jobs_total{service="queue",queue="slow"} 20
~~~

Dùng `labeldrop` với `regex: "queue"`.

**Câu hỏi:** Prometheus có tạo một series `jobs_total{service="queue"} 30` không?

**Đáp án:** **Không.** Hai sample trở thành cùng label set, có nguy cơ duplicate ở cùng timestamp. Nếu cần tổng hợp, giữ nhãn nguồn và query:

~~~promql
sum without (queue) (jobs_total)
~~~

Với counter, khi cần tốc độ xử lý, ưu tiên `sum without (queue) (rate(jobs_total[5m]))` để xử lý counter reset ở từng series trước khi gộp.

### Bài C — labelkeep phá histogram

Một job xuất classic histogram:

~~~text
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 20
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 40
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 50
~~~

Cấu hình:

~~~yaml
metric_relabel_configs:
  - action: labelkeep
    regex: "__name__|job|instance|service"
~~~

**Câu hỏi:** Có vấn đề gì?

**Đáp án:** Regex **không giữ `le`**. Các bucket khác nhau trở thành cùng metric name và label set, khiến việc ingest/query histogram sai hoặc bị từ chối. Nếu áp dụng labelkeep cho classic histogram phải giữ `le`; với summary giữ `quantile`. Nên giới hạn chính sách allowlist vào đúng metric/job đã được thử nghiệm.

### Bài D — so khớp tên hay giá trị?

Đầu vào:

~~~text
team="payments"
team_owner="platform"
service="checkout"
~~~

Quy tắc:

~~~yaml
- action: labeldrop
  regex: "team"
~~~

**Câu hỏi:** Những nhãn nào còn lại?

**Đáp án:** `team_owner` và `service` còn lại. Regex được neo cả hai đầu, nên `team` chỉ khớp tên `team`. Nếu dùng `regex: ".*team.*"` thì cả `team` và `team_owner` đều bị loại.

### Bài E — chọn stage để chuẩn hóa alert HA

Hai replica Prometheus dùng `external_labels` giống nhau ngoại trừ `replica=prom-a`/`replica=prom-b`. Cần để Alertmanager xem các bản sao cùng alert như một alert.

**Câu hỏi:** Dùng rule ở đâu?

**Đáp án:** Có thể dùng `alerting.alert_relabel_configs` với `action: labeldrop` và `regex: "replica"` trước khi gửi sang Alertmanager. Không xóa `cluster`, `environment` hoặc các nhãn phân biệt hệ thống độc lập; kiểm tra cấu hình HA/dedup thực tế.

## 12. Checklist trước production

- [ ] Nêu rõ mục đích và stage của từng action `labelmap`, `labelkeep`, `labeldrop`.
- [ ] Regex được kiểm tra trên **tên nhãn**, có tính tới RE2 và mặc định khớp toàn chuỗi.
- [ ] `labelmap` chỉ sao chép metadata cần thiết; đã kiểm tra collision tên đích và dynamic labels.
- [ ] `labeldrop` không xóa nhãn khiến các sample/target trở thành cùng series.
- [ ] `labelkeep` giữ `__name__`, `job`, `instance` và các chiều metric bắt buộc trong phạm vi áp dụng.
- [ ] Classic histogram còn `le` và summary còn `quantile` nếu chúng xuất hiện trong job.
- [ ] Không xóa `__address__` hoặc metadata phục vụ các rule target phía sau một cách vô tình.
- [ ] Các metric có nhãn ID từng sự kiện được sửa tại instrumentation khi cần, không chỉ xóa nhãn hậu kỳ.
- [ ] `promtool check config` PASS và target discovery được kiểm tra trong môi trường thực.
- [ ] `up`, raw metric, sample sau relabeling, series churn và TSDB head series đã được theo dõi.
- [ ] PromQL, recording/alerting rules và dashboard Grafana đã được thử trên label set mới.
- [ ] Remote write và alert routing/dedup không bị ảnh hưởng ngoài chủ đích.
- [ ] Có cấu hình cũ để rollback và đã xác nhận reload thành công.

**Điểm cần nhớ:** `labelmap` **sao chép giá trị theo tên nhãn nguồn**, `labeldrop` **xóa tên nhãn khớp**, `labelkeep` **chỉ giữ tên nhãn khớp**. Cả ba xử lý **label names**. Sự khác biệt quyết định là **nơi áp dụng**, **thứ tự chạy** và **những nhãn phải được giữ để series còn duy nhất và có ý nghĩa**.

## Tài liệu tham khảo

1. [Prometheus — Configuration: relabel_config và các relabel actions](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
2. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
3. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
4. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
5. [Prometheus — Instrumentation: cardinality](https://prometheus.io/docs/practices/instrumentation/)
6. [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
7. [Prometheus — Promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
