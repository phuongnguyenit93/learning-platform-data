# Cấu trúc nhóm quy tắc và biểu thức tạo chuỗi dẫn xuất

## 1. Tại sao cần một cấu trúc recording rules rõ ràng?

Trong chương **Quy tắc ghi** của module **OBSERVABILITY_METRICS_PROMETHEUS**, một hệ thống Prometheus thường phải thực hiện đi thực hiện lại những truy vấn tổng hợp đắt tiền: tốc độ request của hàng trăm instances, tỷ lệ lỗi theo route, p95 latency theo service, hoặc mức độ sử dụng tài nguyên theo cluster. Nếu mọi dashboard Grafana và mọi alert cùng chạy các biểu thức dài trên dữ liệu thô, Prometheus sẽ tốn CPU, bộ nhớ và thời gian truy vấn, đặc biệt khi phạm vi truy vấn và cardinality tăng.

**Recording rule** cho phép Prometheus **đánh giá một biểu thức PromQL định kỳ** rồi ghi kết quả thành **những time series mới** trong TSDB. Những chuỗi dẫn xuất này có tên metric riêng, labels riêng và được dashboard, alerting rules hoặc các truy vấn khác đọc như metrics thông thường.

Ví dụ, thay vì Grafana liên tục tính:

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

ta có thể tạo recording rule:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{job="checkout"}[5m])
    )
```

Sau khi rule thực sự được nạp và đánh giá, dashboard chỉ cần:

```promql
job_route:http_requests:rate5m{job="checkout"}
```

Nhưng **đặt tên và viết một biểu thức chưa đủ**. Một recording rule cần thuộc một **group** trong rule file, được tham chiếu từ cấu hình Prometheus, được đánh giá theo lịch, và phải không làm sai nhãn, đơn vị hoặc ngữ nghĩa dữ liệu.

### Bạn sẽ học được

- Viết đúng cấu trúc `rule_files`, `groups`, `name`, `interval`, `rules`, `record`, `expr` và `labels`.
- Phân biệt **recording rules** với **alerting rules**, scrape, exporter và truy vấn trực tiếp.
- Hiểu thời điểm đánh giá, **thứ tự rules trong cùng group**, quan hệ phụ thuộc và độ trễ của một chuỗi dẫn xuất.
- Dự đoán **metric name, labels, số series, timestamp, giá trị, đơn vị** đầu ra từ biểu thức PromQL.
- Thiết kế các rules `rate → sum → ratio/quantile` mà không ghép sai labels hoặc che No data.
- Dựng lab Docker Compose và unit test `promtool test rules`, theo dõi kết quả qua Prometheus API.
- Tổ chức rules an toàn theo tài nguyên, tránh high cardinality, lỗi ghi đè label và phụ thuộc chéo các group.

## 2. Recording rule không phải alerting rule hay scrape job

Ba tầng có trách nhiệm khác nhau:

| Thành phần | Đầu vào | Hành động | Đầu ra |
| --- | --- | --- | --- |
| **Scrape job** | Target từ static/discovery và endpoint `/metrics` | Định kỳ gọi exporter, ingest samples | Metrics gốc như `up`, `http_requests_total` |
| **Recording rule** | Một **instant-vector PromQL expression** được đánh giá tại timestamp của rule | Tính toán và ghi mẫu thành metric mới | `job_route:http_requests:rate5m`, `service:http_error_ratio:rate5m` |
| **Alerting rule** | PromQL trả về các series thỏa điều kiện | Theo dõi pending/firing với `for`, gửi alerts tới Alertmanager khi cấu hình | Trạng thái alerts; các series `ALERTS` liên quan |

Recording rule **không tự gửi cảnh báo** và không thay đổi cách một exporter phát dữ liệu. Một alerting rule có thể đọc **metric dẫn xuất** do recording rule tạo, nhưng vẫn phải hiểu ngữ nghĩa của metric đó, độ trễ đánh giá và tình huống thiếu dữ liệu.

### Sơ đồ luồng dữ liệu

```mermaid
flowchart LR
    SD["Discovery / relabeling"] --> S["Scrape exporter"]
    S --> RAW["TSDB: raw metrics"]
    RAW --> E["Evaluation: recording rules"]
    E --> D["TSDB: derived metrics"]
    D --> G["Grafana dashboards"]
    D --> A["Alerting rules"]
    RAW --> A
    RAW --> G
    A --> AM["Alertmanager"]
```

Các chuỗi dẫn xuất vẫn chịu chính sách **retention**, giới hạn tài nguyên TSDB, labels, staleness và quyền truy vấn giống các metrics khác. Việc có recording rules không có nghĩa Prometheus lưu một bảng SQL materialized view được tính tức thời mỗi khi dữ liệu gốc đổi; rule chỉ chạy theo **lịch đánh giá**.

## 3. Từ `prometheus.yml` tới rule file

Prometheus chỉ biết một rule file khi cấu hình chính khai báo `rule_files` khớp đường dẫn của nó.

Ví dụ `/etc/prometheus/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]
```

Các thuộc tính có vai trò khác nhau:

- `scrape_interval: 15s`: khoảng Prometheus cố thu samples gốc từ một target.
- `evaluation_interval: 30s`: lịch đánh giá rules **mặc định toàn cục** khi group không khai báo interval riêng.
- `rule_files`: các path/glob chỉ tới YAML/YML rule files; không có path hợp lệ thì Prometheus không nạp nhóm quy tắc mong muốn.
- `scrape_configs`: cấu hình targets; một recording rule **không cần có scrape job cùng tên** với rule file, nhưng nguồn dữ liệu phải xuất hiện trong TSDB để expression có input.

> **Phân biệt quan trọng:** một path xuất hiện trong `rule_files` không tự chứng minh mọi rule đã được Prometheus nạp thành công. Sau khi lưu file, cần chạy `promtool`, reload/restart đúng quy trình và xác minh `/api/v1/rules` cùng metrics đánh giá.

### Cấu trúc thư mục gợi ý

```text
/etc/prometheus/
├── prometheus.yml
└── rules/
    ├── checkout.rules.yml
    ├── node-capacity.rules.yml
    └── platform-alerts.rules.yml
```

Đây là **mô hình triển khai**, không phải một yêu cầu cố định của Prometheus. Trong Docker/Kubernetes Operator, chart hoặc custom resource có thể tạo và mount rule files theo đường dẫn khác. Điều quyết định là **đường dẫn mà tiến trình Prometheus thực tế nhìn thấy**.

## 4. Cấu trúc YAML tối thiểu và hoàn chỉnh của một group

Một recording rule **không** phải là một YAML document độc lập chỉ có `record` và `expr`. Nó nằm trong `groups[].rules[]`:

```yaml
groups:
  - name: checkout-http-rates
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{job="checkout"}[5m])
          )

      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{
              job="checkout",
              code=~"5.."
            }[5m])
          )

      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
        labels:
          team: platform
```

Đây là **một rule file hợp lệ về cấu trúc**. Prometheus đọc danh sách `groups`, mỗi group có `name`, lịch `interval` tùy chọn và danh sách `rules`. Mỗi phần tử có `record` sẽ tạo chuỗi dẫn xuất; `expr` định nghĩa cách tính từ nguồn dữ liệu.

**Giả định của ví dụ:** exporter có series `demo_http_requests_total` với labels `job`, `route` và `code`; nguồn đã được scrape thành công. Nếu numerator không có series cho một route, phép chia có thể trả **vector rỗng**, không tự tạo tỷ lệ lỗi bằng 0.

### Giải phẫu YAML

| Vị trí | Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- | --- |
| Cấp file | `groups:` | Có | Danh sách rule groups |
| Trong group | `name:` | Có | Định danh group, phục vụ lịch và trạng thái đánh giá |
| Trong group | `interval:` | Không | Chu kỳ evaluation riêng; nếu bỏ, dùng global `evaluation_interval` |
| Trong group | `rules:` | Có | Danh sách recording và/hoặc alerting rules |
| Trong recording rule | `record:` | Có | **Tên metric kết quả** phải hợp lệ |
| Trong recording rule | `expr:` | Có | **Biểu thức PromQL** được đánh giá tại mỗi chu kỳ |
| Trong recording rule | `labels:` | Không | Nhãn thêm/ghi đè trên samples kết quả |

### Rule file có thể chứa nhiều groups

```yaml
groups:
  - name: checkout-http
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

  - name: node-capacity
    interval: 1m
    rules:
      - record: instance:filesystem_avail_bytes:sum
        expr: sum by (instance) (node_filesystem_avail_bytes)
```

Hai groups có lịch riêng. Các rules **trong cùng group** chạy theo thứ tự định nghĩa; các groups khác nhau có thể được đánh giá **độc lập/đồng thời**, không có cam kết nhóm thứ nhất luôn hoàn tất trước nhóm thứ hai.

## 5. Ý nghĩa của các trường trong `groups[]`

### `name`: danh tính vận hành của group

```yaml
groups:
  - name: checkout-http-rates
```

Tên group nên:

- Diễn đạt phạm vi như `checkout-http-rates`, `node-filesystem-capacity` hoặc `service-latency`.
- Dễ tìm trong trang **Status → Rules** và API `/api/v1/rules`.
- Không gây nhầm lẫn với group khác; khi quản lý nhiều file, hãy tránh lặp name không chủ đích.
- Có mục đích rõ để chủ động chọn interval, limit, ownership và cách chia file.

Tên group **không** tự trở thành nhãn `group` trên metric dẫn xuất. Nếu muốn output có nhãn cụ thể, biểu thức phải giữ nhãn đó hoặc rule dùng `labels` phù hợp.

### `interval`: thời gian chạy định kỳ

```yaml
groups:
  - name: checkout-http-rates
    interval: 30s
```

Group này đánh giá gần mỗi **30 giây** theo scheduler của Prometheus. Không có nghĩa dữ liệu gốc được scrape đúng mỗi 30 giây; nguồn có thể được scrape mỗi 15 giây hoặc interval khác.

Khi group không khai báo `interval`, nó dùng `global.evaluation_interval`.

**Thời điểm đánh giá ≠ thời điểm scrape.** Rule đọc các samples **đã được ingest đủ điều kiện** tại evaluation timestamp. Nếu scraper chậm, output không tự có “mẫu tương lai” mà scraper chưa thu được. Chiến lược xử lý cần cân nhắc scrape timing, ingestion delay và query window.

### Các trường nâng cao cần xem theo phiên bản

Một số phiên bản Prometheus hỗ trợ các tùy chọn bổ sung ở group như:

- `limit`: giới hạn số series mà một recording rule có thể tạo hoặc số alerts trong alerting rule; `0` thường biểu thị không đặt giới hạn.
- `query_offset`: dịch thời điểm đánh giá các rule queries về phía quá khứ để chờ nguồn dữ liệu ghi chậm, với semantics và hỗ trợ phụ thuộc phiên bản.

Không đưa các trường này vào mọi cấu hình một cách máy móc; kiểm tra **cấu hình chính thức của phiên bản đang chạy** và tác động thực tế. `query_offset` không phải cách sửa mất scrape; nó chỉ thay mốc đánh giá và có thể làm dữ liệu dẫn xuất **trễ hơn**.

## 6. Ý nghĩa của `record`, `expr` và `labels` trong từng rule

Một rule:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{job="checkout"}[5m])
    )
  labels:
    owner: observability
```

được hiểu như sau:

1. Prometheus chạy `expr` tại evaluation timestamp của group.
2. Biểu thức trả một **instant vector**; mỗi phần tử có nhãn và giá trị.
3. Với mỗi phần tử hợp lệ, Prometheus tạo sample mang **metric name** bằng `record`, ví dụ `job_route:http_requests:rate5m`.
4. Các nhãn từ kết quả biểu thức được giữ lại, trừ khi rule-level `labels` thêm hoặc ghi đè.
5. Mẫu dẫn xuất được ghi vào TSDB tại evaluation timestamp phù hợp với lịch đánh giá của rule.

Ví dụ nếu biểu thức trả:

```text
{job="checkout",route="/checkout"} 30
{job="checkout",route="/orders"} 15
```

thì khi có `labels: {owner: observability}`, time series kết quả có thể là:

```text
job_route:http_requests:rate5m{job="checkout",route="/checkout",owner="observability"} 30
job_route:http_requests:rate5m{job="checkout",route="/orders",owner="observability"} 15
```

**Một rule có thể sinh nhiều series**. Số lượng output phụ thuộc **cardinality của instant vector trả về**, không phải một series cho mỗi rule.

### `labels` không phải `relabel_configs`

`labels` của recording rule hoạt động **trên kết quả sau PromQL**. Nó không thay đổi labels của metrics gốc được scrape, không thay target discovery và không đồng nghĩa với `metric_relabel_configs` trước ingestion.

Ví dụ:

```yaml
labels:
  env: production
```

sẽ thêm hoặc **ghi đè nhãn `env` của kết quả rule**. Nếu biểu thức đang gộp `staging` và `production` do thiếu `env` trong `sum by`, việc dán nhãn `production` **không làm phép tổng hợp sai trở thành đúng**. Phải định nghĩa phạm vi và labels **trước** khi aggregate.

### Không đặt `record` và `alert` cùng trên một rule

Một phần tử `rules:` phải có một loại hành vi rõ ràng. Một recording rule dùng `record`, một alerting rule dùng `alert` (và có thể có `for`, labels, annotations). Các ví dụ dưới đây dùng **recording rules** làm trọng tâm và chỉ đưa alerting rules vào phần ứng dụng.

## 7. Một group là một đơn vị lịch đánh giá, không phải chỉ là thư mục logic

Trong cùng một group, Prometheus đánh giá **các rules tuần tự theo thứ tự chúng xuất hiện**, với **cùng thời điểm đánh giá được ấn định cho group**.

```yaml
groups:
  - name: checkout-derived-pipeline
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{code=~"5.."}[5m])
          )

      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
```

Thứ tự ở đây **có chủ ý**: hai recording rules đầu tạo metrics `rate5m` rồi rule thứ ba dùng chúng để tính tỷ lệ.

### Những điều cần hiểu về phụ thuộc

- **Trong cùng group:** rule sau có thể tham chiếu các samples vừa được rule trước đó ghi ở cùng evaluation cycle. Đặt rules nguồn trước rules phụ thuộc.
- **Giữa hai groups:** lịch đánh giá và thứ tự hoàn tất **không được bảo đảm**. Nếu group B đọc metric do group A tạo, B có thể thấy giá trị của **lần đánh giá trước** hoặc No data trong chu kỳ khởi tạo.
- **Giữa Prometheus servers:** nếu metric được lấy qua federation/remote write thì còn có độ trễ vận chuyển, staleness và nhãn external. Không coi pipeline đa server là giao dịch tức thời.
- **Không tạo vòng lặp:** rule A dựa vào B rồi B lại dựa vào A, hoặc rule tự tham chiếu metric output của chính nó, rất khó có semantics đúng và dễ tạo dữ liệu phản hồi sai; hãy tổ chức dependency DAG và kiểm thử.

### Sơ đồ phụ thuộc một group

```mermaid
flowchart TD
  RAW["demo_http_requests_total"] --> R["job_route:http_requests:rate5m"]
  RAW --> E["job_route:http_errors:rate5m"]
  R --> Q["job_route:http_error_ratio:rate5m"]
  E --> Q
  Q --> G["Grafana / alerting"]
```

Một group có quá nhiều rules nặng sẽ kéo dài thời gian hoàn tất mỗi lần evaluation. Vì các rules tuần tự, rule nặng phía trước có thể làm mọi rules phía sau chạy trễ và góp phần gây missed iterations. Chia groups theo lịch/tải là hợp lý **nếu** không làm sai ràng buộc dependency.

## 8. Evaluation timestamp, cửa sổ PromQL và thời điểm có dữ liệu

Giả sử:

```text
scrape_interval     = 15s
evaluation_interval = 30s

10:00:00  scrape thành công
10:00:15  scrape thành công
10:00:30  rule group đánh giá tại t=10:00:30
10:00:45  scrape thành công
10:01:00  rule group đánh giá tại t=10:01:00
```

Biểu thức:

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

đọc samples trong cửa sổ 5 phút tính tới **evaluation timestamp** của lần chạy. Kết quả `job_route:http_requests:rate5m` được ghi như một **mẫu mới** tại thời điểm rule chạy, dù các samples input có timestamp scrape riêng.

### 5 phút là gì và không phải gì?

- `[5m]` là **cửa sổ dữ liệu quá khứ** của `rate`.
- `interval: 30s` là **nhịp đánh giá rule**.
- `scrape_interval: 15s` là **nhịp thu dữ liệu gốc**.
- `--query.lookback-delta` liên quan đến lựa chọn sample instant, không thay `[5m]`.
- `for: 2m` là thuộc tính **alerting rule**, không phải recording rule; không có ý nghĩa “ghi sau 2 phút” nếu đặt nhầm.

Các khoảng thời gian này phải được thiết kế phối hợp. Ví dụ cửa sổ `rate[30s]` trên một scrape interval cũng 30 giây có thể thường thiếu ít nhất hai samples do lệch scheduler hoặc mất một lần scrape; đừng coi “đặt interval giống nhau” là bảo đảm dữ liệu đầy đủ.

### Rule lần đầu chạy và khởi tạo

Ngay sau khi Prometheus khởi động, exporter có thể mới chỉ có một scrape sample. `rate(Counter[5m])` thường cần **ít nhất hai samples** trong cửa sổ để cho kết quả; recording rule có thể chưa tạo series ngay. Đây là kết quả hợp lệ của dữ liệu chưa đủ, không nhất thiết là lỗi file YAML.

## 9. Biểu thức `expr` phải tạo được các phần tử dùng làm chuỗi dẫn xuất

Prometheus recording rules làm việc với **kết quả instant vector** tại một evaluation timestamp. Một biểu thức:

```promql
sum by (job, route) (
  rate(demo_http_requests_total[5m])
)
```

trả vector có thể chứa:

```text
{job="checkout",route="/checkout"} 30
{job="checkout",route="/orders"} 15
```

Khi ghi dưới tên `job_route:http_requests:rate5m`, đó là **hai time series khác nhau**, được phân biệt bởi `route`. Ở chu kỳ sau, nếu cả hai tiếp tục có output, Prometheus ghi thêm mẫu mới vào mỗi series cùng danh tính.

### Biểu thức chỉ trả một scalar thì sao?

Trong PromQL, `scalar(3)` hoặc một phép tính số thuần có thể trả kết quả kiểu scalar, không phải một instant vector có labels để recording rule ghi như tập series. Nếu mục đích là tạo một sample constant, dùng một **vector hợp lệ**:

```yaml
groups:
  - name: illustrative-constant
    rules:
      - record: demo_constant
        expr: vector(1)
```

`vector(1)` tạo một phần tử instant vector có giá trị 1 và không có labels bổ sung. **Đây chỉ là ví dụ để phân biệt kiểu kết quả**, không phải một metric thực tế cần ghi liên tục trong production. Việc chuyển kết quả scalar thành vector có thể được dùng có chủ đích, nhưng không có lý do tốt để ghi các hằng số tùy tiện nếu dashboard có thể biểu diễn chúng trực tiếp.

### Hàm `rate` và `increase` tạo đầu ra gì?

```promql
rate(demo_http_requests_total{job="checkout"}[5m])
```

cho từng series Counter một giá trị **events/giây**. Trong khi:

```promql
increase(demo_http_requests_total{job="checkout"}[5m])
```

cho **mức tăng được ngoại suy trong 5 phút**. Hai hàm không cùng đơn vị, dù `increase(C[5m])` về đại số gần `rate(C[5m]) * 300` theo semantics extrapolation.

Nếu ghi:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total[5m])
    )
```

thì tên `rate5m` thể hiện **cửa sổ đầu vào** chứ **không** có nghĩa “đầu ra là tổng số requests trong 5 phút”. Metric dẫn xuất này có giá trị là **requests/giây**.

### Sample không có giá trị không phải sample có giá trị 0

Nếu query `rate(Counter[5m])` không có series vì target biến mất, Counter stale hoặc chỉ có một sample, recording rule không tự tạo một series bằng 0. Quy tắc này cực kỳ quan trọng khi sử dụng derived metrics để tính availability, error budget và SLO.

## 10. Danh tính series: tên metric, bộ labels và trường `labels`

Mỗi sample được ghi dưới danh tính:

```text
__name__="job_route:http_requests:rate5m"
job="checkout"
route="/checkout"
owner="observability"
```

Prometheus xem **metric name + bộ labels** là danh tính time series. Nếu một rule chạy nhiều lần và tạo cùng danh tính, các mẫu tiếp tục được ghi vào series đó ở những timestamps tiếp theo.

### Các nguồn labels đầu ra

| Nguồn | Ví dụ | Ghi chú |
| --- | --- | --- |
| `expr` giữ nguyên labels | `rate(metric[5m])` giữ nhiều nhãn nguồn | Có thể high cardinality |
| `expr` aggregate labels | `sum by(job,route)(...)` | Chỉ giữ các nhãn trong `by` |
| `expr` thay labels | `label_replace(...)` | Cần kiểm chứng matching/collision |
| Rule-level `labels` | `owner: observability` | Thêm/ghi đè sau khi expression có kết quả |
| Recording-rule `record` | `job_route:http_requests:rate5m` | Trở thành **metric name mới**, không phải nhãn nghiệp vụ |

### Tránh ghi đè để che phạm vi sai

Ví dụ nguy hiểm:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (service) (
      rate(demo_http_requests_total[5m])
    )
  labels:
    cluster: production-eu
```

Nếu dữ liệu gốc gồm cả `cluster=production-eu` và `cluster=staging-apac`, `sum by(service)` đã gộp hai cụm thành một. Việc dán nhãn `cluster: production-eu` vào kết quả **không sửa được phép gộp sai** — nó còn gán nhãn production cho tổng không thuần production.

Đúng hơn, giữ `cluster` khi tổng hợp:

```promql
sum by (cluster, service) (
  rate(demo_http_requests_total[5m])
)
```

Sau đó, nếu thật sự cần `labels: owner: observability` làm metadata ổn định, có thể thêm mà không đổi ý nghĩa cluster.

### Label collision

Nếu hai phần tử khác nhau từ `expr` chỉ khác nhãn `region`, rồi rule-level `labels` ghi đè cả hai thành cùng `region="all"`, chúng có thể tạo **cùng output labelset**, làm kết quả không còn danh tính duy nhất hoặc gây lỗi ghi/đánh giá. Đừng dùng `labels` như phép cộng các series; muốn gộp theo region phải dùng `sum by(...)` thích hợp **trước** khi ghi.

## 11. Đặt tên recording metrics có thể đọc được từ biểu thức

Một quy ước hữu ích trong hệ sinh thái Prometheus là:

```text
<phạm-vi-nhãn>:<tên-metric-biến-đổi>:<phép-toán/cửa-sổ>
```

Ví dụ:

| Tên recording metric | Ý nghĩa |
| --- | --- |
| `job_route:http_requests:rate5m` | Tổng request/s theo job+route, rate tính từ cửa sổ 5m |
| `job_route:http_errors:rate5m` | Tổng lỗi/s theo job+route, rate cửa sổ 5m |
| `job_route:http_error_ratio:rate5m` | Errors/requests theo job+route, fraction |
| `job_route:http_latency_bucket:rate5m` | Cumulative bucket rates theo job+route+le |
| `job_route:http_latency_seconds:p95_5m` | p95 latency tính từ histogram 5m, đơn vị giây |
| `instance:filesystem_avail_bytes:sum` | Tổng bytes khả dụng theo instance; chỉ đúng khi phép cộng có ý nghĩa |

Đây là một **quy ước đọc hiểu**, không phải cú pháp bắt buộc duy nhất. Tên `record` phải là **metric name hợp lệ**; dấu hai chấm được phép trong metric name Prometheus và thường dùng để nhận diện **derived/recorded** metrics.

### Không biến tên thành lời nói dối

- Nếu expression đổi từ `rate(C[5m])` sang `rate(C[30m])`, tên `rate5m` trở nên sai.
- Nếu `sum by(job,route)` bị đổi thành `sum by(job)`, tiền tố `job_route` không còn chính xác.
- Nếu output là **fraction** `errors/requests`, đặt hậu tố `_percent` nhưng không nhân 100 sẽ gây nhầm.
- Nếu output là **byte/giây**, không đặt tên như thể nó là tổng bytes.
- Với histogram quantile, `p95` không nói đến **độ chính xác tuyệt đối** của giá trị; nó là estimate từ buckets.

Một tên rõ nghĩa không thay thế tài liệu về labels, nguồn Counter, đơn vị, window, phạm vi và owner.

### Tránh đè lên raw metric

Không ghi:

```yaml
- record: demo_http_requests_total
  expr: sum by(job) (rate(demo_http_requests_total[5m]))
```

vì bạn đang dùng **tên raw Counter** cho một derived **rate**, gây nhập nhằng dữ liệu và có nguy cơ xung đột identity/nguồn. Recording metrics nên có **tên mới**, đúng ngữ nghĩa và dễ phân biệt với exporter metrics.

## 12. Thiết kế rule từ Counter: rate trước sum

Giả sử exporter phát:

```text
demo_http_requests_total{job="checkout",instance="a",route="/checkout",code="200"} 1000
demo_http_requests_total{job="checkout",instance="a",route="/checkout",code="500"}   50
demo_http_requests_total{job="checkout",instance="b",route="/checkout",code="200"}  500
demo_http_requests_total{job="checkout",instance="b",route="/checkout",code="500"}   25
```

Hai instances có thể restart ở các thời điểm khác nhau, khiến các Counters reset độc lập. Vì thế:

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

là cách chuẩn để **rate từng Counter series trước**, rồi mới aggregate qua `instance` và `code` theo `job+route`.

### Vì sao không tổng hợp Counter trước?

Một biểu thức dựa trên việc tổng hợp Counters raw rồi mới tính tốc độ có thể che các resets khi chỉ một instance restart. Hơn nữa, cú pháp `rate(sum(...)[5m])` không hợp lệ nếu đặt range selector trực tiếp sau aggregation mà không dùng subquery.

```promql
# KHÔNG dùng làm mẫu chuẩn cho Counter resets.
rate(
  (sum by (job, route) (demo_http_requests_total))[5m:30s]
)
```

Đây là **subquery hợp lệ về cấu trúc**, nhưng không phải cách đề xuất để đo tổng request/s qua những Counter resets độc lập. Một phép tổng hợp che reset của instance A bằng mức tăng của instance B có thể tạo tốc độ sai.

### Nhãn giữ lại quyết định cardinality của recording metric

| Expression | Cardinality kết quả |
| --- | --- |
| `rate(Counter[5m])` | Theo mọi labels nguồn, có thể rất lớn |
| `sum by(job,route)(rate(Counter[5m]))` | Mỗi cặp job+route một series |
| `sum by(job)(rate(Counter[5m]))` | Mỗi job một series; mất phân rã route |
| `sum(rate(Counter[5m]))` | Một series tổng toàn bộ phạm vi selector nếu có dữ liệu |

Chọn số chiều theo câu hỏi vận hành. Nếu service checkout chạy ở hai clusters `prod-eu` và `prod-apac` có cùng `job="checkout"`, việc chỉ giữ `job,route` sẽ gộp traffic hai clusters. Nếu alert có owner riêng từng cluster, giữ thêm `cluster` trong aggregation.

## 13. Xây chuỗi dẫn xuất nhiều tầng: ratio phải ghép được labels

Giả sử hai rules đầu:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{job="checkout"}[5m])
    )

- record: job_route:http_errors:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{
        job="checkout",code=~"5.."
      }[5m])
    )
```

thì rule thứ ba:

```yaml
- record: job_route:http_error_ratio:rate5m
  expr: |
    job_route:http_errors:rate5m
    /
    job_route:http_requests:rate5m
```

thực hiện **one-to-one vector matching mặc định** theo labels `job`, `route`. Vì cả hai rules nguồn đều `sum by(job,route)`, chúng có cấu trúc nhãn tương thích.

### Khi numerator thiếu, ratio không tự thành 0

Giả sử exporter chỉ phát series `code="500"` khi đã từng có lỗi. Route `/orders` không có một series lỗi 5xx nào, nhưng vẫn có request tổng. Lúc này:

```promql
job_route:http_errors:rate5m
/
job_route:http_requests:rate5m
```

có thể **không có output cho `/orders`**, không phải 0%. Không được dựa vào một dashboard không có cảnh báo để kết luận “không có lỗi”. Có thể khởi tạo các series lỗi Counter với giá trị 0 ở instrumentation hoặc thiết kế fallback **chỉ khi có bằng chứng denominator và telemetry khỏe**.

### Khi denominator bằng 0

Nếu cả numerator và denominator tồn tại nhưng đều bằng 0, phép chia float có thể thành `NaN`. Nếu denominator bằng 0 nhưng numerator dương, kết quả có thể là `+Inf`. Đó là **một trạng thái khác** với vector rỗng do thiếu series.

Với error-rate alert, cần xác định cách xử lý **zero traffic**, **missing telemetry** và Counter resets riêng, không đơn giản ép mọi tình huống về 0.

### Một thay đổi nhãn nhỏ có thể phá toàn bộ pipeline

Nếu recording rule `errors` được thêm `labels: scope: "edge"` trước khi rule `ratio` chạy, còn `requests` không có nhãn `scope`, thì default matching giữa hai recorded vectors **không khớp**. Muốn tính đúng, giữ bộ nhãn thống nhất trên mọi nguồn hoặc chủ động chọn `on(job,route)` sau khi kiểm tra uniqueness.

**Không sửa vector-matching bug bằng `ignoring(scope)` một cách vô điều kiện**; với nhiều scopes, nó có thể tạo duplicate matching keys và dẫn tới lỗi many-to-one.

## 14. Histogram recording rules: giữ `le` khi tính classic quantile

Ví dụ latency histogram cổ điển:

```text
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="0.1",...}
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="0.3",...}
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="1",...}
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="+Inf",...}
```

Một recording rule lưu **bucket rates đã aggregate**:

```yaml
- record: job_route:http_latency_bucket:rate5m
  expr: |
    sum by (job, route, le) (
      rate(
        demo_http_request_duration_seconds_bucket{
          job="checkout"
        }[5m]
      )
    )
```

Vì classic histogram mã hóa bucket boundary bằng label `le`, **không được bỏ `le`** trước khi tính `histogram_quantile`.

Rule downstream:

```yaml
- record: job_route:http_latency_seconds:p95_5m
  expr: |
    histogram_quantile(
      0.95,
      job_route:http_latency_bucket:rate5m
    )
```

Đầu ra là một float **số giây ước lượng p95**, có thể còn labels `job`, `route` nhưng không còn `le`. Nó không phải Counter hoặc một raw histogram, và không khôi phục chính xác quan sát ở bên trong bucket.

### Với native histogram thì khác

Nếu nguồn là **native histogram**, buckets nằm trong một histogram sample thay vì nhiều float series `_bucket{le=...}`. Query phù hợp có thể là:

```promql
histogram_quantile(
  0.95,
  sum by (job, route) (
    rate(demo_http_request_duration_seconds{job="checkout"}[5m])
  )
)
```

Biểu thức này **chỉ có nghĩa khi metric nguồn thực sự chứa native histogram samples** và server/storage hỗ trợ. Không được tự đổi `_bucket` thành tên gốc rồi mong Prometheus phát native histograms.

### Vì sao không lưu quá nhiều quantile recordings?

Nếu đã có recorded bucket rates, dashboard có thể tính p50/p95/p99 tương đối rẻ trên một tập series đã giảm bớt cardinality. Ghi riêng hàng chục percentiles × routes × clusters × windows làm tăng TSDB series và khó quản lý. Chỉ ghi sẵn các quantiles thực sự được nhiều consumers sử dụng hoặc cần nhất quán lịch đánh giá.

## 15. Đặt các rules phụ thuộc trong một group hay chia nhiều groups?

### Lựa chọn A — Cùng một group, thứ tự rõ ràng

```yaml
groups:
  - name: checkout-pipeline
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{code=~"5.."}[5m])
          )

      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
```

**Ưu điểm:** phụ thuộc rõ, một lịch đánh giá, rule sau dùng kết quả đã ghi từ rule trước trong cùng group. **Nhược điểm:** tất cả rules chia sẻ một lịch; một rule chậm ảnh hưởng phần còn lại.

### Lựa chọn B — Hai groups, phù hợp với các nhu cầu độc lập

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

  - name: node-capacity
    interval: 2m
    rules:
      - record: instance:filesystem_avail_bytes:sum
        expr: sum by (instance) (node_filesystem_avail_bytes)
```

Hai nhóm không phụ thuộc nhau, nên chia ra giúp quy định interval và quản lý workload riêng. Đây là cách chia tốt hơn so với tách `checkout-rates` và `checkout-ratios` ra hai groups nếu mục tiêu là ratio đọc các rates của **chính chu kỳ hiện tại**.

### Khi bắt buộc phụ thuộc chéo

Một hệ thống lớn có thể muốn rates group mỗi 30s và SLO group mỗi 1m. Lúc đó cần chấp nhận rằng SLO group có thể dùng sample recording rule của lần evaluation gần nhất, không phải snapshot được cập nhật đúng cùng thời điểm. Thiết kế threshold, query window và latency budget phù hợp, tránh viết tài liệu như thể có thứ tự group toàn cục.

## 16. Giảm cardinality bằng recording rules có kiểm soát

Một rule có thể **giảm số series** do aggregation, nhưng cũng có thể **làm TSDB phình lớn** vì tạo thêm bản sao của dữ liệu có rất nhiều labels.

Ví dụ metric HTTP raw có các chiều:

```text
instances = 20
routes    = 12
methods   = 4
codes     = 6

Tối đa 20 × 12 × 4 × 6 = 5.760 raw series
```

Nếu bạn ghi:

```yaml
- record: demo:http_requests:rate5m
  expr: rate(demo_http_requests_total[5m])
```

thì output vẫn có thể tạo tới **5.760 derived series** (chưa kể các nhãn khác), chỉ khác metric name. Khi nhiều windows cùng được ghi, cardinality tiếp tục tăng.

Thay bằng:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total[5m])
    )
```

nếu đúng câu hỏi nghiệp vụ, sẽ còn khoảng **12 series/job** cho 12 routes trong giả định một job. Đây không phải sự giảm chi phí miễn phí: Prometheus vẫn cần đọc raw series để **đánh giá rule**, và vẫn giữ raw data cho đến retention; lợi ích chủ yếu là downstream queries nhẹ hơn và recording metric có cardinality nhỏ.

### Ba dạng nguy cơ khác

1. **Labels động** như `user_id`, `request_id`, raw URL chứa order ID hoặc trace ID: mỗi tổ hợp nhãn tạo identity riêng và có thể bùng nổ chuỗi cả ở raw lẫn recorded output.
2. **Duplicate source streams**: hai jobs scrape cùng exporter hoặc hai Prometheus HA replicas được query qua backend không deduplicate; `sum` có thể đếm trùng trước khi ghi.
3. **Gộp sai scope**: giảm cardinality bằng `sum by(service)` có thể trộn production/staging hoặc nhiều clusters có cùng service name. “Ít series hơn” không đồng nghĩa metric đúng.

### Dùng `limit` như giới hạn an toàn, không phải bộ lọc dữ liệu

Một group trong phiên bản Prometheus hỗ trợ có thể đặt:

```yaml
groups:
  - name: checkout-cardinality-guard
    interval: 30s
    limit: 2000
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total[5m])
          )
```

`limit` giới hạn số series/alerts mà một rule có thể sinh theo semantics của phiên bản hỗ trợ; nếu vượt, rule có thể **đánh giá thất bại** thay vì “lấy 2.000 series đầu tiên”. Không xem nó là cơ chế sampling công bằng hay thay thế cho label/cardinality design. Cần alert trên rule evaluation failures.

## 17. No data, zero, NaN và staleness của chuỗi dẫn xuất

Giả sử recording rule:

```yaml
- record: service:http_error_ratio:rate5m
  expr: |
    sum by (service) (
      rate(demo_http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(demo_http_requests_total[5m])
    )
```

Xét các trạng thái:

| Trạng thái dữ liệu gốc | Kết quả biểu thức | Hành vi recording rule cần hiểu |
| --- | --- | --- |
| Có errors và requests | Một float ratio | Ghi sample tương ứng |
| Error Counter có series 0 hợp lệ | Tử số có rate=0 | Có thể ghi ratio=0 nếu denominator dương |
| Không có error series nào cho service | Numerator rỗng | Ratio có thể rỗng, **không tự ghi 0** |
| Requests tồn tại nhưng tổng rate=0 | Denominator 0 | Có thể sinh `NaN`/`Inf`, không phải ratio đáng tin |
| Target scrape lỗi hoặc bị gỡ | Instant metric có thể stale | Rule output có thể biến mất; range rate còn đọc mẫu cũ một thời gian |
| Query bị parse/execution error | Evaluation thất bại | Không coi rule thành công; kiểm tra health/error metrics |

### Một recording metric không còn sample mới

Khi một rule từng tạo series nhưng biểu thức lần sau không trả series đó, Prometheus xử lý staleness theo semantics của recording rules. **Lịch sử mẫu cũ vẫn có thể được đọc** bằng range queries trong retention, nhưng instant query có thể không còn series hiện hành. Không dùng `last_over_time(recorded_metric[1h])` rồi tuyên bố metric vẫn được cập nhật.

### Quan hệ với alerting rules

Một alert:

```promql
service:http_error_ratio:rate5m > 0.05
```

không firing nếu không có series đầu vào. Vì thế cần **các alert dữ liệu nguồn/scrape/inventory riêng** chứ không coi vắng cảnh báo lỗi là service khỏe.

### Recording rule không “backfill” lịch sử

Khi bạn thêm một recording rule hôm nay, Prometheus **không tự chạy lại toàn bộ các đánh giá lịch sử** của một tháng trước và tạo đầy đủ time series trong quá khứ. Rule tạo mẫu từ các lần evaluation sau khi được nạp. Backfill lịch sử, nếu thật sự cần, là một workflow quản trị riêng có yêu cầu tương thích TSDB và kiểm tra dữ liệu, không nằm trong hành vi mặc định của `rule_files`.

## 18. Lab tự chứa: nguồn HTTP metrics và một nhóm recording rules nhiều tầng

Lab dùng Docker Compose chạy:

1. Một **Python exporter** tự tạo, phát các Counters HTTP và classic latency histogram.
2. Một **Prometheus** scrape exporter và đánh giá recording rules.
3. Một rule file gồm các phép tính `rate → aggregate → ratio/p95` và một alert tham chiếu derived metric.
4. Một unit-test file của `promtool` để kiểm tra output mà không cần ngồi chờ tích lũy đủ traffic thực.

Để phép toán dễ giải thích, exporter mô phỏng hai workers `a`/`b` bên trong **cùng một HTTP endpoint**. Các workers là **nhãn mô phỏng** trong metrics; không phải hai Docker containers, Pod hoặc active targets độc lập.

### Phân phối Counter rates mong đợi

| Route | Worker | HTTP code | Requests/giây |
| --- | --- | --- | ---: |
| `/checkout` | a | 200 | 18 |
| `/checkout` | a | 500 | 2 |
| `/checkout` | b | 200 | 9 |
| `/checkout` | b | 500 | 1 |
| `/orders` | a | 200 | 10 |
| `/orders` | a | 500 | 0 |
| `/orders` | b | 200 | 5 |
| `/orders` | b | 500 | 0 |

Như vậy:

```text
/checkout:
  total rate = 18 + 2 + 9 + 1 = 30 requests/s
  5xx rate  = 2 + 1          =  3 errors/s
  ratio     = 3 / 30         =  0.10 (10%)

/orders:
  total rate = 10 + 0 + 5 + 0 = 15 requests/s
  5xx rate  = 0
  ratio     = 0 / 15          = 0 (0%)
```

Đặc biệt, lab **phát Counter lỗi 500 với giá trị 0** cho route `/orders`. Nhờ vậy route này có **numerator hợp lệ là 0** chứ không phải thiếu series 5xx. Đây là một phần của data contract giả lập; nhiều client libraries production chỉ tạo series sau khi xảy ra sự kiện đầu tiên, nên phải xem logic initialization của nguồn thật.

### 18.1. Cây thư mục trong môi trường thực hành

Với Linux/macOS hoặc terminal POSIX có Docker Compose:

```bash
mkdir -p prometheus-recording-lab/config
mkdir -p prometheus-recording-lab/exporter
mkdir -p prometheus-recording-lab/rules
mkdir -p prometheus-recording-lab/tests
cd prometheus-recording-lab
```

Cây file:

```text
prometheus-recording-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── exporter/
│   └── exporter.py
├── rules/
│   └── checkout.rules.yml
└── tests/
    └── checkout.test.yml
```

Trong bài này, tất cả các file trên là **ví dụ để người học tự tạo trong một thư mục lab riêng**. Worker không tạo chúng trên máy của bạn; chỉ file Markdown bài học được giao mới được chỉnh sửa.

### 18.2. Exporter Python tạo Counter và classic histogram

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import inf, isinf
from time import monotonic

STARTED = monotonic()

# (route, worker, code, requests per second)
HTTP_RATES = [
    ("/checkout", "a", "200", 18),
    ("/checkout", "a", "500", 2),
    ("/checkout", "b", "200", 9),
    ("/checkout", "b", "500", 1),
    ("/orders", "a", "200", 10),
    ("/orders", "a", "500", 0),
    ("/orders", "b", "200", 5),
    ("/orders", "b", "500", 0),
]

# Each row represents duration and observations per second.
# Total histogram observations must match HTTP_RATES for that route/worker.
LATENCIES = {
    ("/checkout", "a"): [(0.08, 12), (0.25, 7), (0.85, 1)],
    ("/checkout", "b"): [(0.08, 5), (0.25, 4), (0.85, 1)],
    ("/orders", "a"): [(0.08, 7), (0.25, 3)],
    ("/orders", "b"): [(0.08, 4), (0.25, 1)],
}

BUCKETS = [0.1, 0.3, 0.5, 1.0, inf]


def http_counter_lines(elapsed: float):
    name = "demo_http_requests_total"
    out = [
        "# HELP demo_http_requests_total Synthetic HTTP request count.",
        "# TYPE demo_http_requests_total counter",
    ]
    for route, worker, code, per_second in HTTP_RATES:
        labels = (
            f'service="checkout",route="{route}",'
            f'worker="{worker}",code="{code}"'
        )
        value = int(elapsed * per_second)
        out.append(f"{name}{{{labels}}} {value}")
    return out


def latency_histogram_lines(elapsed: float):
    name = "demo_http_request_duration_seconds"
    out = [
        "# HELP demo_http_request_duration_seconds Synthetic latency in seconds.",
        "# TYPE demo_http_request_duration_seconds histogram",
    ]
    for (route, worker), distribution in LATENCIES.items():
        labels = f'service="checkout",route="{route}",worker="{worker}"'
        count = sum(weight for _, weight in distribution)
        duration_sum = sum(
            duration * weight for duration, weight in distribution
        )

        for upper in BUCKETS:
            inclusive = sum(
                weight for duration, weight in distribution
                if duration <= upper
            )
            bound = "+Inf" if isinf(upper) else f"{upper:g}"
            out.append(
                f'{name}_bucket{{{labels},le="{bound}"}} '
                f"{int(elapsed * inclusive)}"
            )

        out.append(f"{name}_sum{{{labels}}} {elapsed * duration_sum:.6f}")
        out.append(f"{name}_count{{{labels}}} {int(elapsed * count)}")
    return out


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        elapsed = max(0, monotonic() - STARTED)
        lines = http_counter_lines(elapsed)
        lines += latency_histogram_lines(elapsed)
        data = ("\n".join(lines) + "\n").encode("utf-8")

        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Trong mã:

- Các Counter tăng theo **elapsed seconds**, rồi được ghi thành số nguyên. Vì vậy rates được kỳ vọng xấp xỉ các số trong bảng sau khi có đủ mẫu.
- Bucket counters `_bucket` là **cumulative theo `le`**; `_count` bằng bucket `+Inf` với mỗi route/worker.
- `_sum` có đơn vị giây cộng dồn của durations, không phải p95.
- Nhãn `worker` là một chiều giả lập có cardinality kiểm soát; recording rule sẽ cố ý **bỏ** nó để đưa về cấp route.
- Khi exporter process restart, Counters reset; `rate` trên từng raw series có thể xử lý reset, miễn có đủ mẫu trong cửa sổ.

**Cảnh báo:** đây là chương trình lab không có TLS, authentication, production readiness hoặc control-plane policy. Không publish ra Internet và không coi số liệu mô phỏng là traffic thực.

### 18.3. Cấu hình Prometheus và đường dẫn rule file

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: checkout
    metrics_path: /metrics
    scrape_interval: 10s
    static_configs:
      - targets: ["checkout-exporter:8000"]
        labels:
          env: lab
```

Job `checkout` tự động gắn `job="checkout"` và `instance="checkout-exporter:8000"` vào raw metrics, còn `env="lab"` đến từ static target labels. Các raw metrics cũng có `service/route/worker/code` từ exporter.

Quy tắc trong lab chủ động aggregate theo **`job,route`**, vì vậy output **không tự giữ** `instance,env,service,worker,code` trừ khi các trường ấy được thêm ở tầng rule-level labels. Đây là lựa chọn để tập trung vào semantics per route trên một job đơn.

### 18.4. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  checkout-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - ./tests:/etc/prometheus/tests:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - checkout-exporter

volumes:
  prometheus-data:
```

Image tags là **ví dụ có pin phiên bản cho lab**, không phải tuyên bố phiên bản mới nhất hay bảo đảm hỗ trợ bảo mật vô hạn. Với production cần đối chiếu release notes, registry security patches và lựa chọn pin digest theo policy.

Port Prometheus chỉ bind vào loopback của host; exporter không publish host port. Trong Compose network, Prometheus truy cập exporter bằng service name `checkout-exporter`. `depends_on` chỉ sắp xếp thứ tự tạo container, **không bảo đảm ứng dụng đã ready**.

## 19. Rule file của lab: từ raw Counter đến ratio và p95

Tạo `rules/checkout.rules.yml`:

```yaml
groups:
  - name: checkout-recording-and-alerts
    interval: 30s
    rules:
      # 1. Requests per second, per job and route.
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(
              demo_http_requests_total{job="checkout"}[5m]
            )
          )

      # 2. 5xx events per second, same output labels as requests.
      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(
              demo_http_requests_total{
                job="checkout",code=~"5.."
              }[5m]
            )
          )

      # 3. Ratio depends on the first two rules in the same group.
      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
        labels:
          team: platform

      # 4. Classic histogram bucket rates; preserve le.
      - record: job_route:http_latency_bucket:rate5m
        expr: |
          sum by (job, route, le) (
            rate(
              demo_http_request_duration_seconds_bucket{
                job="checkout"
              }[5m]
            )
          )

      # 5. Estimate p95 from the previously recorded bucket rates.
      - record: job_route:http_latency_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            job_route:http_latency_bucket:rate5m
          )
        labels:
          team: platform

      # 6. Alerting rule consumes the derived ratio.
      - alert: CheckoutErrorRatioTooHigh
        expr: |
          job_route:http_error_ratio:rate5m{
            job="checkout",
            route="/checkout"
          } > 0.05
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Checkout error ratio vượt 5% trong lab"
          description: "Kiểm tra raw Counters và group evaluation."
```

### Đọc cấu trúc từ trên xuống

| Thứ tự | Rule | Input | Output |
| ---: | --- | --- | --- |
| 1 | `job_route:http_requests:rate5m` | Raw Counter nhiều workers/codes | Requests/giây theo job+route |
| 2 | `job_route:http_errors:rate5m` | Raw Counter chỉ code 5xx | 5xx/giây theo job+route |
| 3 | `job_route:http_error_ratio:rate5m` | Hai recorded rates phía trên | Fraction 0–1 theo job+route, thêm label team |
| 4 | `job_route:http_latency_bucket:rate5m` | Raw classic buckets | Bucket rate theo job+route+le |
| 5 | `job_route:http_latency_seconds:p95_5m` | Recorded bucket rates | p95 ước lượng, đơn vị seconds, thêm label team |
| 6 | `CheckoutErrorRatioTooHigh` | Recorded error ratio | Alert trạng thái pending/firing |

**Điểm chủ đạo:** group **thực thi tuần tự** nên ratio rule nằm **sau** rates, p95 rule nằm **sau** recorded buckets. Rule-level `labels: team: platform` chỉ được thêm vào **kết quả ratio/p95**, không phá vector matching của hai rate rules đầu.

### Dự đoán kết quả định lượng

Sau khi đủ samples và scheduler chạy:

```text
job_route:http_requests:rate5m{job="checkout",route="/checkout"}  ~30
job_route:http_requests:rate5m{job="checkout",route="/orders"}    ~15

job_route:http_errors:rate5m{job="checkout",route="/checkout"}    ~3
job_route:http_errors:rate5m{job="checkout",route="/orders"}      0

job_route:http_error_ratio:rate5m{
  job="checkout",route="/checkout",team="platform"
}  ~0.10

job_route:http_error_ratio:rate5m{
  job="checkout",route="/orders",team="platform"
}  0
```

Chỉ số `rate` có thể hơi lệch so với số nguyên do thời điểm scrape, Counter làm tròn, extrapolation và startup. `p95` là **ước lượng từ buckets**, không phải duration thật của một request cụ thể. Trong histogram mô phỏng, route checkout có 30 observations/giây; các bucket tổng có ≤0,3s = 28/s, ≤0,5s = 28/s và ≤1s = 30/s, nên p95 nội suy khoảng **0,625s** với bucket layout đó.

### Vì sao output không còn `worker`, `code` hoặc `instance`?

Các rules rate dùng `sum by(job,route)`, gộp mọi worker/code/instance trong phạm vi selector. Đó là chủ đích của metric cấp route. Nếu muốn phát hiện lỗi riêng từng worker, cần một rule khác hoặc giữ thêm `worker` trong `by`, kèm đánh giá cardinality.

## 20. Khởi động lab và kiểm tra việc nạp rules

Đứng tại thư mục `prometheus-recording-lab` đã tạo đủ files:

```bash
# Validate Compose model.
docker compose config

# Validate Prometheus config AND referenced rule files.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

# Validate the specific rule file.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/checkout.rules.yml

# Start exporter and Prometheus.
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Mở `http://127.0.0.1:9090`:

- **Status → Targets:** job `checkout` đạt UP sau exporter ready.
- **Status → Rules:** thấy group `checkout-recording-and-alerts`, 5 recording rules và 1 alert.
- **Query UI:** chạy raw metric trước, sau đó tìm recording metric mới.

Kiểm tra bằng HTTP API:

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

Đầu ra API cần được kiểm tra theo `status` và `data.groups`, không chỉ đọc HTTP status 200 rồi khẳng định rules đã chạy thành công. Khi mới khởi động, một số recording metrics có thể chưa xuất hiện vì cần **hai samples trong cửa sổ `rate[5m]`** và ít nhất một lần đánh giá group tiếp theo.

### Truy vấn đầu ra sau khi ổn định

```promql
up{job="checkout"}
```

```promql
job_route:http_requests:rate5m{job="checkout"}
```

```promql
job_route:http_errors:rate5m{job="checkout"}
```

```promql
job_route:http_error_ratio:rate5m{job="checkout",team="platform"}
```

```promql
job_route:http_latency_bucket:rate5m{job="checkout",le="+Inf"}
```

```promql
job_route:http_latency_seconds:p95_5m{job="checkout"}
```

Kỳ vọng `/checkout` error ratio xấp xỉ 10% và `/orders` bằng 0%; alert `CheckoutErrorRatioTooHigh` có thể chuyển từ **pending** sang **firing** nếu các lần đánh giá tiếp tục trả ratio >5% đủ `for: 1m`.

**Lưu ý:** một alert đang firing trong Prometheus **không** có nghĩa notification đã được gửi. Muốn nhận thông báo cần cấu hình Alertmanager, receiver, routing và kiểm thử quy trình gửi; lab này cố ý tập trung vào rule evaluation.

## 21. Unit test recording rules bằng `promtool test rules`

`promtool check rules` kiểm tra **cú pháp/định dạng** nhưng không chứng minh tỷ lệ lỗi, đơn vị, labels hoặc thứ tự phụ thuộc đúng. Để kiểm thử semantics trên **dữ liệu đã biết**, sử dụng `promtool test rules` với các series giả lập và kết quả mong đợi.

### 21.1. Tạo `tests/checkout.test.yml`

```yaml
rule_files:
  - /etc/prometheus/rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      # /checkout worker a: 18 successful + 2 failed requests/s.
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="a",code="200"}'
        values: '0 1080 2160 3240 4320 5400 6480'
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="a",code="500"}'
        values: '0 120 240 360 480 600 720'

      # /checkout worker b: 9 successful + 1 failed requests/s.
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="b",code="200"}'
        values: '0 540 1080 1620 2160 2700 3240'
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="b",code="500"}'
        values: '0 60 120 180 240 300 360'

      # /orders deliberately has an initialized zero-error Counter.
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="a",code="200"}'
        values: '0 600 1200 1800 2400 3000 3600'
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="a",code="500"}'
        values: '0 0 0 0 0 0 0'
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="b",code="200"}'
        values: '0 300 600 900 1200 1500 1800'
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="b",code="500"}'
        values: '0 0 0 0 0 0 0'

    promql_expr_test:
      - expr: 'job_route:http_requests:rate5m{job="checkout",route="/checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_requests:rate5m{job="checkout",route="/checkout"}'
            value: 30

      - expr: 'job_route:http_requests:rate5m{job="checkout",route="/orders"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_requests:rate5m{job="checkout",route="/orders"}'
            value: 15

      - expr: 'job_route:http_errors:rate5m{job="checkout",route="/checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_errors:rate5m{job="checkout",route="/checkout"}'
            value: 3

      - expr: 'job_route:http_errors:rate5m{job="checkout",route="/orders"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_errors:rate5m{job="checkout",route="/orders"}'
            value: 0

      - expr: 'job_route:http_error_ratio:rate5m{job="checkout",route="/checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_error_ratio:rate5m{job="checkout",route="/checkout",team="platform"}'
            value: 0.1

      - expr: 'job_route:http_error_ratio:rate5m{job="checkout",route="/orders"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_error_ratio:rate5m{job="checkout",route="/orders",team="platform"}'
            value: 0
```

**Điểm quan trọng:** các input series tăng đều ở mỗi bước 1 phút. Tại 6 phút, `rate(...[5m])` có đủ samples cho từng Counter. Rule `ratio` ở cùng group được đánh giá sau hai recorded rates, vì vậy test kiểm tra **cả phép tính và quan hệ phụ thuộc**.

### 21.2. Chạy test trong đúng container/mount

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/tests/checkout.test.yml
```

Khi PASS, `promtool` xác nhận các output đã khai báo phù hợp với dữ liệu thử nghiệm theo semantics của Prometheus trong image đó. Nếu FAIL, hãy đọc **khác biệt giữa expected và actual samples**, đặc biệt labels của `team`, giá trị rate, số series và thứ tự khai báo recording rules.

**Giới hạn unit test:** nó không kiểm tra target discovery, network, scrape path, Docker ports hoặc hiệu năng production. Với rule p95, file test trên **chưa cung cấp histogram input series**, nên nó chưa kiểm chứng p95 latency. Muốn kiểm tra rule histogram, thêm classic bucket input_series đủ `le` và expected quantiles; không báo cáo rằng cả toàn bộ pipeline đã được kiểm thử toán học chỉ vì test ratio PASS.

### 21.3. Thử cố ý thay đổi thứ tự rule

Trong bản copy của file lab, đặt rule `job_route:http_error_ratio:rate5m` **trước** hai rates, rồi chạy lại `promtool test rules`. Kỳ vọng unit test tại thời điểm đánh giá có thể không còn thỏa expected vì dependency được nạp sai thứ tự trong cùng group.

**Không thực hiện sửa sai này trên production**. Khôi phục thứ tự rates trước ratio sau khi hoàn tất thử nghiệm. Trong một số chu kỳ về sau, ratio có thể nhìn thấy samples rate của lần evaluation **trước**; đó càng là lý do test cần ghi nhận chính xác các timestamp và mối quan hệ dependency, không chỉ nhìn thấy “một số nào đó”.

### 21.4. Bổ sung test alert nếu cần

Ngoài `promql_expr_test`, `promtool test rules` hỗ trợ `alert_rule_test` với `eval_time` và expected alerts/labels/annotations theo cú pháp của phiên bản được cài. Nếu module có STEP tạo Quiz/Case Study riêng, vẫn nên duy trì **unit tests của recording rules** trong repo vận hành của đội, không dựa vào câu trả lời lý thuyết để thay kiểm chứng pipeline.

## 22. Nạp lại rule files an toàn: validate → reload → verify

Khi thay `rule_files` hoặc nội dung rule file, cần phân biệt:

- **Đã lưu file** trên host hoặc Git.
- **Prometheus container nhìn thấy đúng file** qua mount/bundle/operator.
- **Config/rules đã vượt qua validation**.
- **Prometheus đã reload/restart thành công**.
- **Group đã đánh giá** và tạo series mới với labels/giá trị kỳ vọng.

Chỉ khi các bước trên hoàn chỉnh mới coi thay đổi recording rules đã có hiệu lực.

### 22.1. Kiểm tra trước khi áp dụng

Trong lab:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/checkout.rules.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/tests/checkout.test.yml
```

Các lệnh trên không **bảo đảm** targets thực còn hoạt động hoặc PromQL có dữ liệu ở production. Chúng chỉ kiểm tra các khía cạnh cấu hình và logic có test đã định nghĩa.

### 22.2. Cơ chế reload

Prometheus hỗ trợ yêu cầu reload cấu hình bằng các cơ chế vận hành phù hợp:

- **SIGHUP** tới tiến trình Prometheus trên hệ thống có cơ chế signal thích hợp.
- **HTTP POST `/-/reload`** nếu server có bật `--web.enable-lifecycle` và endpoint được bảo vệ trong phạm vi cho phép.
- **Restart/rollout** theo công cụ triển khai (systemd, Docker Compose, Prometheus Operator hoặc GitOps) khi phù hợp.

Compose lab ở mục 18 **không bật `--web.enable-lifecycle`**, nên đừng chạy HTTP reload và kỳ vọng nó hoạt động. Trong môi trường lab cô lập, khi thêm một config/mount mới có thể tái tạo service:

```bash
docker compose up -d --force-recreate prometheus
```

Trong production, không tự bật lifecycle HTTP endpoint công khai hoặc restart khi chưa xét tính sẵn sàng HA, rule evaluation continuity, Alertmanager notifications và tác động tới truy vấn. Mọi reload phải theo chính sách của đội.

### 22.3. Xác minh sau nạp

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

`/api/v1/status/config` giúp kiểm tra cấu hình Prometheus đã nạp (có thể cần quyền truy cập API ở môi trường tổ chức). Để xác nhận nội dung rule cụ thể, dùng `/api/v1/rules` và so tên group, tên recording/alert rules, `query`, health và thời điểm/chi phí đánh giá khi API trả các trường tương ứng.

Tiếp theo query output:

```promql
job_route:http_error_ratio:rate5m{job="checkout",team="platform"}
```

Một rule xuất hiện trong API chưa chứng minh nó **đã từng ghi sample**. Nó có thể đang chờ tick đầu, thiếu input, bị lỗi evaluation hoặc output vector rỗng.

### 22.4. Rollback

Nếu thay đổi làm tăng rule evaluation failures, tạo quá nhiều series hoặc sai labels:

1. Giữ bản cấu hình/rules đã triển khai thành công trước đó theo quy trình version control.
2. Khôi phục đúng revision và mounts, validate lại.
3. Reload/rollout an toàn, xác minh rule groups và outputs.
4. Kiểm tra các chuỗi dẫn xuất mới/sai còn được lưu trong lịch sử TSDB đến retention; rollback **không** xóa các samples đã ghi trong thời gian cấu hình lỗi.
5. Điều tra dashboard/alerts bị ảnh hưởng và cập nhật regression tests.

Không cố “sửa lỗi query” bằng cách xóa WAL hoặc toàn bộ TSDB. Đó là thao tác rủi ro cao và không liên quan trực tiếp tới vấn đề group/rule YAML.

## 23. Giám sát sức khỏe và chi phí của rule evaluation

Rule engine cũng phải được giám sát như một workload. Một group có interval 30s nhưng mất 35s để hoàn tất có thể **bỏ lỡ chu kỳ đánh giá**, tạo lag và ảnh hưởng dashboards/alerts.

Các metrics tự giám sát của Prometheus thường dùng:

```promql
# Có rule evaluations thất bại trong 10 phút không?
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
# Có những lần evaluation group bị bỏ lỡ?
increase(prometheus_rule_group_iterations_missed_total[10m])
```

```promql
# Group chạy mất bao lâu cho lần đánh giá gần nhất?
prometheus_rule_group_last_duration_seconds
```

```promql
# Interval được cấu hình cho group (nếu metric có trong version).
prometheus_rule_group_interval_seconds
```

Bạn có thể so:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

**Điều kiện:** hai metrics có matching labels ở Prometheus đang chạy, và group metrics được xuất bởi phiên bản đó. Nếu không matching, query rỗng không tự chứng minh group không có áp lực; kiểm tra raw metrics/labels trước.

### Các dấu hiệu cần cảnh giác

| Dấu hiệu | Rủi ro | Điều tra |
| --- | --- | --- |
| Rule health=bad qua API | Query lỗi, duplicate series, limit exceeded | Error message, query labels, PromQL semantics |
| Evaluation failures tăng | Derived metric không được tạo đều | `prometheus_rule_evaluation_failures_total`, logs |
| Missed iterations tăng | Group quá nặng hoặc scheduler quá tải | Group duration, interval, engine load |
| Duration gần interval | Thiếu headroom cho scrape/query workload | Tối ưu aggregation, tách groups độc lập, recording pipeline |
| Derived cardinality tăng nhanh | Nhãn mới/route động/owner thay đổi | `count`, `count by`, TSDB series, top labels |
| Derived output stale | Input mất hoặc rule không còn trả series | `up`, raw metric, instant/range query |
| Dashboard thấy số cũ | Rule interval, Grafana reducer, stale data | Timestamp of series, rule last evaluation |
| Rules có mặt nhưng không có samples | Chưa đủ mẫu `rate` hoặc selector rỗng | `count_over_time`, raw sources, query range |

### Cẩn thận khi đo “độ mới” của recorded metric

```promql
time() - timestamp(
  job_route:http_requests:rate5m{job="checkout"}
)
```

Biểu thức này đo tuổi của **sample recorded còn được instant vector chọn**; nếu series đã stale hoặc không tồn tại, nó trả vector rỗng, không tự tạo một số rất lớn. Cần kết hợp expected inventory/`absent` cho metric bắt buộc.

Hơn nữa, sample recorded mới có timestamp gần hiện tại **không bảo đảm dữ liệu gốc mới** nếu `expr` cố ý dùng `offset` hoặc các hàm range vẫn đang tính từ samples lịch sử. Đánh giá nguồn cần xem thêm scrape health và raw metric freshness.

## 24. Dùng recording rules từ Grafana và alerting rules

### Grafana có được sử dụng recording metric như raw metric không?

Được, bởi output là những **time series thật trong TSDB**. Một Grafana panel có thể query:

```promql
job_route:http_requests:rate5m{job="checkout"}
```

và một panel khác:

```promql
job_route:http_error_ratio:rate5m{job="checkout",team="platform"}
```

Nhưng phải ghi rõ đơn vị:

| Recorded metric | Đơn vị | Panel thích hợp |
| --- | --- | --- |
| `job_route:http_requests:rate5m` | requests/s | Time series throughput |
| `job_route:http_errors:rate5m` | errors/s | Time series error throughput |
| `job_route:http_error_ratio:rate5m` | fraction (0–1) | Error ratio, hiển thị theo % |
| `job_route:http_latency_bucket:rate5m` | cumulative observations/s theo `le` | Nguồn cho quantile, SLO fraction |
| `job_route:http_latency_seconds:p95_5m` | seconds | Latency p95 |

### Không áp lại `rate` cho metric đã là rate

**Sai:**

```promql
rate(job_route:http_requests:rate5m[5m])
```

Recorded metric là **gauge-like float rate estimate** được ghi ở mỗi rule evaluation, không phải Counter raw. `rate` trên nó sẽ tính tốc độ thay đổi của một tốc độ (đơn vị không còn requests/s) và sai ngữ nghĩa nếu bạn muốn request throughput. Dùng trực tiếp recorded rate hoặc `avg_over_time(recorded_rate[W])` khi muốn làm mượt mức throughput với giả định phù hợp.

### Alert từ metric dẫn xuất

```yaml
groups:
  - name: checkout-error-ratio-alert
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioTooHigh
        expr: |
          job_route:http_error_ratio:rate5m{
            job="checkout"
          } > 0.05
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout có tỷ lệ lỗi trên 5%"
```

Đây là **một group thay thế để minh họa**, không nên nạp đồng thời với alert cùng tên trong lab mà không xem xét duplicates. `for: 5m` yêu cầu biểu thức tiếp tục đúng trong nhiều lần evaluation, **không** thay cửa sổ `rate[5m]` mà recording rule nguồn đã dùng.

### Không coi derived metric là nguồn sự thật duy nhất

Khi error ratio rỗng do numerator thiếu, alert trên recorded ratio có thể **không firing**. Cần có các checks:

```promql
up{job="checkout"} == 0
```

```promql
# Khi metric bắt buộc, UP target phải còn raw Counter.
(up{job="checkout"} == 1)
unless on (job, instance)
demo_http_requests_total{job="checkout"}
```

Với autoscaling hoặc target bị gỡ khỏi discovery, còn cần expected inventory để phát hiện target **không có `up`**. Với raw metrics chỉ phát sau sự kiện đầu, phải thiết kế metric initialization/data contract trước khi bật alert missing.

## 25. Mẫu thiết kế recording rule đáng dùng và các phản ví dụ

| Nhu cầu | Mẫu đúng | Phản ví dụ/rủi ro |
| --- | --- | --- |
| Tổng requests/s | `sum by(job,route)(rate(C[5m]))` | `rate(sum(C)[5m:])` dễ che resets |
| Error ratio | Tổng error rate / tổng request rate **cùng labels** | Chia hai vectors khác label `code`, kết quả rỗng |
| p95 classic histogram | `histogram_quantile(0.95,sum by(le,job,route)(rate(B[5m])))` | Bỏ `le`, mất boundaries |
| p95 từ recorded buckets | `histogram_quantile(0.95,job_route:http_latency_bucket:rate5m)` | Tính `rate` lần nữa trên recorded rate |
| Tổng tài nguyên theo service | Aggregate đúng `cluster,namespace,service` | Chỉ `sum by(service)` trộn clusters |
| Chuỗi dẫn xuất có owner | Rule `labels: team: platform` sau biểu thức đúng | Ghi đè `env` để che dữ liệu staging |
| Chống bùng nổ cardinality | Aggregate bỏ dimensions không cần | Ghi lại từng `request_id`/raw path |
| Pipeline dependency | Rates trước ratio trong cùng group | Ratio trước rates hoặc split groups không kiểm soát |
| Xử lý metric missing | Alerts scrape/presence độc lập | `or vector(0)` che telemetry outage |
| Xác minh rule | `promtool check rules` + `test rules` + API | Chỉ nhìn YAML và giả định nó chạy |

### Ba tiêu chí trước khi thêm một recording metric mới

**1. Người dùng nào tiêu thụ nó?** Dashboard/alert/query nào chạy nhiều lần; ghi sẵn có giảm query cost thật hay chỉ tạo series trùng?

**2. Hợp đồng dữ liệu là gì?** Metric name, units, labels, cửa sổ, mức aggregation và cách xử lý missing/zero/NaN được định nghĩa rõ chưa?

**3. Chi phí và vòng đời ra sao?** Bao nhiêu output series, mỗi group chạy bao lâu, retention có phù hợp, khi đổi schema có plan migration/rollback không?

Nếu chưa trả lời được ba câu hỏi, đôi khi **giữ một PromQL query trực tiếp** còn dễ bảo trì hơn tạo thêm recording rule.

## 26. Runbook: recording rule có mặt nhưng metric dẫn xuất sai hoặc mất

### Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `promtool check rules` báo lỗi | YAML sai cấu trúc, PromQL parse error, tên metric không hợp lệ | File/line trong output, cấu trúc `groups[].rules[]` |
| Group không xuất hiện trong API | File không match `rule_files`, sai mount, reload thất bại | `/api/v1/status/config`, `/api/v1/rules`, logs |
| Group tồn tại nhưng chưa có output | Mới khởi động, thiếu hai samples cho `rate`, selector rỗng | Raw metrics, `count_over_time`, time range |
| Group có output nhưng giá trị lệch | Sai đơn vị, aggregate sai nhãn, Counter reset | Chạy `expr` trực tiếp và so nguồn |
| Derived ratio rỗng, hai sources có dữ liệu | Matching labels lệch, rule-level label chỉ thêm một vế | Xem raw labels của từng recorded rate |
| Ratio bằng `NaN`/`Inf` | Denominator 0 hoặc dữ liệu lỗi | Đo raw numerator/denominator, missing vs zero |
| Output thiếu một route | Metric 5xx chưa khởi tạo, target stale hoặc route label đổi | Raw Counter theo route và code |
| p95 query rỗng hoặc `NaN` | Classic `le` bị bỏ, thiếu `+Inf`, histogram không có observations | Raw buckets, `sum by(le)`, count rate |
| Hai series output bị trùng danh tính | Rule labels ghi đè làm collapse nhãn, source duplicates | Kiểm tra labelset trước/sau `labels` |
| Rule phụ thuộc thấy dữ liệu chậm | Đặt khác group hoặc sai thứ tự trong group | Kiểm tra groups, evaluation interval, samples timestamps |
| Prometheus báo rule evaluation failed | Query execution error, limit exceeded, duplicate labelsets | `prometheus_rule_evaluation_failures_total`, API health |
| Missed group iterations tăng | Rule query nặng, tải TSDB cao, interval quá ngắn | Group duration vs interval, query/cardinality |
| Grafana thấy dữ liệu cũ | Recorded samples stale, reducer last non-null, step lớn | Instant query và `timestamp(recorded_metric)` |
| Sau sửa file chưa có thay đổi | Chưa reload/restart hoặc container mount sai | Mounted file, reload logs và rule API |
| Backfill tháng trước rỗng | Rule mới chỉ bắt đầu được đánh giá | Rule creation date, TSDB retention |
| Output có số nhưng không thuộc đúng cluster | `sum by` bỏ `cluster` hoặc rule dán nhãn sai | Kiểm tra raw series và aggregation scope |
| Quá nhiều series mới | Rule giữ dimensions `user_id`/path/instance không cần | `count(recorded_metric)` và `count by(...)` |
| Alert dựa trên ratio hết firing khi exporter mất | Input ratio mất, không phải ratio khỏe | `up`, raw metric presence, expected inventory |

### Bước 1 — Xác minh file và cấu hình được nạp

Đảm bảo `rule_files` trong cấu hình **đang hoạt động** trỏ đúng rule files **bên trong container**. Đừng chỉ kiểm tra file ở host. Trên Prometheus:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
```

Nếu group không có mặt, cần xem đường dẫn, glob, mount, log reload và trạng thái server trước khi truy vấn derived metric.

### Bước 2 — Xác minh lịch đánh giá

Kiểm tra `interval` của group, thời điểm rule vừa chạy, `health` và evaluation errors từ API/metrics. Nếu vừa khởi động, chờ đủ mẫu Counter và một lần group evaluation để có output. Không thay `rate[5m]` bằng `rate[1s]` chỉ nhằm nhìn thấy metric ngay: sampling quá ngắn có thể không có đủ mẫu hoặc tăng nhiễu.

### Bước 3 — Truy vấn biểu thức nguồn trực tiếp

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

So kết quả với:

```promql
job_route:http_requests:rate5m{job="checkout"}
```

Một độ lệch ngắn do **evaluation interval** là có thể xảy ra, nhưng nếu labels/units khác đáng kể, kiểm tra `expr`, `labels` và phạm vi selector. Đặt query tại cùng timestamp khi cần đối chiếu định lượng chính xác.

### Bước 4 — Nếu downstream rule sai, kiểm tra từng phụ thuộc

```promql
job_route:http_requests:rate5m{job="checkout"}
```

```promql
job_route:http_errors:rate5m{job="checkout"}
```

```promql
job_route:http_error_ratio:rate5m{job="checkout"}
```

Nếu hai nguồn rates có labels lệch nhau, vector matching mặc định có thể trả rỗng. Kiểm tra labelsets, group order và rule-level label overrides. Không tự sửa bằng `group_left` khi chưa chứng minh dữ liệu thật sự many-to-one.

### Bước 5 — Phân biệt lỗi nghiệp vụ với lỗi telemetry

```promql
up{job="checkout"}
```

```promql
demo_http_requests_total{job="checkout"}
```

```promql
count_over_time(demo_http_requests_total{job="checkout"}[5m])
```

`up=0` nghĩa là target active nhưng scrape lỗi; `up` rỗng có thể do target bị gỡ khỏi discovery; `up=1` nhưng Counter thiếu cần xem exporter/metric relabeling. Dữ liệu lịch sử trong `count_over_time` không chứng minh sample vẫn hiện hành.

### Bước 6 — Xem lỗi và tải rule engine

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

```promql
prometheus_rule_group_last_duration_seconds
```

Nếu query quá nặng, đánh giá cardinality, hợp đồng nhãn, cửa sổ, rule aggregation và việc chia nhóm độc lập. Tăng interval có thể giảm tải nhưng làm tăng độ trễ dữ liệu derived; điều chỉnh cần thống nhất yêu cầu Grafana/alerting.

### Bước 7 — Khôi phục có kiểm chứng

Khôi phục rule file/Prometheus config revision đã biết hoạt động; chạy `promtool check config`, `check rules`, `test rules`; reload/rollout theo chính sách; so raw và derived outputs; kiểm tra alert pending/firing và Grafana. Lưu một unit test mới mô phỏng chính lỗi đã gặp để tránh tái diễn.

## 27. Bài tập thực hành có đáp án gợi ý

### Bài 1 — Trường nào khai báo rule file?

Trong `prometheus.yml`, dùng `rule_files` hay `scrape_configs` để liệt kê các file recording rules?

**Đáp án:** dùng **`rule_files`**. `scrape_configs` quản lý việc scrape targets; một rule file có cấu trúc `groups[].rules[]` riêng.

### Bài 2 — YAML ghi được một rule

Tìm lỗi cấu trúc trong đoạn sau:

```yaml
record: job_route:http_requests:rate5m
expr: sum by (job, route) (rate(demo_http_requests_total[5m]))
```

**Đáp án:** đây chỉ là **một fragment của rule**. Để Prometheus nạp như rule file, cần bọc trong:

```yaml
groups:
  - name: checkout-http
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total[5m])
          )
```

và tham chiếu file qua `rule_files`.

### Bài 3 — Phân biệt `scrape_interval` và `evaluation_interval`

Exporter scrape mỗi 15 giây, recording group đánh giá mỗi 30 giây. Trong một phút có chính xác hai mẫu derived hay không?

**Đáp án:** **thường xấp xỉ hai lần đánh giá**, nhưng không đảm bảo có hai mẫu *cho mỗi series*: query có thể rỗng, đánh giá lỗi, group bị missed iteration hoặc chưa đủ raw samples. Scrape interval điều khiển đầu vào, group interval điều khiển evaluation.

### Bài 4 — Nhóm có `interval` riêng

`global.evaluation_interval=1m`, nhưng group khai báo `interval: 30s`. Group dùng chu kỳ nào?

**Đáp án:** dùng **30 giây**, vì group-level interval ghi đè mặc định toàn cục cho nhóm đó.

### Bài 5 — Thứ tự phụ thuộc

Một group có rule A tạo request rate, rule B tạo error rate và rule C tính ratio từ A/B. Nên đặt C trước hay sau hai rules còn lại?

**Đáp án:** **sau** A và B. Rules trong một group được đánh giá tuần tự; đặt nguồn trước tiêu thụ giúp cùng chu kỳ đọc dữ liệu được cập nhật.

### Bài 6 — Hai groups khác nhau

Group X tính request rate lúc mỗi 30 giây, group Y tính ratio từ request rate lúc mỗi 30 giây. Có đảm bảo Y đọc giá trị mới đúng cùng chu kỳ không?

**Đáp án:** **không**. Groups không có thứ tự phụ thuộc toàn cục; Y có thể đọc sample X của lần trước. Nếu cần thứ tự chặt, đưa các rules phụ thuộc vào cùng group.

### Bài 7 — Đầu ra một hay nhiều series?

`sum by(job,route)(rate(Counter[5m]))` trả 12 routes. Một recording rule ghi expression này tạo bao nhiêu time series nếu đủ dữ liệu?

**Đáp án:** **12 time series** — mỗi bộ nhãn job+route là một identity riêng. Một recording rule không mặc định chỉ tạo một series.

### Bài 8 — `labels` của rule có được dùng để gộp series không?

Một biểu thức có hai series chỉ khác `region`. Nếu đặt rule `labels: {region: all}` thì có biến thành một tổng duy nhất?

**Đáp án:** **không**. Rule-level labels thêm/ghi đè nhãn, không thực hiện aggregation; có thể gây collision/duplicate output identity. Muốn tổng phải viết `sum by(...)` với đúng labels cần giữ.

### Bài 9 — Tên metric sau recording rule

`expr` trả `{job="checkout",route="/checkout"} 30` và `record: job_route:http_requests:rate5m`. Metric mới được truy vấn bằng tên nào?

**Đáp án:** `job_route:http_requests:rate5m{job="checkout",route="/checkout"}` (cộng các labels được thêm từ rule-level nếu có). Tên metric gốc trong biểu thức không tự được giữ làm `__name__` đầu ra.

### Bài 10 — Đơn vị đầu ra

`sum by(job,route)(rate(http_requests_total[5m]))` có đơn vị requests hay requests/s?

**Đáp án:** **requests/giây**. `[5m]` là độ rộng cửa sổ tính tốc độ, không biến kết quả thành tổng số requests trong 5 phút.

### Bài 11 — Rate trước sum

Hai instances restart độc lập. Vì sao `sum by(service)(rate(http_requests_total[5m]))` tốt hơn một phép lấy rate trên tổng raw Counters?

**Đáp án:** `rate` trên từng series nhận diện resets độc lập; aggregate trước có thể che reset của instance A bằng mức tăng của instance B. Cú pháp range selector trực tiếp trên aggregate cũng không hợp lệ nếu thiếu subquery.

### Bài 12 — Missing numerator

Một service có `job_route:http_requests:rate5m=100` nhưng không có `job_route:http_errors:rate5m`. Rule `errors/requests` có ghi tỷ lệ lỗi 0 không?

**Đáp án:** không tự động. **Vector matching thiếu một vế** có thể làm ratio rỗng, khác với error rate có sample 0 thật. Cần khởi tạo series hoặc thiết kế chính sách xử lý missing với bằng chứng telemetry đầy đủ.

### Bài 13 — Rule cho p95 classic histogram

Viết đúng `sum by` cho recording rule bucket rate theo `job,route` mà vẫn cho `histogram_quantile` sử dụng.

**Đáp án:**

```promql
sum by (job, route, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

**`le` bắt buộc** để giữ upper bounds của classic histogram.

### Bài 14 — Không áp `rate` hai lần

Một dashboard viết `rate(job_route:http_requests:rate5m[5m])` để lấy throughput. Đúng không?

**Đáp án:** không đúng câu hỏi. `job_route:http_requests:rate5m` đã là **rate estimate**. Lấy `rate` lần nữa thay đổi đơn vị và semantics, còn gặp vấn đề Gauge không đơn điệu. Query trực tiếp recording metric hoặc dùng trung bình cửa sổ phù hợp.

### Bài 15 — Alert dùng recorded ratio

Ratio `job_route:http_error_ratio:rate5m` có `team="platform"`; alert `ratio > 0.05` cần có gì để thông báo đến người trực?

**Đáp án:** biểu thức firing, lịch evaluation và `for` nếu có, **Alertmanager được cấu hình**, receiver/routing hợp lệ, quyền gửi notification và test đường gửi. Recording rule **không tự gửi** alerts, và alert firing trong Prometheus chưa chắc notification đến nơi.

### Bài 16 — Unit test và syntax check

`promtool check rules` PASS. Có thể kết luận error ratio 10% của lab là chính xác chưa?

**Đáp án:** chưa. `check rules` chủ yếu kiểm tra cú pháp/cấu trúc. Cần `promtool test rules` với series và expected output, rồi so raw với recorded outputs trên Prometheus sau khi nạp.

### Bài 17 — Rule mới không có lịch sử

Hôm nay thêm recording rule p95 mới. Vì sao query khoảng 30 ngày trước không có dữ liệu của recording metric dù raw histogram còn trong TSDB?

**Đáp án:** recording rule không **tự backfill**. Nó chỉ ghi mẫu khi được đánh giá từ lúc rule hoạt động. Backfill lịch sử là quy trình riêng phải kiểm chứng, không có mặc định trong `rule_files`.

### Bài 18 — Recording rule bùng nổ cardinality

Raw metric có 20 instances, 12 routes, 4 methods, 6 status codes. Nếu ghi `rate(Counter[5m])` giữ tất cả labels, có thể sinh bao nhiêu series?

**Đáp án:** tối đa **20×12×4×6 = 5.760** derived series trong giả định mọi tổ hợp hiện diện; chưa tính labels khác. Cần xem nơi consumers thực sự cần dimensions nào và aggregate có kiểm soát.

### Bài 19 — Group evaluation quá chậm

`interval: 30s`, metric group duration gần 35s và missed iterations tăng. Nên xử lý thế nào?

**Đáp án:** xác minh query cost, số series, nhãn, aggregation và scheduling. Tối ưu/tránh duplicate queries, chia groups **không phụ thuộc** hoặc điều chỉnh interval theo yêu cầu độ mới. Không tăng interval mù quáng nếu dashboard/alert đòi dữ liệu mới 30s.

### Bài 20 — Lỗi relabeling và context

Một đội tính tổng requests từ prod và staging bằng `sum by(service)`, rồi đặt `labels: {env: production}`. Metric có đúng là traffic production không?

**Đáp án:** **không**. Đầu vào đã bị gộp sai phạm vi. Cần filter `env="production"` hoặc giữ `env` trong aggregation; rule-level labels chỉ thay nhãn output, không sửa logic dữ liệu.

## 28. Checklist hoàn thành và tài liệu tham khảo

### A. Kiểm tra cấu trúc YAML và quản trị

- [ ] `prometheus.yml` có `rule_files` trỏ đúng đường dẫn **bên trong container/host nơi Prometheus chạy**.
- [ ] Rule file bắt đầu bằng danh sách `groups` và mỗi group có `name`, `rules` phù hợp.
- [ ] Mỗi recording rule có `record` là **metric name hợp lệ** và `expr` là biểu thức PromQL phù hợp.
- [ ] `record` không bị dùng để ghi đè tên raw metric hoặc dùng tên không phản ánh đơn vị/cửa sổ.
- [ ] `interval` của group phù hợp yêu cầu freshness, scrape interval và chi phí evaluation.
- [ ] Các trường nâng cao như `limit`/`query_offset` chỉ được dùng sau khi xác nhận phiên bản server hỗ trợ và hiểu semantics.
- [ ] `labels` của rule chỉ thêm metadata có kiểm soát; không được dùng để che dữ liệu đã aggregate sai scope.
- [ ] File/group ownership, Git revision, quy trình review, reload và rollback được xác định rõ.

### B. Kiểm tra biểu thức và chuỗi dẫn xuất

- [ ] `expr` trả **instant vector** có bộ labels và số lượng series mong đợi.
- [ ] Đã xác định metric source là Gauge, Counter, classic bucket hay native histogram và chọn hàm PromQL đúng loại.
- [ ] Với Counter, `rate` được áp lên **từng raw series trước aggregation** để xử lý reset.
- [ ] Với classic histogram, giữ `le` trong recorded bucket rates; không thay kiểu dữ liệu thành “p95 chính xác tuyệt đối”.
- [ ] Tên recorded metric phản ánh đúng **đơn vị**: requests/s, fraction, bytes, seconds hay bucket rate.
- [ ] Chọn labels `job/route/cluster/namespace/service` theo đúng phạm vi nghiệp vụ, không trộn production/staging.
- [ ] Hiểu một rule có thể ghi **nhiều series**, mỗi series một metric name + labelset riêng.
- [ ] Không tạo labels động như `request_id`, `user_id`, raw URL hoặc trace ID lên recorded metrics.
- [ ] Không vô tình giữ toàn bộ cardinality nguồn trên nhiều windows/rule variants.
- [ ] Cặp recorded rates dùng để tính ratio có **matching keys tương thích**.
- [ ] Phân biệt **numerator missing**, giá trị **0**, denominator **0**, `NaN/Inf` và query execution error.
- [ ] Có quy tắc kiểm tra no-data/staleness/metric presence, không tự diễn giải vector rỗng là 0%.

### C. Kiểm tra lịch đánh giá và dependency

- [ ] Các recording rules phụ thuộc nhau được đặt **đúng thứ tự** trong cùng group khi cần cùng cycle.
- [ ] Không giả định các groups khác nhau đánh giá theo một thứ tự toàn cục.
- [ ] Không xây phụ thuộc vòng hoặc ghi metric dẫn xuất lên tên nguồn của chính nó.
- [ ] Đã xác định ảnh hưởng của `scrape_interval`, `evaluation_interval`, group `interval` và cửa sổ `rate[W]`.
- [ ] Hiểu recorded sample timestamp tương ứng evaluation; nguồn dữ liệu có thể chậm hoặc được query bằng `offset`.
- [ ] Không giả định rule mới được tạo sẽ tự **backfill** các giai đoạn lịch sử.
- [ ] Có kế hoạch khi đổi interval, metric name, labels hoặc phép aggregation để tránh đứt biểu đồ/alerts.

### D. Kiểm tra triển khai và hiệu năng

- [ ] Đã chạy `promtool check config` và `promtool check rules` trên đúng cấu hình/mounts.
- [ ] Có ít nhất một `promtool test rules` kiểm tra giá trị, labels, zero case và dependency quan trọng.
- [ ] Đã reload/rollout theo cơ chế an toàn và kiểm tra `/api/v1/rules`.
- [ ] Đã query recording metrics thật sau khi có đủ input samples và một evaluation cycle.
- [ ] Theo dõi `prometheus_rule_evaluation_failures_total`, missed iterations và group duration.
- [ ] Group duration có headroom so với interval; có cảnh báo khi tải/failed evaluations tăng.
- [ ] Số output series và chi phí TSDB, WAL, remote write, retention nằm trong ngân sách.
- [ ] Grafana hiển thị đơn vị/nhãn/cửa sổ chính xác; không áp `rate` lần nữa cho một recorded rate.
- [ ] Alerting rules từ metric dẫn xuất được test pending/firing **và** trạng thái missing telemetry.
- [ ] Alertmanager routing đã được kiểm tra nếu cần notifications; recording rules không tự gửi thông báo.
- [ ] Có runbook để xử lý file không nạp, missing series, label mismatch, query quá nặng và rollback.

### Tài liệu Prometheus chính thức

- **Recording rules và quy ước đặt tên:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Rule files, group fields và cấu hình:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Unit testing rules bằng promtool:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **PromQL querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL operators/vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus HTTP API, rules/status/config:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Metric and label naming:** https://prometheus.io/docs/practices/naming/
- **Instrumentation best practices, histograms/summaries:** https://prometheus.io/docs/practices/histograms/

**Đối chiếu phiên bản:** docs dạng `latest` có thể mô tả những trường hoặc hành vi mới hơn server bạn đang vận hành. Với từng phiên bản Prometheus/Prometheus Operator, phải xác minh trường group `limit`/`query_offset`, các hàm native histogram, labels của self-monitoring metrics và phương pháp reload tương ứng. Cú pháp hợp lệ trên một bản Prometheus không phải bảo đảm hành vi giống hệt trên mọi backend federated/remote-write.

**Kết luận:** recording rules là một cơ chế **đánh giá PromQL theo lịch và ghi kết quả như time series mới**, không phải chỉ một cách rút ngắn câu query. Cấu trúc `rule_files → groups → rules → record/expr/labels` quyết định cái gì được chạy, bao giờ chạy và dữ liệu được đặt tên/ghi nhãn ra sao. Đối với một pipeline đáng tin, cần thiết kế **thứ tự phụ thuộc**, chọn đúng phạm vi `rate → sum → ratio/quantile`, bảo toàn ý nghĩa labels/đơn vị, kiểm tra no-data và kiểm soát cardinality. Kết hợp `promtool check/test rules`, xác minh API và giám sát rule evaluation giúp Prometheus, Grafana và alerting sử dụng những **chuỗi dẫn xuất có thể giải thích và vận hành** thay vì những số liệu tổng hợp tưởng hợp lý nhưng đã mất bối cảnh.
