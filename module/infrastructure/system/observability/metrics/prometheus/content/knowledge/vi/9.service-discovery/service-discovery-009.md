# Chẩn đoán đích trùng lặp hoặc không xuất hiện sau thay đổi hạ tầng

## 1. Bài toán: ứng dụng vẫn chạy nhưng tập target Prometheus đã khác

Trong chương **Khám phá dịch vụ** của module **OBSERVABILITY_METRICS_PROMETHEUS**, việc thay đổi hạ tầng là chuyện thường ngày: rollout tạo Pod mới, autoscaler tăng/giảm replica, container đổi IP, DNS trả bản ghi mới, nhóm vận hành chỉnh file discovery hoặc cập nhật relabeling. Prometheus chỉ thu thập được metrics của những target đi qua chuỗi **discovery → target relabeling → scrape → ingest TSDB**. Một lỗi ở bất kỳ tầng nào có thể làm dashboard Grafana mất dữ liệu, recording rule trả vector rỗng, hoặc alert không hoạt động như mong đợi.

Hai nhóm triệu chứng rất dễ gây nhầm lẫn:

1. **Target không xuất hiện**: Prometheus không nhận được target từ service discovery, hoặc nhận được nhưng đã bị `relabel_configs` loại bỏ. Đây khác với trường hợp target tồn tại nhưng `up=0`.
2. **Target trùng lặp**: cùng một endpoint có thể được khai báo từ nhiều nguồn/job hoặc đi qua những quy tắc nhãn khác nhau, dẫn đến scrape dư thừa, tăng số series và thậm chí đếm hai lần cùng một sự kiện. Ngược lại, hai định nghĩa trùng hoàn toàn trong cùng scrape pool có thể bị xử lý như một target; không nên kết luận số lần scrape chỉ từ số dòng inventory.

**Nguyên tắc chẩn đoán:** tìm bằng chứng ở từng tầng, đối chiếu **tập target kỳ vọng** với **tập target discovered**, **tập target sau relabeling**, **scrape health** và **các time series cuối cùng**. Không suy luận “không thấy `up=0` nghĩa là không có lỗi”, cũng không suy luận “đếm được hai record inventory nghĩa là chắc chắn có hai lần scrape”.

### Mục tiêu học tập

Kết thúc bài, bạn có thể:

- Phân biệt target **chưa được discovery**, **bị drop**, **DOWN** và **scrape thành công nhưng thiếu metric**.
- Phát hiện endpoint bị scrape trùng từ nhiều jobs hoặc do nhãn phân tách không cần thiết.
- Dùng giao diện Service Discovery/Targets, HTTP API, PromQL, log và cấu hình relabeling để khoanh vùng nguyên nhân.
- Đọc ảnh hưởng của `job`, `instance`, `__address__`, `__meta_*`, labels từ discovery và nhãn ứng dụng.
- Xử lý sự cố sau rollout/autoscaling, file SD, Kubernetes/DNS và cập nhật cấu hình.
- Lập checklist triển khai an toàn và alert phát hiện **mất target kỳ vọng** mà không tạo báo động giả.

## 2. Bản đồ đường đi từ inventory đến time series

Một địa chỉ exporter chỉ có ý nghĩa với Prometheus sau khi được một `scrape_config` chọn và định hình:

```mermaid
flowchart TD
    A["Inventory / Service discovery<br/>file, Kubernetes, DNS, cloud"] --> B["Danh sách target groups<br/>discoveredLabels"]
    C["prometheus.yml<br/>scrape_configs"] --> B
    B --> D{"relabel_configs<br/>keep / drop / replace"}
    D -->|"Loại"| E["Dropped target<br/>không có scrape"]
    D -->|"Giữ"| F["Active target<br/>final labels + scrape URL"]
    F --> G{"HTTP scrape"}
    G -->|"Lỗi"| H["up = 0<br/>lastError"]
    G -->|"Thành công"| I["up = 1<br/>đọc /metrics"]
    I --> J["metric_relabel_configs"]
    J --> K["TSDB: series theo metric + labels"]
    K --> L["PromQL / rules / Grafana"]
```

Một target có thể bị mất ở bước **A/B** do nguồn discovery không cung cấp nó, bị mất ở **D** do relabeling, hoặc xuất hiện ở **F** nhưng thất bại ở **G**. Nếu exporter phát metric lỗi hoặc metric bị metric relabeling loại, target vẫn có thể `up=1` trong khi metric ứng dụng không xuất hiện tại **K**.

### Thuật ngữ cần nắm

| Thuật ngữ | Ý nghĩa trong chẩn đoán | Bằng chứng cần tìm |
| --- | --- | --- |
| **Expected target** | Endpoint/workload mà inventory hoặc chính sách vận hành kỳ vọng có | CMDB, file SD mong đợi, desired replicas, điều phối hạ tầng |
| **Discovered target** | Target được SD trả về **trước** target relabeling | `discoveredLabels`, thông tin SD |
| **Dropped target** | Target bị relabeling loại trước scrape | Nhóm dropped targets khi có sẵn trong UI/API |
| **Active target** | Target được giữ để scheduler scrape | `activeTargets`, final `labels`, `scrapeUrl` |
| **Scrape health** | Trạng thái scrape gần đây của target | `up`, `health`, `lastError` |
| **Metric presence** | Một họ metric nghiệp vụ có dữ liệu trong TSDB hay không | Truy vấn raw metric và nhãn, so với exposition |
| **Duplicate scrape** | Cùng nguồn dữ liệu được lấy nhiều lần ngoài chủ đích | Trùng scrape URL qua job/labels, số target, samples và chi phí |
| **Duplicate series** | Các mẫu có cùng metric name và tập nhãn cuối cùng | Rủi ro xung đột ingestion, cấu hình nhãn không đủ phân biệt |

**Lưu ý:** trong Prometheus, **danh tính time series** được xác định bằng tên metric cùng toàn bộ cặp nhãn; giá trị mẫu không tham gia danh tính. Một target ở hai jobs thường có nhãn `job` khác nhau nên tạo **hai họ series khác danh tính**, dù cùng đọc một endpoint và cùng đếm một sự kiện. Phải kiểm tra nhãn thực tế sau relabeling để xác định kiểu trùng lặp.

## 3. Bốn loại “target mất” cần phân biệt ngay

### Trường hợp A — Target chưa bao giờ được discovery

Ví dụ inventory còn `api-3:9100` nhưng file SD hiện chỉ chứa `api-1:9100` và `api-2:9100`. Prometheus không thể scrape một target mà nguồn discovery chưa trả về. Trong tập target hiện hành sẽ không có mục `api-3` để đo `up=0`.

Nguyên nhân có thể là nhầm inventory, tệp không khớp glob, service discovery truy vấn sai namespace/selector, thiếu quyền truy cập API, DNS chưa có record, hoặc một controller chưa publish bản cập nhật.

### Trường hợp B — Target được discovery nhưng bị relabeling loại

Ví dụ file SD phát `env="production"` trong khi job chỉ giữ `env="prod"`:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

Target có trong nguồn nhưng bị loại **trước scrape**. Khi kiểm tra tập dropped targets, cần tìm `discoveredLabels` để xác nhận nguồn đã trả về target. Tùy cách cấu hình/phiên bản, hệ thống có thể giới hạn số dropped targets giữ để hiển thị; không thấy bản ghi dropped không đủ chứng minh target chưa từng được discovery.

### Trường hợp C — Target active nhưng scrape thất bại

Target `api-3:9100` còn trong danh sách active; DNS không phân giải, network policy chặn kết nối hoặc exporter trả lỗi HTTP. Prometheus cố scrape và kết quả điển hình:

```promql
up{job="api",instance="api-3:9100"} == 0
```

Điều tra `lastError`, `scrapeUrl`, timeout, TLS, HTTP status và mạng từ **network namespace của Prometheus**, không chỉ thử từ laptop người vận hành.

### Trường hợp D — Scrape thành công nhưng thiếu metric nghiệp vụ

Exporter đáp ứng `/metrics` và `up=1`, nhưng `checkout_http_requests_total` biến mất do instrumentation đổi tên, metric chưa được khởi tạo, hoặc bị `metric_relabel_configs` loại. Đây là lỗi **telemetry**, không nhất thiết là lỗi discovery.

| Trường hợp | Active target? | `up` | Có `checkout_http_requests_total`? | Tầng cần kiểm |
| --- | --- | --- | --- | --- |
| Chưa discovery | Không | Không có series hiện hành cho target | Không | Nguồn inventory/SD |
| Bị target relabel drop | Không | Không có series hiện hành cho target | Không | `relabel_configs` |
| Active, scrape lỗi | Có | 0 sau lần scrape thất bại | Thường không có mẫu mới | DNS/mạng/exporter/TLS |
| Active, scrape OK nhưng mất metric | Có | 1 | Không | Instrumentation/metric relabel |
| Active, scrape OK, metric đủ | Có | 1 | Có | Kiểm tra semantics và dashboard |

Các series cũ có thể còn trong dữ liệu lịch sử TSDB sau khi target bị loại; instant query có thể chịu ảnh hưởng staleness/lookback. Vì vậy, kiểm tra cả trạng thái target hiện hành và thời điểm cập nhật mẫu, không dựa vào một đồ thị lịch sử duy nhất.

## 4. Thu thập bằng chứng trước khi sửa cấu hình

Trong sự cố sau rollout, ưu tiên **chụp trạng thái** và đối chiếu trước/sau, tránh sửa nhiều chỗ khiến nguyên nhân ban đầu bị che mất.

### Bộ câu hỏi tối thiểu

1. Target kỳ vọng theo **nguồn sự thật** là gì? Có bao nhiêu replica, thuộc service/namespace/env nào?
2. Prometheus instance/replica nào đang bị ảnh hưởng? Có nhiều Prometheus cùng scrape một vùng không?
3. Tập target **trước thay đổi** và **sau thay đổi** khác nhau ở địa chỉ, nhãn hay job?
4. Target hiện nằm trong active, dropped hay không có ở cả hai danh sách?
5. Nếu active: `up`, `lastScrape`, `lastError` và `scrapeUrl` nói gì?
6. Nếu `up=1`: metrics nghiệp vụ, recording rules và dashboard có cùng labels không?
7. Nếu nghi duplicate: cùng scrape URL xuất hiện ở bao nhiêu jobs/targets, có khác nhau ở label nào?
8. Những bước hạ tầng nào vừa đổi: Pod rollout, Service selector, ServiceMonitor, file SD, DNS, relabel, port, scheme, chứng chỉ hay quyền truy cập?

### Đừng thay đổi nhiều thứ cùng lúc

Nếu mất target sau khi chỉnh cả selector Kubernetes và relabeling, hãy tách hai thay đổi. Ghi lại diff của `prometheus.yml` hoặc manifest nguồn, thời điểm reload và số target tại từng bước. Một cấu hình YAML đúng cú pháp vẫn có thể đổi ngữ nghĩa discovery, nên **`promtool check config` PASS không bảo đảm danh sách target đúng**.

## 5. Dùng HTTP API và giao diện để đối chiếu hai tập nhãn

Prometheus cung cấp API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Trong JSON, thường có hai tập chính:

- `data.activeTargets`: các target sau relabeling đang được quản lý để scrape.
- `data.droppedTargets`: một số target đã bị loại bởi relabeling, khi Prometheus giữ thông tin để báo cáo.

Với active target, các trường thường hữu ích gồm:

| Trường API | Cách đọc |
| --- | --- |
| `discoveredLabels` | Nhãn do SD cung cấp **trước** relabeling |
| `labels` | Nhãn target sau relabeling, được dùng cho series và định danh target |
| `scrapePool` | Nhóm/job scrape đang quản lý target |
| `scrapeUrl` | URL Prometheus thực sự cố scrape |
| `health` | Trạng thái gần nhất, ví dụ `up` hoặc `down` |
| `lastError` | Lỗi cuối gần nhất nếu scrape không thành công |
| `lastScrape` | Thời điểm lần scrape gần nhất |
| `lastScrapeDuration` | Độ dài lần scrape |

**Ví dụ giản lược một phần của phản hồi**, không phải bản JSON đầy đủ:

```json
{
  "status": "success",
  "data": {
    "activeTargets": [
      {
        "discoveredLabels": {
          "__address__": "checkout:8080",
          "env": "prod",
          "service": "checkout"
        },
        "labels": {
          "job": "checkout",
          "instance": "checkout:8080",
          "env": "prod",
          "service": "checkout"
        },
        "scrapePool": "checkout",
        "scrapeUrl": "http://checkout:8080/metrics",
        "health": "up",
        "lastError": ""
      }
    ],
    "droppedTargets": []
  }
}
```

Các nhãn và trường phụ thuộc loại discovery, pipeline relabeling và phiên bản Prometheus. Không viết công cụ dựa trên việc mọi field hay metadata luôn hiện diện cho mọi loại target.

### Các địa chỉ kiểm tra khác

```bash
# Cấu hình server đang nạp, không phải nội dung file nguồn ở laptop.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# Danh sách rules đang được nạp.
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'

# Kiểm tra server sẵn sàng trả HTTP.
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

Với giao diện web, xem **Status → Targets** và mục **Service Discovery** nếu phiên bản UI cung cấp. Trang Targets cho biết sức khỏe scrape; trang Service Discovery giúp thấy nhãn trước và sau relabeling. Với container hoặc server dùng TLS/auth, thay địa chỉ loopback lab bằng endpoint hợp lệ và bảo vệ thông tin cấu hình/metadata.

## 6. PromQL chẩn đoán nhanh: target hiện hành và nhãn

Chạy **từng biểu thức riêng** tại Prometheus:

```promql
# Tất cả target active có mẫu up hiện hành
up
```

```promql
# Tình trạng một job cụ thể
up{job="checkout"}
```

```promql
# Target active nhưng scrape lỗi
up{job="checkout"} == 0
```

```promql
# Số target hiện diện trong một job, gồm cả up=0
count(up{job="checkout"})
```

```promql
# Số target thành công theo nhãn service và env
sum by (service, env) (up{job="checkout"})
```

```promql
# Đếm targets theo job và instance để thấy nhiều series cho cùng cặp
count by (job, instance) (up{job="checkout"})
```

```promql
# Có hai nhãn team cùng gắn vào một job/instance?
count by (job, instance, team) (up{job="checkout"})
```

**Phân biệt count và sum:**

- `count(up{job="checkout"})` đếm **số series `up` hiện diện**, bao gồm cả target DOWN.
- `sum(up{job="checkout"})` cộng các giá trị 0/1, nên tương ứng số target UP khi mỗi target có đúng một series `up`.
- Nếu cùng một endpoint bị scrape hai lần với các nhãn khác nhau, `count(up)` và `sum(up)` có thể **đếm cả hai**, không phải số workload độc lập.
- `count by(job,instance)` lớn hơn 1 có thể là dấu hiệu **nhiều series cùng cặp job/instance nhưng khác nhãn khác**, cần xem raw vector. Nó không chứng minh Prometheus đã nhận hai mẫu trùng danh tính, và không bao quát duplicate giữa hai jobs khác nhau.

Để kiểm tra tình trạng scrape:

```promql
scrape_duration_seconds{job="checkout"}
```

```promql
scrape_samples_scraped{job="checkout"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout"}
```

Các metrics scrape này cho biết thời lượng và số samples trước/sau metric relabeling; chúng **không** trực tiếp chỉ ra target bị loại trước scrape. Không có series `up` do dropped target sẽ không được “khắc phục” bằng truy vấn `rate` hoặc điều chỉnh retention.

## 7. Hiểu target trùng lặp: bốn tình huống khác nhau

Một IP/port có thể xuất hiện nhiều lần trên inventory mà không đồng nghĩa có một lỗi duy nhất. Phải xét **job và tập nhãn cuối cùng**.

### 7.1. Cùng endpoint trong hai scrape jobs

```yaml
scrape_configs:
  - job_name: checkout-main
    static_configs:
      - targets: ["checkout:8080"]

  - job_name: checkout-shadow
    static_configs:
      - targets: ["checkout:8080"]
```

Hai jobs thường có `job` khác nhau, nên có thể cùng scrape exporter. Nếu dashboard dùng:

```promql
sum(rate(checkout_http_requests_total[5m]))
```

nó có thể cộng cả hai bản sao của cùng dữ liệu, dẫn đến **double counting**. Cần xác định xem `checkout-shadow` là phép đo chủ đích (ví dụ giám sát canary) hay cấu hình thừa. Với một metric nghiệp vụ cần tổng hợp theo nguồn canonical, phải giữ selectors/định tuyến dữ liệu rõ ràng.

### 7.2. Cùng endpoint trong một job, nhưng nhãn khác nhau

```json
[
  {
    "targets": ["checkout:8080"],
    "labels": {"env": "prod", "team": "core"}
  },
  {
    "targets": ["checkout:8080"],
    "labels": {"env": "prod", "team": "shadow"}
  }
]
```

Do nhãn `team` khác, các định nghĩa sau relabeling có thể có hai **danh tính target khác nhau** và cùng đọc một endpoint. Các series nghiệp vụ cũng khác nhãn `team`, nên aggregation không giữ `team` có thể đếm lại cùng dữ liệu. Nếu một trong hai bản ghi là nhầm, sửa **nguồn inventory hoặc bước chuẩn hóa nhãn**.

### 7.3. Trùng hoàn toàn trong cùng scrape pool

Nếu nhiều nhóm discovery sinh cùng địa chỉ và toàn bộ nhãn cuối cùng tương đương, target manager có thể nhận ra chúng là cùng target và không tạo một vòng scrape độc lập cho mỗi bản ghi. Đừng ép kết luận “hai dòng = hai lần scrape”. Cần nhìn **activeTargets và scrapeUrl** thực tế, đối chiếu nhãn sau relabeling và số mẫu thu thập.

Tương tự, gộp nhãn bằng `labeldrop`/`replace` một cách thiếu kiểm soát có thể khiến những target vốn khác nhau trở thành cùng danh tính. Kết quả có thể là target bị gộp không chủ đích hoặc mất khả năng phân biệt nguồn; phải thiết kế lại nhãn trước khi scrape.

### 7.4. Một exporter được scrape từ hai Prometheus khác nhau

Trong triển khai HA, hai Prometheus replicas có thể scrape cùng một target **một cách có chủ đích**. Đây không giống một target bị nhân đôi trong **cùng một Prometheus**. Tuy nhiên, nếu cả hai gửi dữ liệu đến hệ thống lưu trữ/PromQL tập trung, phải có nhãn phân biệt replica và cơ chế deduplication phù hợp với backend. Không loại bớt một replica HA chỉ vì thấy hai bản sao trong remote storage.

### Bảng nhận diện nhanh

| Tình huống | Cách thấy | Rủi ro | Quyết định |
| --- | --- | --- | --- |
| Hai jobs scrape một URL | `job` khác, `scrapeUrl` giống | Đếm đôi trong query không lọc job | Loại job thừa hoặc tách purpose rõ |
| Một job, một URL, labels khác | `job` giống, `team`/`env` khác | Nhân series, double count, tăng churn | Sửa inventory/relabel |
| Một job, final labels giống | Có thể chỉ một active target | Metadata trùng gây khó quản trị, có thể che nguồn | Deduplicate ở đầu vào |
| Hai Prometheus HA scrape cùng URL | Hai server riêng | Bản sao gửi về remote storage | Dùng replica labels/dedup policy |
| Hai endpoints khác nhau nhưng bị ép cùng `instance` | URL khác, label identity va chạm | Dữ liệu lẫn nguồn hoặc target xung đột | Khôi phục nhãn phân biệt target |

## 8. Những nhãn quyết định target và lỗi relabeling thường gặp

Các nhãn được dùng qua hai lớp:

1. **Nhãn discovery/target nội bộ**: `__address__`, `__scheme__`, `__metrics_path__`, `__param_*`, các `__meta_*` do SD cung cấp.
2. **Nhãn cuối**: `job`, `instance`, `service`, `env`, `cluster`, `namespace`... được giữ trong dữ liệu scrape.

Các nhãn bắt đầu bằng `__` chủ yếu phục vụ xử lý nội bộ và thường bị loại khỏi tập nhãn công khai sau giai đoạn relabeling, trừ nhãn nội bộ có vai trò riêng như `__name__` trong giai đoạn xử lý metric. Vì vậy, muốn có nhãn `namespace` từ metadata SD, phải **map có chủ đích** khi nguồn hỗ trợ.

### Lỗi A — `keep` lọc sai giá trị

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

Nếu SD phát `env="production"`, target bị bỏ. Kiểm tra `discoveredLabels.env`, không sửa ngẫu nhiên biểu thức `up` để che vấn đề.

### Lỗi B — Đổi `__address__` nhầm

```yaml
relabel_configs:
  - target_label: __address__
    replacement: localhost:9100
```

Rule trên **ghi đè địa chỉ scrape cho mọi target** trong job. Nếu Prometheus chạy container, `localhost:9100` là loopback của **container Prometheus**, không phải exporter trên host hoặc Pod khác. Kết quả có thể là nhiều target cùng scrape nhầm một endpoint, dù inventory ban đầu hoàn toàn khác nhau.

Chỉ dùng thay đổi `__address__` khi có kiến trúc proxy/exporter cụ thể, và phải kiểm tra `scrapeUrl` sau relabeling.

### Lỗi C — Đặt `instance` cố định cho nhiều targets

```yaml
relabel_configs:
  - target_label: instance
    replacement: checkout
```

Nếu nhiều target cùng job/env và không còn nhãn nào phân biệt, tên `instance="checkout"` có thể làm mất danh tính riêng của mỗi exporter. Đừng dùng một giá trị nhóm như `service` để thay thế `instance` cho mọi replica. Giữ `instance` đủ phân biệt hoặc bổ sung một nhãn target ổn định, có ý nghĩa và kiểm soát được.

### Lỗi D — Thứ tự các relabel rules bị đảo

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
  - source_labels: [env]
    regex: production
    target_label: env
    replacement: prod
    action: replace
```

Nếu `env="production"`, target bị loại **ở bước keep đầu tiên**; bước replace sau đó không có cơ hội sửa. Quy tắc đúng cần **chuẩn hóa trước, lọc sau**:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: production
    target_label: env
    replacement: prod
    action: replace
  - source_labels: [env]
    regex: prod
    action: keep
```

Khi chỉnh thứ tự, chạy `promtool check config` và thử với labels discovery thực tế; promtool bắt lỗi cú pháp nhưng không tự suy ra ý định vận hành.

### Lỗi E — Nhầm target relabel với metric relabel

| Khai báo | Thời điểm | Tác động |
| --- | --- | --- |
| `relabel_configs` | Trước HTTP scrape | Có thể loại/cập nhật target; ảnh hưởng `up` và việc target xuất hiện |
| `metric_relabel_configs` | Sau HTTP scrape, trước ingest samples | Có thể loại mẫu hoặc sửa nhãn metric, nhưng không chữa target đã bị drop |
| `write_relabel_configs` | Trước khi gửi remote_write | Không làm thay đổi dữ liệu gốc đã ingest cục bộ theo cùng cách |

Nếu `up=1` nhưng metric nghiệp vụ mất, kiểm tra `metric_relabel_configs`. Nếu target không có trong activeTargets, hãy bắt đầu từ discovery và `relabel_configs` thay vì metric relabel.

## 9. Nguồn thay đổi hạ tầng: tìm đúng tầng gốc

### 9.1. File-based service discovery

Một job thường dùng:

```yaml
scrape_configs:
  - job_name: checkout-file
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
        refresh_interval: 30s
```

Khi target không xuất hiện:

1. File mới có khớp glob không? Đường dẫn là bên trong **container/host đang chạy Prometheus**, không phải máy người viết file?
2. JSON/YAML có đúng dạng **mảng target groups** và mỗi `targets` là danh sách `host:port` không?
3. Publisher có ghi dở hoặc rename file sai thư mục không?
4. Quyền đọc, mount và file watcher/refresh có hoạt động không?
5. Target có bị `relabel_configs` loại sau discovery không?

Với file SD, thay danh sách target trong file đã khớp glob **không yêu cầu reload cấu hình chính**; nhưng thay `files`/`refresh_interval` trong `prometheus.yml` thì cần validate và reload theo quy trình.

### 9.2. Kubernetes và Prometheus Operator

Khi service/Pod đổi sau rollout, hãy kiểm tra **role discovery** và metadata mà cấu hình thật sự dùng: `pod`, `service`, `endpoints`, `endpointslice` và nhãn `__meta_kubernetes_*` tương ứng. Không giả định Kubernetes Service tồn tại nghĩa là Prometheus sẽ tự chọn mọi Pod.

Những nguyên nhân phổ biến:

- Pod labels không còn khớp selector của Service hoặc của cấu hình monitor.
- Service không có endpoint sẵn sàng do readiness probe, port name hoặc targetPort sai.
- Namespace/label selector của ServiceMonitor/PodMonitor không còn khớp với cấu hình Prometheus Operator.
- Quyền RBAC không cho phép discovery đọc tài nguyên cần thiết.
- Cấu hình relabeling mới drop target theo namespace, container port, phase hoặc annotation.
- Prometheus scrape container port khác port exporter thật đang lắng nghe.

**Phân biệt:** ServiceMonitor/PodMonitor là custom resources thuộc hệ sinh thái Prometheus Operator; chúng được controller chuyển thành cấu hình scrape. `kubernetes_sd_configs` là cơ chế service discovery gốc của Prometheus. Khi dùng Operator, cần kiểm tra cả **tài nguyên monitor và cấu hình scrape cuối cùng được render**, thay vì coi chúng là cùng một file.

### 9.3. DNS-based discovery

Với `dns_sd_configs`, target còn phụ thuộc bản ghi DNS, loại record, `refresh_interval` và cách ánh xạ địa chỉ/port. Nếu DNS trả nhiều bản ghi hoặc record biến mất trong một cửa sổ cập nhật, tập target có thể đổi dù `prometheus.yml` không đổi.

Kiểm tra resolver **từ môi trường mạng Prometheus**, không chỉ laptop. Phân biệt:

- DNS không trả record mong đợi: lỗi nguồn discovery/TTL.
- DNS trả địa chỉ, nhưng exporter không lắng nghe: target active có thể `up=0`.
- DNS trả nhiều records là chủ đích nhưng inventory lại cộng chúng với static/file SD: có thể tạo duplicate scrape.

### 9.4. Cloud/Consul hoặc nguồn động khác

Với cloud discovery và service registry, xác minh credentials, quyền API, filters/tags/regions, trạng thái đăng ký/heartbeat, endpoint/port được trả và lượng tài nguyên hiện hành. Nếu selector filter thay đổi, discovery có thể trả rỗng mà config vẫn parse đúng. Đánh giá số targets sau relabeling trước khi đổi scrape interval hay TSDB retention.

## 10. Lab tái hiện: thiếu target, drop target, DOWN và scrape trùng

Lab dùng **một Prometheus container và chính endpoint metrics của nó** để tránh phụ thuộc vào exporter thứ ba. Một `static_configs` tự scrape phục vụ chẩn đoán Prometheus, còn một job `file_sd_configs` riêng đọc target file. Hai jobs cùng đọc metrics của Prometheus là **có chủ đích trong lab**; không sao chép nguyên mô hình này vào production nếu không cần.

### 10.1. Tạo thư mục lab

Trên host Linux/macOS hoặc shell tương thích:

```bash
mkdir -p prometheus-target-diagnostics/config
mkdir -p prometheus-target-diagnostics/targets
cd prometheus-target-diagnostics
```

Sau các bước tiếp theo:

```text
prometheus-target-diagnostics/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── targets/
    └── demo.json
```

Trên Windows/Docker Desktop, có thể tạo cấu trúc tương đương bằng File Explorer hoặc PowerShell. Đảm bảo bind mounts chia sẻ đúng thư mục với Linux container.

### 10.2. Cấu hình Prometheus

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: inventory-demo
    metrics_path: /metrics
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/*.json
        refresh_interval: 15s
    relabel_configs:
      - source_labels: [env]
        regex: lab
        action: keep
```

Ở đây, job `inventory-demo` **chỉ giữ targets có `env="lab"`**. Việc dùng `localhost:9090` trong job `prometheus` hợp lệ vì Prometheus tự scrape chính container của nó; trong file SD, địa chỉ `prometheus:9090` là tên Docker Compose service trên cùng network.

### 10.3. File discovery ban đầu

Tạo `targets/demo.json`:

```json
[
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "lab",
      "team": "core"
    }
  }
]
```

Đây là tài liệu dạng **mảng target groups**. Nhãn `team="core"` giúp ta mô phỏng tình huống hai nhóm inventory gán nhãn khác nhau cho cùng endpoint ở bước sau.

### 10.4. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./targets:/etc/prometheus/file_sd:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090

volumes:
  prometheus-data:
```

Tag `prom/prometheus:v3.5.0` chỉ là **phiên bản minh họa để pin image cho lab**, không được hiểu là phiên bản Prometheus mới nhất hoặc bảo đảm còn hỗ trợ tại thời điểm đọc. Với production cần xác minh release notes, security patches và pin digest đã được kiểm tra.

Container mount `./targets` **read-only**, còn người vận hành cập nhật file trên host. Dữ liệu TSDB lưu ở named volume độc lập; thay file SD không cần xóa hay khởi động lại container.

### 10.5. Khởi động và đo trạng thái gốc

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Truy cập từ host: `http://127.0.0.1:9090`. Sau chu kỳ discovery và scrape đầu:

```promql
up{job="inventory-demo"}
```

```promql
count by (job, instance, team) (up{job="inventory-demo"})
```

Kỳ vọng: một target `instance="prometheus:9090"` có `team="core"` và `up=1`. Nếu `up=0`, kiểm tra log, Docker DNS, scrape URL; nếu target không xuất hiện, kiểm tra bind mount, format file và relabel.

### 10.6. Tình huống 1 — Duplicate cùng endpoint nhưng team khác

**Chỉ** thay `targets/demo.json` thành:

```json
[
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "lab",
      "team": "core"
    }
  },
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "lab",
      "team": "shadow"
    }
  }
]
```

Không sửa `prometheus.yml`, không reload. Sau file SD refresh, chạy:

```promql
up{job="inventory-demo"}
```

```promql
count by (job, instance) (up{job="inventory-demo"})
```

```promql
count by (job, instance, team) (up{job="inventory-demo"})
```

Kỳ vọng: hai series `up` phân biệt `team="core"` và `team="shadow"`, cùng `instance="prometheus:9090"`. `count by(job,instance)` sẽ hiển thị số lượng **2** cho cặp job/instance khi cả hai targets được scrape. Cả hai đọc cùng endpoint, nên một dashboard tổng hợp `sum without(team)` trên metric nghiệp vụ có thể đếm **cùng quan sát hai lần**.

Chú ý: vì lab đang scrape **chính Prometheus**, một số metric nội bộ có thể tăng do thêm traffic scrape; không lấy “hai dòng biểu đồ giống hệt từng giá trị” làm tiêu chí. Dùng sự trùng nhau của `scrapeUrl` và khác biệt labels làm bằng chứng chính.

**Khắc phục:** xóa group thừa hoặc sửa publisher inventory, đưa về một nguồn sở hữu nhãn `team`. Trước khi sửa, xác minh đây không phải cấu hình cố ý cho canary/HA.

### 10.7. Tình huống 2 — Target discovered nhưng bị drop

Thay file `targets/demo.json` thành:

```json
[
  {
    "targets": ["prometheus:9090"],
    "labels": {
      "service": "prometheus",
      "env": "production",
      "team": "core"
    }
  }
]
```

`relabel_configs` trong lab chỉ giữ `env="lab"`. Target vì thế bị drop trước scrape. Kiểm tra `/api/v1/targets?state=any` hoặc trang Service Discovery: target có thể xuất hiện trong `droppedTargets` với nhãn ban đầu `env="production"`, nhưng không còn trong activeTargets.

```promql
up{job="inventory-demo"}
```

Kỳ vọng: **không có series `up` hiện hành** cho job này sau khi hệ thống hội tụ; đây **không** phải `up=0`. Self-scrape job `prometheus` độc lập vẫn hoạt động.

**Khắc phục:** xác nhận policy là `lab` hay `production`, chuẩn hóa giá trị nhãn hoặc sửa rule `keep` có kiểm soát. Không đổi relabeling chỉ để làm target xuất hiện nếu nó thuộc môi trường không được phép scrape.

### 10.8. Tình huống 3 — Target active nhưng DOWN

Thay file discovery thành:

```json
[
  {
    "targets": ["missing-exporter:9100"],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "core"
    }
  }
]
```

Target này vượt qua `keep env=lab` và trở thành active, nhưng tên `missing-exporter` **không được khai báo trong Compose lab**. Sau lần scrape thất bại, kỳ vọng:

```promql
up{job="inventory-demo"} == 0
```

Target hiện trong activeTargets với `lastError` mô tả lỗi DNS hoặc kết nối. Nếu máy có cấu hình DNS khác khiến hostname phân giải được, triệu chứng chi tiết có thể khác; quan trọng là target được **giữ lại để scrape** nhưng endpoint **không phục vụ metrics mong đợi**.

**Khắc phục:** sửa địa chỉ/port/exporter hoặc chính sách mạng, không phải đổi retention hay chỉnh TSDB. Không gộp tình huống này với target bị relabel drop.

### 10.9. Tình huống 4 — Target biến mất ngay từ nguồn discovery

Thay file:

```json
[]
```

Đây là một danh sách target groups **rỗng**, hợp lệ về mặt hình dạng file SD nhưng không còn target nào. Sau khi đồng bộ, target inventory-demo biến mất khỏi activeTargets; nó cũng không xuất hiện trong droppedTargets do **nguồn SD không cung cấp nó**.

```promql
up{job="inventory-demo"}
```

Kỳ vọng: vector rỗng (sau xử lý staleness phù hợp), không phải một series `up=0`. Một alert `up{job="inventory-demo"} == 0` **không đủ** phát hiện tình huống inventory rỗng.

**Khắc phục:** kiểm tra tác nhân xuất file SD, quyền ghi, revision inventory, nội dung file/điều kiện lọc và số target kỳ vọng; phục hồi snapshot hợp lệ nếu việc xóa mục tiêu là ngoài dự kiến.

### 10.10. Khôi phục lab

Đặt lại `targets/demo.json` thành nội dung ban đầu chỉ có `prometheus:9090` và `env="lab"`, xác nhận `up=1`, rồi dừng:

```bash
docker compose down
```

Lệnh trên không tự xóa named volume nếu không thêm `--volumes`. Không xóa volume/TSDB trong một môi trường đang giữ dữ liệu quan trọng chỉ để dọn lab.

## 11. Tại sao thay đổi labels có thể giống sự cố “mất target”?

Trên bảng điều khiển, một selector chỉ lọc các series khớp **cặp nhãn và giá trị**. Giả sử trước deploy:

```text
up{job="checkout",service="checkout",env="production",instance="10.0.0.1:8080"} 1
```

Sau khi controller đổi giá trị:

```text
up{job="checkout",service="checkout",env="prod",instance="10.0.0.1:8080"} 1
```

Prometheus vẫn có target active và scrape được, nhưng truy vấn:

```promql
up{job="checkout",env="production"}
```

không còn khớp series mới. Đây là một **lỗi hợp đồng nhãn/query**, không nhất thiết là lỗi discovery. Cần so raw `up{job="checkout"}`, labels sau relabeling, và biến dashboard Grafana.

Tương tự, đổi `job_name` từ `checkout` sang `checkout-v2` khiến tất cả selectors cũ dùng `job="checkout"` không còn khớp. Đừng vội thêm `or vector(0)` để “làm đẹp” biểu đồ: một vector rỗng do mất telemetry khác hoàn toàn giá trị số 0.

### Churn khi IP hoặc Pod UID thay đổi

Sau mỗi rollout, `instance` có thể đổi từ IP/port cũ sang IP/port mới. Lịch sử TSDB của instance cũ còn đến retention; instant queries tập trung ở instance mới. Điều đó có thể là **hành vi hợp lệ** nếu service-level aggregation vẫn ổn và expected replicas được đáp ứng.

Chỉ coi churn là sự cố khi vượt ngân sách, làm query/alert sai hoặc chỉ ra lỗi deployment. Cần phân biệt việc **replica hợp lệ được thay mới** với **đồng thời scrape cả replica cũ và mới lâu hơn mong đợi**.

## 12. Thiết kế kiểm tra duplicate không gây báo động giả

### Trong một job, phát hiện nhiều series `up` có cùng job/instance

```promql
count by (job, instance) (
  up{job="inventory-demo"}
) > 1
```

Biểu thức hữu ích nếu hợp đồng nhãn quy định **mỗi cặp job/instance chỉ có một target**. Nó phát hiện nhiều series `up` vẫn phân biệt bởi nhãn khác như `team`, `env` hoặc `cluster`. Tuy nhiên, nếu định nghĩa `instance` không duy nhất theo thiết kế, rule có thể báo nhầm và cần bổ sung chiều phân biệt.

### Qua nhiều jobs, kiểm tra cùng instance

```promql
count by (instance) (
  up{job=~"checkout-main|checkout-shadow"}
) > 1
```

Đây chỉ là một **tín hiệu điều tra**: hai jobs có thể hợp lệ nếu chúng đo khác endpoints hoặc khác mục đích. `instance` có thể bị relabel hoặc không phản ánh đầy đủ `scrapeUrl`, nên cần đối chiếu API Targets và cấu hình job trước khi xóa.

### Không biến phép tổng hợp thành “cách chữa trùng”

Giả sử endpoint bị scrape hai lần:

```promql
sum by (service) (
  rate(checkout_http_requests_total[5m])
)
```

Nếu hai series khác nhãn nhưng chứa cùng counter gốc, `sum` **đếm hai lần**. Thay bằng `max` hoặc `avg` không phải một giải pháp tổng quát: có thể sai khi các instance thực sự khác nhau, khi Counter reset hoặc traffic lệch. Cách đúng là **sửa nguồn target trùng hoặc xác định canonical scrape stream**, rồi kiểm chứng dashboard, recording/alerting rules và remote storage.

Với nhiều Prometheus HA replicas, deduplication phải được quản lý tại tầng phù hợp của hệ thống truy vấn/lưu trữ tập trung. Không loại target production chỉ dựa trên câu truy vấn `count by(instance)>1` mà không biết danh tính Prometheus replica.

## 13. Cảnh báo: DOWN, mất target kỳ vọng và duplicate

Ba nhóm alert khác nhau cần nguồn thông tin khác nhau.

### 13.1. Target active nhưng scrape DOWN

```yaml
groups:
  - name: discovery-diagnostics
    interval: 30s
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được target checkout"
          description: "Xem target lastError, địa chỉ scrape và mạng."
```

Rule chỉ áp dụng khi còn series `up` của target đang active. Nếu toàn bộ target biến mất khỏi discovery, nó có thể **không firing**.

### 13.2. Số target thấp hơn ngưỡng kỳ vọng

Với lab có yêu cầu **tối thiểu một** active target, ví dụ:

```yaml
groups:
  - name: inventory-presence-lab
    interval: 30s
    rules:
      - alert: InventoryDemoNoActiveTarget
        expr: |
          (count(up{job="inventory-demo"}) or vector(0)) < 1
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Không còn target active cho inventory-demo"
```

`or vector(0)` được dùng **có chủ đích trong phép đếm target** để biểu diễn 0 khi không có `up` nào trong job. Đây không phải lý do để bù zero vô điều kiện cho traffic/latency hoặc error ratio. Trong autoscaling, ngưỡng cố định rất dễ báo giả; phải dùng desired replicas/expected targets từ nguồn sự thật hoặc một ngưỡng tối thiểu có ý nghĩa nghiệp vụ.

### 13.3. So expected target với active target theo nhãn

Giả sử hệ thống inventory **riêng** xuất Gauge:

```text
expected_scrape_target{job="checkout",instance="checkout-a:9100"} 1
expected_scrape_target{job="checkout",instance="checkout-b:9100"} 1
```

Metric trên **không phải built-in của Prometheus**; cần một controller/exporter đáng tin cậy phát nó, duy trì nhãn canonical và quyền truy cập. Khi có dữ liệu expected hiện hành, có thể tìm target kỳ vọng nhưng không có `up`:

```promql
(expected_scrape_target{job="checkout"} == 1)
unless on (job, instance)
up{job="checkout"}
```

`unless` làm phép loại theo matching labels; nó không phân biệt target không discovery với target bị drop. Nếu `up=0` thì series vẫn hiện diện bên phải, nên target **không** xuất hiện trong kết quả `unless`; tình huống DOWN đã do alert `up==0` xử lý.

**Điều kiện quan trọng:** nhãn `job`, `instance` của inventory và Prometheus phải tương thích sau relabeling. Nếu Prometheus thay `instance` thành tên alias mà inventory dùng IP, phép so sẽ báo sai. Với các môi trường autoscaling, bộ expected target phải cập nhật đúng vòng đời Pod/endpoint và có xử lý độ trễ hội tụ.

### 13.4. Cảnh báo duplicate có giới hạn phạm vi

```yaml
groups:
  - name: duplicate-target-lab
    rules:
      - alert: InventoryDemoDuplicateInstance
        expr: |
          count by (job, instance) (
            up{job="inventory-demo"}
          ) > 1
        for: 2m
        labels:
          severity: info
        annotations:
          summary: "Nhiều series up cho cùng job/instance"
          description: "Đối chiếu team/env và scrapeUrl trước khi xử lý."
```

Đây là **bài mẫu cho lab**: một cặp job/instance không được phép có nhiều series `up`. Trong production, hãy review contract của nhãn và trường hợp HA/canary trước khi bật alert để tránh gây báo động giả.

## 14. Kiểm soát cardinality và chi phí TSDB khi target bị nhân đôi

Giả sử một exporter có khoảng **1.200 time series**. Nếu 50 target được scrape một lần:

```text
50 targets × 1.200 series/target = khoảng 60.000 series
```

Nếu do file SD và một job phụ mà cùng 50 endpoints bị scrape lại dưới nhãn `job` khác:

```text
2 × 50 targets × 1.200 series/target
= khoảng 120.000 series
```

Đây là ước lượng giả định. TSDB thực tế còn phụ thuộc metric được xuất, nhãn, classic histogram buckets, trạng thái hoạt động và metric relabeling. Duplicate không chỉ tăng dung lượng: nó có thể nhân **request tới exporter, samples ingest, WAL, memory, chi phí remote_write, số series Grafana phải truy vấn**.

Nếu target trùng chỉ trong cùng scrape pool với **final labels giống hệt nhau**, không mặc định áp phép nhân 2 ở trên; cần kiểm tra target manager có thực sự scrape hai lần hay đã deduplicate.

### Các truy vấn quan sát

```promql
# Số series head của toàn Prometheus.
prometheus_tsdb_head_series
```

```promql
# Mẫu scrape mỗi target của job.
scrape_samples_scraped{job="inventory-demo"}
```

```promql
# Thời gian scrape mỗi target.
scrape_duration_seconds{job="inventory-demo"}
```

```promql
# Có bao nhiêu series của một metric đang hiện diện sau ingest?
count(prometheus_http_requests_total{job="inventory-demo"})
```

`prometheus_tsdb_head_series` là tổng toàn Prometheus, không đo riêng duplicate ở một job. Để truy nguồn, so `activeTargets`, số series theo metric/instance/job và trước–sau đợt deploy. Theo dõi cả **churn** khi nhãn `instance` hoặc metadata thay đổi liên tục, không chỉ số series ở một thời điểm.

## 15. Quy trình thay đổi hạ tầng và kiểm thử trước/sau rollout

Một thay đổi hạ tầng an toàn cần có tiêu chí định lượng chứ không chỉ “deploy thành công”.

### Trước khi triển khai

1. Ghi **expected target inventory**: service, namespace, môi trường, số replica/endpoint và người sở hữu.
2. Chụp **activeTargets** và **droppedTargets**, đối chiếu nhãn trước/sau relabeling.
3. Ghi lại `count(up)`, `sum(up)`, `scrape_samples_scraped`, sample metrics nghiệp vụ và số series.
4. Xem mọi nguồn cấu hình cùng chọn target: `static_configs`, `file_sd_configs`, SD cloud/Kubernetes/DNS và jobs trùng nhau.
5. Review diff của `job_name`, `relabel_configs`, `metric_relabel_configs`, port/path, nhãn `env`/`service`/`instance`.
6. Kiểm tra `promtool check config` và rules khi **cấu hình chính thay đổi**; test logic selectors/alerts ở staging.
7. Chuẩn bị phương án rollback không xóa lịch sử TSDB, không làm hỏng config đang chạy.

### Trong rollout hoặc autoscale

1. Theo dõi target mới vào discovery và target cũ rời discovery với độ trễ hợp lý.
2. Đảm bảo `up=1` cho targets active **sau khi exporter sẵn sàng**; phân biệt lỗi readiness với lỗi selector.
3. Đếm cặp `job/instance` bị nhân đôi và đối chiếu `scrapeUrl`; lưu ý overlapping Pod trong rolling deployment có thể hợp lệ một thời gian.
4. Kiểm tra cả nhãn cuối trong raw series. Một `job` hoặc `env` đổi tên có thể khiến dashboard cũ rỗng.
5. Quan sát tải exporter/Prometheus, scrape duration, cardinality và error rate nghiệp vụ.

### Sau rollout

1. So số **targets được mong đợi** và **targets active** theo service/env/cluster, không so với tổng toàn hệ thống.
2. Xác nhận không còn target cũ bị scrape ngoài ý định sau giai đoạn grace.
3. Không còn duplicate scrape URL ngoài kiến trúc HA/canary đã thiết kế.
4. Recording/alerting rules và Grafana nhận đúng series; label filters còn tương thích.
5. Chỉ đánh dấu hoàn tất khi cả query cấp service và khả năng drill-down theo instance đều đúng.

## 16. Runbook xử lý sự cố theo triệu chứng

| Triệu chứng | Khả năng chính | Bằng chứng | Hành động |
| --- | --- | --- | --- |
| Không thấy target ở active lẫn dropped | Source SD không trả, file không khớp glob, chưa đồng bộ | So inventory, file/CRD/DNS và trạng thái SD | Sửa nguồn/permissions/selector, kiểm tra hội tụ |
| Target ở dropped | `keep/drop` hoặc regex/relabel không khớp | `discoveredLabels` so `relabel_configs` | Sửa quy tắc/nhãn theo policy, test lại |
| Target active, `up=0` | DNS/network/TLS/exporter/timeout | `lastError`, `scrapeUrl`, logs | Chữa kết nối hoặc endpoint |
| Target active, `up=1` nhưng thiếu metric | Metric đổi tên, child chưa khởi tạo, metric relabel drop | Exposition `/metrics` vs PromQL | Sửa instrumentation/metric relabel |
| `count by(job,instance)(up)>1` | Cùng job/instance có nhãn phụ khác nhau | Raw `up`, `team`/`env` và scrapeUrl | Loại bản kê thừa, chuẩn hóa labels |
| Có hai jobs cùng scrape URL | Scrape dư thừa | `scrapePool` và `scrapeUrl` ở API | Chọn canonical job hoặc giữ có chủ đích |
| Hai targets khác nhau có `instance` giống nhau | Relabel `instance` về một giá trị | Final `labels`, source `__address__` | Khôi phục định danh target đủ phân biệt |
| Pod mới không được scrape sau rollout | Service selector, endpoint readiness, ServiceMonitor/PodMonitor, RBAC | Kubernetes resources, discovered labels | Sửa selector/port/RBAC hoặc monitor |
| Target “biến mất” trong Grafana nhưng `up=1` | Dashboard filter vẫn dùng nhãn cũ | So raw `up` với query Grafana | Cập nhật hợp đồng nhãn/query |
| Alert `up==0` không firing khi inventory trống | Không có series `up` để so bằng 0 | `count(up)` và expected inventory | Thêm alert presence dựa expected |
| TSDB head tăng mạnh sau deploy | Duplicate jobs, label churn, thêm targets | `activeTargets`, series/target, head metric | Rà nguồn trùng và cardinality |
| File SD có target mới nhưng không active | File chưa nạp, parse lỗi, bị relabel drop | Logs, mount, watcher, API | Validate và publish atomic, xem dropped |

### Thứ tự thực hiện trong một incident

**Bước 1 — Xác định phạm vi:** một job, một cluster, một service hay toàn bộ Prometheus? Có replica Prometheus nào vẫn thấy target không?

**Bước 2 — So inventory:** target cần tồn tại thật hay đã được autoscaler xóa hợp lệ? Lấy expected targets từ nguồn có thẩm quyền.

**Bước 3 — Kiểm tra discovery:** truy vấn `/api/v1/targets?state=any`, so `discoveredLabels` và `labels`. Nếu không thấy trong cả active/dropped, quay lại SD source.

**Bước 4 — Kiểm tra relabel:** đọc thứ tự `keep/drop/replace`, địa chỉ `__address__` và labels `job/instance/service/env`. Xác định có bị lọc hoặc trùng danh tính không.

**Bước 5 — Kiểm tra scrape:** với target active, xem `up`, `health`, `lastError`, `scrapeUrl`, kết nối từ môi trường Prometheus.

**Bước 6 — Kiểm tra ingest và truy vấn:** `up=1` rồi vẫn mất metric? Đối chiếu `/metrics`, `metric_relabel_configs`, raw PromQL, recording rules và Grafana.

**Bước 7 — So khối lượng:** nếu target trùng, thống kê endpoint scrape lặp, samples, head series, network và remote-write. Không chữa bằng cách tăng retention hay RAM trước khi hiểu nguồn trùng.

**Bước 8 — Khôi phục và phòng ngừa:** sửa nguồn sự thật, validate và rollout có kiểm soát; bổ sung contract nhãn, expected-target alerts, CI và dashboard giám sát discovery.

## 17. Bài tập vận dụng và đáp án gợi ý

### Bài 1 — Phân biệt các kiểu target mất

Một Pod có trong Kubernetes nhưng không có trong `activeTargets`, trong khi `droppedTargets` có record với `env="staging"`. Relabeling chỉ giữ `env="prod"`. Nêu nguyên nhân và cách sửa.

**Đáp án:** discovery đã trả Pod nhưng target bị target relabeling loại do giá trị `env` không khớp. Kiểm tra policy: nếu Pod đúng là staging, **không nên** sửa lọc prod để scrape nó. Nếu là prod nhưng nhãn sai, chuẩn hóa metadata/inventory hoặc mapping trước `keep`. Không xử lý bằng `metric_relabel_configs` vì target chưa được scrape.

### Bài 2 — Vì sao `up=0` không báo khi target bị xóa?

File SD từng khai báo `api-2:9100`, nhưng phiên bản mới của file chỉ còn `api-1:9100`. Alert `up{job="api"} == 0` không firing.

**Đáp án:** `api-2` không còn target active nên không có series `up=0` mới của nó. Cần alert so active targets với expected inventory hoặc expected replica count. Dữ liệu lịch sử có thể còn nhưng không đại diện target hiện hành.

### Bài 3 — Đếm trùng sau thay label team

Một job có hai series:

```text
up{job="api",instance="api:9100",team="core"} 1
up{job="api",instance="api:9100",team="shadow"} 1
```

Hỏi: `count by(job,instance)(up{job="api"})` trả gì và cần làm gì?

**Đáp án:** một phần tử gắn `job="api",instance="api:9100"` có giá trị **2**. Đối chiếu scrape URL và bộ nhãn sau relabel, xác minh có phải cùng exporter được scrape hai lần không. Nếu không có chủ đích, sửa inventory/label mapping thay vì `sum` hoặc `max` tùy tiện trên metrics nghiệp vụ.

### Bài 4 — Dùng `scrapeUrl` để tìm lỗi

Hai target có `instance` khác nhau, nhưng `scrapeUrl` đều là `http://localhost:9100/metrics` sau một rule `replacement: localhost:9100`.

**Đáp án:** rule viết đè `__address__` cho nhiều targets. `localhost` là loopback của tiến trình/container Prometheus, không phải hai exporters. Sửa relabel để giữ địa chỉ scrape dự kiến; kiểm tra `scrapeUrl` và `up` sau sửa.

### Bài 5 — Lỗi “No data” sau đổi `job_name`

Sau deploy, `up{job="checkout"}` rỗng còn `up{job="checkout-v2"}` có giá trị 1. Đây là lỗi gì?

**Đáp án:** selector sử dụng tên job cũ, không nhất thiết mất target. Đổi `job_name` là thay đổi hợp đồng nhãn và danh tính series. Review dashboard/rules, cân nhắc compatibility/migration; không bù zero để che lỗi.

### Bài 6 — Tính tác động duplicate

Một job có 30 targets, mỗi target khoảng 2.000 series. Sau khi thêm job thứ hai scrape đúng các exporter đó dưới nhãn job khác, ước lượng số series nếu không có metric filtering và cả hai jobs hoạt động.

```text
Trước: 30 × 2.000 = 60.000 series
Sau:   2 × 30 × 2.000 = 120.000 series
Tăng:  khoảng 60.000 series
```

**Giải thích:** đây là ước lượng, phụ thuộc bộ metric, label cardinality, scrape/ingest thực tế. Ngoài bộ nhớ/đĩa, kiểm tra chi phí exporter, CPU scrape, WAL, network và việc query cộng cả hai jobs. Nếu là Prometheus HA, quy trình phân biệt bản sao phải nằm ở kiến trúc phù hợp.

### Bài 7 — Thiết kế alert cho autoscaling

Service checkout thay đổi từ 3 đến 15 replicas theo tải. Có nên dùng `count(up{job="checkout"}) < 15` làm alert luôn firing khi ít hơn 15?

**Đáp án:** không. Ngưỡng này tạo báo động giả khi autoscaler giảm hợp lệ. Cần desired replica/endpoint count hoặc tập expected targets từ control plane, có grace period trong rolling update, và alert `up==0` riêng cho target active thất bại scrape.

### Bài 8 — Thứ tự điều tra

Một người đề xuất tăng `--storage.tsdb.retention.time` vì sau rollout một số metrics không hiện diện. Hãy đề xuất đường đi thay thế.

**Đáp án:** kiểm tra expected inventory → source SD → active/dropped targets → relabeling → `up`/`lastError` → exporter `/metrics` → metric relabeling → PromQL/Grafana. Retention chỉ liên quan **thời gian giữ lịch sử**, không khiến một target bị drop quay lại.

## 18. Checklist hoàn tất và nguyên tắc ghi nhớ

Trước khi đóng một incident target trùng/mất sau thay đổi hạ tầng, xác nhận:

- [ ] Có danh sách target **kỳ vọng** từ nguồn sự thật, không chỉ suy từ `up`.
- [ ] Đã phân biệt **không discovered**, **dropped**, **active DOWN**, **active UP nhưng thiếu metric**.
- [ ] Đã so sánh `discoveredLabels`, `labels` và `scrapeUrl` của targets liên quan.
- [ ] Các điều kiện `keep/drop` đúng thứ tự, danh mục giá trị `env/service/namespace` khớp nhau.
- [ ] Không có rule ghi đè `__address__` hoặc `instance` gây trùng endpoint/danh tính ngoài chủ đích.
- [ ] Đã tìm duplicate trong cùng job **và** giữa nhiều jobs/Prometheus replicas nếu liên quan.
- [ ] Không còn aggregator đang cộng hai bản sao của cùng sự kiện ngoài chủ đích.
- [ ] Khi dùng file SD, file hợp lệ, path/glob/mount đúng, cập nhật atomic và hội tụ sau publish.
- [ ] Khi dùng Kubernetes, selector/ports/readiness/RBAC/monitor CRDs đã được rà soát.
- [ ] `up`, metrics nghiệp vụ, recording/alerting rules và dashboard đều trả tín hiệu đúng.
- [ ] Alert phát hiện target DOWN **và** cảnh báo mất target kỳ vọng được thiết kế độc lập.
- [ ] Tác động lên số series, scrape load, WAL, remote storage và Grafana nằm trong ngân sách.
- [ ] Đã ghi lại root cause, diff triển khai, hành động sửa, điều kiện rollback và regression test.

**Thông điệp quan trọng:** sự cố discovery phải được chẩn đoán theo **nguồn target → relabeling → URL scrape → dữ liệu TSDB → truy vấn**. Một target không tồn tại khác với target `up=0`; cùng một endpoint được scrape nhiều lần khác với nhiều replicas hợp lệ; và “No data” trên Grafana không tự chứng minh ứng dụng bị DOWN. Đối chiếu danh sách kỳ vọng với active/dropped targets và hợp đồng nhãn sẽ giúp tìm đúng nguyên nhân, tránh mất alert và giảm chi phí cardinality trong hệ thống Prometheus.
