# Nguy cơ mất danh tính chuỗi khi bỏ nhãn và kiểm chứng bằng dữ liệu đối chứng

## 1. Vì sao việc bỏ một nhãn có thể làm sai dữ liệu?

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, relabeling giúp chuẩn hóa nhãn, chọn target, hạn chế cardinality và kiểm soát dữ liệu ghi vào TSDB hoặc gửi đến nơi lưu trữ từ xa. Các thao tác này được sử dụng xuyên suốt chuỗi công việc từ service discovery, scrape, truy vấn PromQL đến recording/alerting rules và dashboard Grafana.

Một thay đổi nhỏ như loại nhãn `method`, `queue`, `device`, `instance` hoặc `le` có thể làm hai chuỗi thời gian **vốn khác nhau trở thành có cùng danh tính**. Hậu quả nguy hiểm là Prometheus không thực hiện phép cộng các chuỗi chỉ vì chúng trùng nhãn. Tùy vị trí và tình huống xung đột, dữ liệu có thể bị loại, bị ghi đè về mặt diễn giải, gây lỗi ingest hoặc mất một phần mà không có cảnh báo trực tiếp.

Bài thuộc chương **Tái gán nhãn**, tập trung vào hai kỹ năng:

1. Xác định nhãn nào thực sự dùng để phân biệt các nguồn số đo và đánh giá một phép biến đổi nhãn có bảo toàn danh tính chuỗi hay không.
2. **Kiểm chứng bằng dữ liệu đối chứng**: giữ tập dữ liệu gốc làm mốc, chạy một nhánh cấu hình thử nghiệm, so sánh số series, tổng giá trị, nhãn còn lại và tín hiệu lỗi trước khi triển khai.

Sau bài này, người học có thể phân biệt tác động của `relabel_configs`, `metric_relabel_configs` và `write_relabel_configs`; nhận diện va chạm do `labeldrop`, `labelkeep` hoặc `replace`; thiết kế phép thử an toàn; và chọn PromQL aggregation khi mục tiêu thực sự là tổng hợp số liệu.

## 2. Danh tính chuỗi thời gian là gì?

Trong Prometheus, một **time series** được định danh bởi tên metric và toàn bộ tập cặp nhãn `key=value`. Với số đo thông thường, từng mẫu được ghi vào chuỗi đó theo thời gian:

```text
http_requests_total{job="checkout",instance="10.0.0.11:8080",method="GET",code="200"} 1200
http_requests_total{job="checkout",instance="10.0.0.11:8080",method="POST",code="200"} 450
```

Đây là **hai series khác nhau** dù có cùng tên metric, `job`, `instance` và `code`, bởi nhãn `method` khác nhau. Cả hai là những counter độc lập. Hai mẫu của cùng một series tại hai thời điểm khác nhau là chuyện bình thường; vấn đề xuất hiện khi **hai nguồn logic khác nhau bị biến đổi thành cùng tên metric và cùng bộ nhãn**.

Có thể mô tả danh tính bằng ký hiệu:

```text
Identity(s) = (__name__, labels)

Trước relabel:
  A = (http_requests_total, {job=checkout, instance=i1, method=GET})
  B = (http_requests_total, {job=checkout, instance=i1, method=POST})
  A != B

Sau khi loại method:
  F(A) = (http_requests_total, {job=checkout, instance=i1})
  F(B) = (http_requests_total, {job=checkout, instance=i1})
  F(A) = F(B)  <-- MẤT PHÂN BIỆT
```

**Điều kiện an toàn về danh tính** đối với tập series muốn giữ: nếu `A != B` trước biến đổi thì `F(A) != F(B)` sau biến đổi. Nói cách khác, phép biến đổi phải giữ khả năng phân biệt những series có ý nghĩa khác nhau. Đây là điều kiện *injective* (đơn ánh) trên **tập dữ liệu liên quan**, không phải thuộc tính tự động của `labeldrop`.

Một nhãn có thể dư thừa với metric này nhưng là nhãn quyết định danh tính với metric khác. Ví dụ `owner_team` có thể chỉ là metadata không cần thiết, nhưng `le` của classic histogram là một phần không thể bỏ khi lưu các bucket. Vì vậy **không kết luận một regex `labeldrop` an toàn chỉ vì nhìn thấy một vài metric không bị ảnh hưởng**.

## 3. Bỏ nhãn diễn ra ở tầng nào?

Relabeling sử dụng các quy tắc cùng dạng nhưng chạy ở những vị trí khác nhau:

| Vị trí cấu hình | Thời điểm | Đối tượng bị thay đổi | Rủi ro đặc trưng |
| --- | --- | --- | --- |
| `scrape_configs[].relabel_configs` | Sau discovery, **trước HTTP scrape** | Target và nhãn target | Bỏ nhãn phân biệt target, biến nhiều target thành cùng bộ nhãn; có thể gây dedup target, bỏ sót replica hoặc dữ liệu xung đột |
| `scrape_configs[].metric_relabel_configs` | Sau khi nhận/parse metric, **trước ingest TSDB** | Các mẫu metric được scrape | Bỏ nhãn phân biệt nhiều series của cùng một target, dẫn tới va chạm ngay trong một lần scrape |
| `remote_write[].write_relabel_configs` | Trước khi chuyển tiếp dữ liệu bằng remote write | Series/mẫu trên đường gửi từ xa | Dữ liệu TSDB cục bộ vẫn đúng nhưng bản gửi tới hệ thống xa có thể mất danh tính |
| `alert_relabel_configs` | Trước khi gửi alert tới Alertmanager | Tập nhãn alert | Có thể vô tình gộp hai alert đáng phân biệt hoặc cố ý loại nhãn replica cho cặp Prometheus HA |

**Phân biệt:** `metric_relabel_configs` không áp dụng lên một số series tự sinh bởi scraper như `up`. Vì vậy `up=1` chỉ nói lần scrape thành công theo đánh giá của scraper; nó **không chứng minh mọi series gốc còn nguyên sau relabeling**.

```mermaid
flowchart TD
    D[Service discovery<br/>ứng viên target] --> TR[relabel_configs<br/>chọn và đổi nhãn target]
    TR --> S[HTTP scrape từ target còn lại]
    S --> EX[Metric exposition<br/>các series gốc]
    EX --> MR[metric_relabel_configs<br/>đổi hoặc bỏ nhãn]
    MR --> TS[TSDB cục bộ]
    TS --> P[PromQL / recording rules<br/>Grafana]
    TS --> WR[write_relabel_configs]
    WR --> RW[Remote storage]
    TR -.->|mất danh tính target| X1[Trùng target / thiếu nguồn]
    MR -.->|mất danh tính metric| X2[Va chạm trước ingest]
    WR -.->|mất danh tính từ xa| X3[Va chạm phía receiver]
```

### 3.1. `labeldrop` và `labelkeep` xử lý **tên nhãn**

```yaml
# Loại tất cả nhãn có tên đúng bằng method:
metric_relabel_configs:
  - action: labeldrop
    regex: method
```

```yaml
# Chỉ giữ các nhãn có tên nằm trong danh sách:
metric_relabel_configs:
  - action: labelkeep
    regex: '__name__|job|instance|route|code'
```

Hai hành động trên so khớp **tên label**, không phải giá trị label. Regex relabeling thường được neo ở cả hai đầu; ví dụ `regex: method` khớp đúng tên `method`. Với `labelkeep`, tất cả nhãn ngoài danh sách bị loại; nếu thiếu một nhãn phân biệt, tác động có thể lan tới nhiều metric không dự kiến.

Trong Prometheus, `__name__` là nhãn đặc biệt thể hiện **tên metric**. Khi dùng `labelkeep` ở tầng metric, phải cân nhắc việc giữ `__name__`; một cấu hình làm mất tên metric có thể khiến mẫu không hợp lệ hoặc không còn biểu thị metric mong đợi. Đừng áp dụng `labelkeep` toàn cục nếu chưa lập danh sách các label thiết yếu cho từng họ metric.

### 3.2. `replace` cũng có thể gây va chạm

Rủi ro không giới hạn ở hành động xóa. Ví dụ gán toàn bộ giá trị `region` thành `global` hoặc chuẩn hóa những giá trị vốn có ý nghĩa khác nhau thành một giá trị chung cũng là phép ánh xạ nhiều-thành-một:

```yaml
metric_relabel_configs:
  - source_labels: [region]
    regex: .+
    target_label: region
    replacement: global
    action: replace
```

Nếu có hai series giống hệt nhau trừ `region="us-east"` và `region="eu-west"`, sau phép đổi cả hai cùng là `region="global"`. Đây là rủi ro tương đương `labeldrop`. Tương tự, `labelmap` có thể tạo xung đột khi nhiều tên nhãn khác nhau được ánh xạ vào cùng một tên.

## 4. Dữ liệu đối chứng số 1 — hai series trong **một target**

Giả sử một exporter trên `queue-exporter:9100` công bố số tác vụ đang đợi theo hàng đợi và worker:

```text
# HELP app_pending_jobs Number of jobs currently pending.
# TYPE app_pending_jobs gauge
app_pending_jobs{queue="high",worker="alpha"} 3
app_pending_jobs{queue="high",worker="beta"} 7
app_pending_jobs{queue="low",worker="alpha"} 2
```

Prometheus gắn thêm nhãn target `job="queue-exporter"`, `instance="queue-exporter:9100"`. Ở đầu vào có **3 series**, trong đó `worker` phân biệt hai series cùng `queue="high"`.

Nếu mục tiêu chỉ là vẽ **tổng** số tác vụ của hàng đợi ưu tiên cao, kết quả đúng là `3 + 7 = 10`. Nhưng cấu hình sau **không làm phép cộng**:

```yaml
scrape_configs:
  - job_name: queue-exporter
    static_configs:
      - targets: ['queue-exporter:9100']
    metric_relabel_configs:
      - action: labeldrop
        regex: worker
```

### 4.1. Bảng đối chứng trước và sau

| Series gốc | Giá trị | Nhãn còn lại sau khi bỏ `worker` | Nhận xét |
| --- | ---: | --- | --- |
| `app_pending_jobs{queue="high",worker="alpha"}` | 3 | `app_pending_jobs{queue="high"}` | Đụng danh tính với hàng dưới |
| `app_pending_jobs{queue="high",worker="beta"}` | 7 | `app_pending_jobs{queue="high"}` | Đụng danh tính với hàng trên |
| `app_pending_jobs{queue="low",worker="alpha"}` | 2 | `app_pending_jobs{queue="low"}` | Không đụng trong tập dữ liệu này |

Các nhãn `job` và `instance` được lược khỏi bảng cho dễ đọc; chúng **giống nhau** cho cả ba mẫu vì đến từ cùng một target. Sau relabel, hai hàng `high` có cùng **toàn bộ tập nhãn**. Vì thế một đầu ra `app_pending_jobs{queue="high"} 10` **không tự xuất hiện**.

Tùy ngữ cảnh, cách Prometheus xử lý va chạm và phiên bản, một mẫu có thể được giữ còn mẫu khác bị bỏ (có trường hợp **không phát cảnh báo rõ ràng**); trường hợp khác có thể xuất hiện lỗi duplicate timestamp hoặc out-of-order. Không được khẳng định “Prometheus tự cộng thành 10” hay “mọi va chạm chắc chắn làm `up=0`”.

### 4.2. Cách làm đúng nếu cần tổng hợp

Giữ nguyên series gốc, tính tổng ở tầng PromQL:

```promql
sum by (queue) (app_pending_jobs{job="queue-exporter"})
```

Từ dữ liệu ví dụ, kết quả:

```text
{queue="high"} 10
{queue="low"}   2
```

Ở tầng này, `sum by` thực sự thực hiện phép cộng, có thể giữ các series gốc để điều tra từng worker và tạo dữ liệu tổng hợp qua recording rules nếu truy vấn được dùng thường xuyên. Khác biệt cốt lõi: **xóa nhãn là thay danh tính; tổng hợp là phép toán trên giá trị**.

## 5. Dữ liệu đối chứng số 2 — mất nhãn phân biệt **target**

Xét hai instance của dịch vụ `checkout`:

```text
http_requests_total{job="checkout",instance="10.0.0.11:8080",code="200"} 10000
http_requests_total{job="checkout",instance="10.0.0.12:8080",code="200"} 1200
```

Mỗi instance có counter riêng. Có thể xảy ra lỗi khi target relabeling cố ý gán mọi `instance` về cùng một giá trị:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ['10.0.0.11:8080', '10.0.0.12:8080']
    relabel_configs:
      - target_label: instance
        replacement: checkout
```

Hai địa chỉ `__address__` vẫn khác nhau, nhưng nhãn định danh cuối cùng có thể đều là `{job="checkout",instance="checkout"}`. Trong cùng scrape pool, Prometheus có thể gộp/deduplicate những target có tập nhãn hoàn toàn giống nhau, khiến một nguồn không được thu thập. Trong những kiểu cấu hình khác (ví dụ nhiều job dẫn đến series trùng nhãn), các nguồn độc lập có thể tranh ghi một series ở TSDB và gây lỗi timestamp hoặc đồ thị biến động bất thường.

Không nên dùng `instance` là tên dịch vụ chung cho nhiều tiến trình nếu điều đó làm mất danh tính target. Dùng:

```text
job=checkout, service=checkout, instance=10.0.0.11:8080
job=checkout, service=checkout, instance=10.0.0.12:8080
```

Rồi tổng hợp bằng:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Với **counter**, cần áp dụng `rate()` trước rồi `sum()` để nhận diện counter reset của từng series trước khi cộng tốc độ. Mất nhãn `instance` ngay tại ingest khiến việc phục hồi dữ liệu của từng tiến trình về sau không khả thi.

**Chi tiết dễ bỏ sót:** nếu chỉ `labeldrop` nhãn `instance` trong `relabel_configs` mà không gán lại, Prometheus thường tự đặt nhãn `instance` bằng giá trị `__address__` sau relabeling. Do đó, để phân tích rủi ro phải xem **nhãn active target cuối cùng**, không suy đoán rằng một dòng `labeldrop` luôn xóa được danh tính target.

## 6. Dữ liệu đối chứng số 3 — histogram, quantile và nhãn chức năng

Một số nhãn không chỉ dùng để phân biệt nguồn, mà còn gắn với **ngữ nghĩa của kiểu metric**.

Classic histogram xuất nhiều series bucket khác nhau bởi `le`:

```text
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 120
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 340
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 400
```

Nếu dùng:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

Ba bucket của cùng metric bị biến thành cùng nhãn `{route="/orders"}`. Dữ liệu không thể còn biểu diễn phân bố độ trễ; hàm `histogram_quantile()` dành cho classic histogram cần nhãn `le` khi tổng hợp bucket. Cấu hình bỏ `le` không phải kỹ thuật giảm chi phí histogram hợp lệ.

Tương tự, Summary có thể xuất các series phân vị được phân biệt bởi `quantile`. Loại `quantile` có thể làm các phân vị khác nhau trùng nhãn. Với một số metric, `device`, `mountpoint`, `cpu`, `mode` hoặc `status` là nhãn thiết yếu để phân biệt các số đo. Phân loại nhãn dựa vào **nghĩa của metric thực tế**, không chỉ dựa vào độ dài tên nhãn.

Nếu lo số bucket quá lớn, cân nhắc thiết kế bucket lúc instrument, giới hạn những metric thực sự cần thu thập hoặc tính recording rule tổng hợp đúng. Không xóa bừa nhãn cấu trúc và kỳ vọng TSDB sửa lại phân bố.

## 7. Kiểm chứng bằng dữ liệu đối chứng: cấu hình thí nghiệm

Giả sử bạn có exporter thử nghiệm đang trả đúng ba series `app_pending_jobs` như phần 4. Để kiểm chứng trong **môi trường lab**, hãy chạy **hai scrape job tạm thời** vào cùng endpoint, với `job_name` khác nhau để các series đối chứng không xung đột chỉ vì cùng target:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  # Nhóm đối chứng: giữ nguyên label worker của app_pending_jobs.
  - job_name: queue-control
    static_configs:
      - targets: ['queue-exporter:9100']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: app_pending_jobs
        action: keep

  # Nhóm thử nghiệm: cùng exporter, cùng metric, nhưng bỏ worker.
  - job_name: queue-candidate
    static_configs:
      - targets: ['queue-exporter:9100']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: app_pending_jobs
        action: keep
      - action: labeldrop
        regex: worker
```

Trong cả hai job, rule `keep` đầu tiên chỉ giữ metric `app_pending_jobs`, giúp giới hạn phạm vi thí nghiệm. Các metric trạng thái scrape do Prometheus tự tạo, như `up`, vẫn có thể xuất hiện. Hai job tạo **hai scrape độc lập**; không nên nhân đôi tải trên exporter production chỉ để thử relabeling. Hãy dùng exporter lab hoặc môi trường staging, và bỏ cấu hình thử nghiệm sau khi hoàn tất.

### 7.1. Xác minh nguồn dữ liệu đầu vào

Kiểm tra trực tiếp từ môi trường mạng nơi Prometheus chạy:

```bash
curl -fsS http://queue-exporter:9100/metrics
```

Xác nhận exporter **thực sự trả** các series theo `queue` và `worker`. Để có đối chứng số học đơn giản, dùng dữ liệu cố định như `3`, `7`, `2` trong lab. Nếu exporter thay đổi giá trị liên tục, so sánh theo cùng khoảng thời gian và xem kết quả như phép đối chiếu xu hướng; tránh so giá trị tức thời tại hai thời điểm khác nhau rồi quy mọi chênh lệch cho relabeling.

### 7.2. Kiểm tra cú pháp, nạp cấu hình và trạng thái target

```bash
promtool check config prometheus.yml
```

Sau khi cấu hình hợp lệ, reload theo cơ chế đã bật (ví dụ gửi SIGHUP, hoặc POST `/-/reload` khi Prometheus có `--web.enable-lifecycle`). Vào **Status → Configuration** và **Status → Targets** để xác minh cả `queue-control` và `queue-candidate` đang active, scrape thành công.

**Giới hạn của `promtool check config`:** kiểm tra cú pháp/cấu hình không phải là bằng chứng đảm bảo các series trong tương lai vẫn duy nhất; `labeldrop` có thể hợp lệ về YAML nhưng sai về ngữ nghĩa. Cần thực hiện so sánh dữ liệu sau khi scrape.

### 7.3. Truy vấn nhóm đối chứng và nhóm thử nghiệm

Với series của ví dụ, truy vấn **số series theo hàng đợi**:

```promql
count by (queue) (app_pending_jobs{job="queue-control"})
```

```promql
count by (queue) (app_pending_jobs{job="queue-candidate"})
```

Đo **tổng giá trị theo hàng đợi**:

```promql
sum by (queue) (app_pending_jobs{job="queue-control"})
```

```promql
sum by (queue) (app_pending_jobs{job="queue-candidate"})
```

Và xem tập series cụ thể:

```promql
app_pending_jobs{job=~"queue-control|queue-candidate"}
```

Với data gốc cố định, kết quả kỳ vọng của **đối chứng**:

| Phép đo | `queue="high"` | `queue="low"` |
| --- | ---: | ---: |
| Số series nhóm đối chứng | **2** | **1** |
| Tổng giá trị nhóm đối chứng | **10** | **2** |
| Số series đầu ra ứng viên nếu bỏ `worker` | **Tối đa 1 danh tính còn lại** | **1** |
| Tổng đúng về nghiệp vụ sau phép tổng hợp có chủ đích | **10** | **2** |

Với `queue="high"`, ứng viên **không thể biểu diễn hai worker khác nhau dưới cùng một danh tính**. Tùy phiên bản và tình huống ingest, truy vấn ứng viên có thể chỉ thấy một giá trị từ các mẫu gốc, không nhất thiết 10; một số trường hợp có log/metric báo lỗi, một số trường hợp không. Đây là **kết quả không đạt** dù cấu hình hợp lệ và target có thể vẫn `UP`.

### 7.4. Đọc mẫu **trước → biến đổi → sau** để chứng minh va chạm

Một bảng đối chứng tường minh giúp người review thấy ngay nguyên nhân, thay vì chỉ nhìn biểu đồ:

| Thứ tự | Tên metric | Tập nhãn gốc rút gọn | Giá trị | Tập nhãn sau `labeldrop` | Va chạm? |
| ---: | --- | --- | ---: | --- | --- |
| 1 | `app_pending_jobs` | `queue=high,worker=alpha` | 3 | `queue=high` | Có, với dòng 2 |
| 2 | `app_pending_jobs` | `queue=high,worker=beta` | 7 | `queue=high` | Có, với dòng 1 |
| 3 | `app_pending_jobs` | `queue=low,worker=alpha` | 2 | `queue=low` | Không, trong tập ví dụ |

Để có bằng chứng chắc chắn, không chỉ kiểm tra số series đã ghi mà còn liệt kê **tất cả cặp nhãn đầu vào**. Hai mẫu có cùng identity sau biến đổi là một chứng minh trực tiếp rằng cấu hình làm mất danh tính, kể cả khi Prometheus không báo lỗi ingest.

## 8. Dấu hiệu quan sát và giới hạn của từng phép kiểm tra

| Tín hiệu | Bạn biết được gì? | Không thể kết luận điều gì? |
| --- | --- | --- |
| Body HTTP `/metrics` | Dữ liệu gốc exporter đang công bố | Không khẳng định TSDB đã lưu tất cả series sau relabeling |
| `up=1` | Target có lần scrape gần nhất thành công | Không bảo đảm cấu hình giữ nguyên mọi chuỗi metric |
| `scrape_samples_scraped` | Số mẫu lấy được trong scrape | Không xác nhận danh tính vẫn duy nhất sau biến đổi |
| `scrape_samples_post_metric_relabeling` | Số mẫu sau metric relabeling | Không nhất thiết phản ánh mọi va chạm do nhiều mẫu chuyển thành cùng identity |
| `count by (...)` trên nhóm đối chứng | Số series hiện có theo chiều cần kiểm chứng | Không cho biết series gốc đã bị bỏ nếu không giữ đối chứng |
| `sum by (...)` trên nhóm đối chứng | Tổng số học đúng từ các series còn phân biệt | Không phải bằng chứng rằng nhóm ứng viên còn đủ nguồn |
| Log và các counter ingest error | Một số lỗi duplicate/out-of-order | **Không có lỗi không chứng minh không có va chạm** |

Khi nghi ngờ xung đột timestamp, có thể kiểm tra các counter do Prometheus công bố (tên và mức độ hỗ trợ cần xác minh theo phiên bản triển khai):

```promql
increase(prometheus_target_scrapes_sample_duplicate_timestamp_total[15m])
```

```promql
increase(prometheus_target_scrapes_sample_out_of_order_total[15m])
```

Nếu metric không có trong phiên bản đang dùng, hãy tra tài liệu/metric nội bộ phù hợp. Nếu kết quả bằng 0, vẫn cần kiểm tra bảng ánh xạ nhãn trước/sau, bởi có những **va chạm bị xử lý im lặng**, nhất là khi hai series từ **cùng một scrape** bị metric relabeling làm trùng danh tính.

### 8.1. Trường hợp nhãn giá trị quá rộng

Một regex vô tình phủ quá nhiều nhãn:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: '.*id.*'
```

Có thể loại `request_id` vốn không nên dùng làm label metric, nhưng cũng có thể loại `device_id`, `tenant_id` hoặc những nhãn mà exporter dùng để phân biệt series. **Một tên nhãn có cardinality cao không tự động chứng minh nhãn đó vô dụng**. Cần tìm hiểu thiết kế metric và quyết định giữ/drop metric, điều chỉnh instrumentation hoặc tính toán tổng hợp theo ngữ nghĩa.

### 8.2. Trường hợp bỏ nhãn ở remote write

Giả sử TSDB cục bộ giữ hai series:

```text
queue_depth{cluster="prod-a",queue="critical"} 3
queue_depth{cluster="prod-b",queue="critical"} 7
```

Nếu `remote_write.write_relabel_configs` bỏ `cluster`, dữ liệu gửi đi có thể trùng identity `queue_depth{queue="critical"}` trên receiver. Dashboard truy vấn cục bộ vẫn bình thường, còn hệ thống từ xa có thể thiếu mẫu hoặc phát sinh lỗi. Việc sửa `metric_relabel_configs` không giải quyết một lỗi chỉ xuất hiện **sau** TSDB; phải nhìn đúng tầng nơi nhãn bị thay đổi.

Đối với các nguồn Prometheus HA, cơ chế deduplication và nhãn replica phải được thiết kế theo yêu cầu của backend lưu trữ. Không xóa nhãn replica một cách tùy tiện chỉ vì muốn “gộp” dữ liệu từ nhiều Prometheus.

## 9. Quy trình an toàn trước khi bỏ nhãn trong sản xuất

1. **Chốt mục tiêu:** cần giảm số series, ẩn một nhãn khỏi dashboard, chuẩn hóa label hay tính tổng? Nếu mục tiêu là tổng hợp giá trị, ưu tiên PromQL/recording rule.
2. **Liệt kê các metric bị ảnh hưởng:** xác định regex chạm tới tên nhãn nào và những họ metric nào có nhãn đó. Kiểm tra cả counter, gauge, classic/native histogram và Summary.
3. **Xác định khóa nhận diện gốc:** với từng họ metric, viết ra các nhãn thật sự phân biệt series. Đặc biệt lưu ý `instance`, `pod`, `cpu`, `device`, `method`, `code`, `le`, `quantile`.
4. **Xây bảng ánh xạ trước/sau:** lấy mẫu dữ liệu thật có đủ tổ hợp nhãn; đánh dấu mọi cặp series khác nhau chuyển thành cùng identity. Mục tiêu kiểm tra là **không có cặp va chạm** trong phạm vi series cần giữ.
5. **Tạo đối chứng độc lập:** dùng môi trường thử nghiệm hoặc scrape job riêng có `job` khác để giữ bản gốc; thử cấu hình ứng viên trên đúng dữ liệu/endpoint tương ứng.
6. **So sánh PromQL và trạng thái ingest:** kiểm tra số series, tổng giá trị, nhãn còn lại, lỗi duplicate/out-of-order, `up` và số mẫu. So sánh trước/sau trên cùng cửa sổ thời gian.
7. **Thẩm định tác động downstream:** xem recording rules, alerting rules, dashboard Grafana và remote write có đang lọc hoặc nhóm theo nhãn sắp bỏ không. Một biểu thức có thể trở nên rỗng hoặc đổi ngữ nghĩa dù scrape không lỗi.
8. **Triển khai có kiểm soát:** kiểm tra với `promtool check config`, reload cấu hình, theo dõi lỗi và kết quả, giữ phương án rollback. Tránh thay đổi tất cả job cùng lúc nếu chưa kiểm chứng.

**Chú ý về lịch sử:** sau khi đổi nhãn của một series, Prometheus có thể coi kết quả là **một series khác**. Series cũ còn trong TSDB đến khi hết retention; truy vấn một khoảng thời gian bắc qua thời điểm thay đổi có thể hiển thị series cũ và mới hoặc khoảng trống dữ liệu. Một phép đổi nhãn làm mất uniqueness nguy hiểm hơn vì có thể đánh mất thông tin nguồn không thể khôi phục bằng PromQL.

## 10. Ba lựa chọn thay thế khi mục tiêu là giảm chi phí

### 10.1. Tổng hợp bằng PromQL và recording rules

Nếu muốn giảm chi phí tính truy vấn lặp lại và có metric tổng theo hàng đợi, giữ series chi tiết, sau đó tạo recording rule:

```yaml
groups:
  - name: queue-aggregation
    interval: 30s
    rules:
      - record: app_pending_jobs:sum_by_queue
        expr: sum by (queue) (app_pending_jobs{job="queue-exporter"})
```

Rule tạo **series tổng hợp mới** với giá trị tính toán có ý nghĩa. Tuy nhiên, recording rule không tự xóa dữ liệu chi tiết và có thể tạo thêm chi phí lưu trữ. Muốn tiết kiệm tài nguyên phải đo và thiết kế pipeline phù hợp, không xem recording rule là phép nén TSDB miễn phí.

Đối với counter:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Quy tắc **`rate()` trước `sum()`** giúp nhận diện reset của từng counter trước khi tính tổng tốc độ.

### 10.2. Bỏ **cả metric/series** khi thật sự không cần

Nếu một nhóm metric debug không phục vụ vận hành, có thể dùng `drop` với `__name__` để loại toàn bộ series tương ứng:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
```

`drop` loại các mẫu khớp khỏi ingest, khác với `labeldrop` chỉ loại nhãn nhưng vẫn cố lưu các mẫu. Dù vậy exporter vẫn tạo và trả body; muốn giảm tải exporter, tốt hơn nên điều chỉnh instrumentation/collector ở nguồn.

### 10.3. Chỉ bỏ metadata thật sự dư thừa

Một nhãn có thể bỏ an toàn nếu đối chiếu đã chứng minh nó **không phân biệt bất kỳ hai series cần giữ nào**, không mang ngữ nghĩa thiết yếu, và không có rule/dashboard/downstream cần dùng nhãn đó. Ví dụ một label `display_group` có cùng giá trị cho mọi series liên quan, trong khi `job` và `instance` đã phân biệt các nguồn và không có pipeline nào cần `display_group`, có thể là ứng viên hợp lý. Tuy nhiên, tính an toàn đó phải được chứng minh trên toàn bộ các series chịu tác động, không suy từ một sample duy nhất.

## 11. Bài thực hành: xác định va chạm và lập đối chứng

Một exporter trong lab công bố:

```text
disk_io_ops_total{device="sda",direction="read"} 500
disk_io_ops_total{device="sda",direction="write"} 200
disk_io_ops_total{device="sdb",direction="read"} 900
disk_io_ops_total{device="sdb",direction="write"} 100
```

Giả sử cùng target, cùng `job` và `instance`. Kỹ sư định xóa nhãn `direction` để “giảm cardinality”, áp dụng cho metric này:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: disk_io_ops_total
    action: keep
  - action: labeldrop
    regex: direction
```

**Câu hỏi:**

1. Có bao nhiêu series trước khi bỏ nhãn? Còn bao nhiêu **danh tính khác nhau** sau phép biến đổi?
2. Những cặp nào va chạm?
3. Giá trị đúng nếu muốn xem **tổng đọc + ghi theo từng thiết bị** là bao nhiêu?
4. Tại sao việc Prometheus có thể vẫn `up=1` không chứng minh dữ liệu được giữ đủ?
5. Hãy đề xuất một truy vấn đối chứng và một giải pháp đúng.

### 11.1. Lời giải và dữ liệu đối chứng

| Series gốc | Giá trị | Series sau khi bỏ `direction` |
| --- | ---: | --- |
| `disk_io_ops_total{device="sda",direction="read"}` | 500 | `disk_io_ops_total{device="sda"}` |
| `disk_io_ops_total{device="sda",direction="write"}` | 200 | `disk_io_ops_total{device="sda"}` |
| `disk_io_ops_total{device="sdb",direction="read"}` | 900 | `disk_io_ops_total{device="sdb"}` |
| `disk_io_ops_total{device="sdb",direction="write"}` | 100 | `disk_io_ops_total{device="sdb"}` |

**Trước biến đổi:** 4 series. **Sau biến đổi:** chỉ còn 2 danh tính: mỗi `device` có một danh tính, trong khi cả hai hướng `read`/`write` cùng muốn ghi vào đó. Cặp `sda/read` và `sda/write` va chạm; cặp `sdb/read` và `sdb/write` cũng va chạm.

Với counter, giá trị cộng dồn nếu thực sự muốn tính **tổng từ thời điểm khởi động** theo từng thiết bị là `sda=700` và `sdb=1000` **ở đúng thời điểm snapshot trong đề**. Khi cần **tốc độ I/O mỗi giây**, dùng:

```promql
sum by (device) (
  rate(disk_io_ops_total[5m])
)
```

Truy vấn trực tiếp trên dữ liệu gốc để đối chứng số series:

```promql
count by (device) (disk_io_ops_total)
```

Kết quả đối chứng mong đợi là `2` series trên mỗi device trước khi đổi. Khi dùng cấu hình ứng viên trên job thử nghiệm có tên riêng, nếu chỉ thấy một series theo device, ta có chứng cứ mất nhãn phân biệt. `up` phản ánh trạng thái scrape của target, không xác nhận tổng số mẫu còn phân biệt được sau relabeling.

**Đáp án thiết kế:** giữ `direction` ở metric gốc; dùng `sum by (device) (rate(...))` hoặc recording rule được thiết kế có chủ đích. Nếu không cần quan sát một hướng nào đó, có thể loại cả series theo `direction` bằng hành động `drop`, sau khi xác nhận yêu cầu nghiệp vụ, thay vì xóa nhãn rồi làm các series trùng nhau.

## 12. Checklist kiểm chứng cuối cùng

| Câu hỏi xác minh | Dấu hiệu đạt |
| --- | --- |
| Đã xác định phạm vi relabel? | Biết rule chạy **trước scrape**, **trước ingest**, hay **trước remote write** |
| Đã xác định nhãn mang danh tính? | Có danh sách nhãn thiết yếu theo từng họ metric bị ảnh hưởng |
| Có dữ liệu đối chứng trước/sau? | Có bảng ánh xạ cụ thể và truy vấn so sánh số series/giá trị |
| Có cặp series khác nhau sau biến đổi thành cùng identity? | **Không** đối với tập series cần lưu; nếu có phải sửa thiết kế |
| Đã kiểm tra chức năng histogram/Summary/counter? | Các nhãn như `le`, `quantile` và nhãn phân biệt counter còn đúng |
| Đã kiểm tra phát sinh lỗi và mất mẫu im lặng? | Đối chiếu data gốc, TSDB, `up`, số mẫu, log/ingest counters; không dựa riêng một chỉ số |
| Đã kiểm tra dashboard/rules/remote write? | Bộ lọc, phép tổng hợp và alert còn giữ đúng ý nghĩa |
| Đã có phương án quay lại? | Có cấu hình cũ, kiểm tra `promtool` và kế hoạch reload/rollback |

## 13. Kết luận

**Xóa nhãn không phải tổng hợp.** Một thay đổi `labeldrop` hoặc `labelkeep` có thể biến hai series khác nhau thành cùng một identity. Ở target relabeling, hậu quả có thể là mất target hoặc xung đột nguồn; ở metric relabeling, hậu quả có thể là bỏ mẫu im lặng hoặc lỗi ingest; ở remote write, vấn đề có thể chỉ xuất hiện ở backend từ xa.

Muốn bảo vệ tính đúng của metric, hãy kiểm chứng trên **dữ liệu gốc có danh tính rõ ràng**, mô phỏng **nhãn sau biến đổi**, phát hiện mọi phép ánh xạ nhiều-thành-một, rồi so sánh **control/candidate** bằng PromQL. Khi cần một con số tổng, hãy dùng phép tổng hợp có ý nghĩa và giữ khả năng truy vết về các series gốc.

### Tài liệu tham khảo

- [Prometheus — Configuration: Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): hành động `labeldrop`, `labelkeep`, `replace` và yêu cầu duy trì tính duy nhất của nhãn.
- [Prometheus — Metric relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#metric_relabel_configs): thời điểm áp dụng trước ingest và ngoại lệ đối với metric tự sinh như `up`.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `count`, phép nhóm `by`/`without`.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()` và xử lý counter reset.
- [PromLabs — Understanding Duplicate Samples and Out-of-order Timestamp Errors in Prometheus](https://promlabs.com/blog/2022/12/15/understanding-duplicate-samples-and-out-of-order-timestamp-errors-in-prometheus/): ví dụ va chạm giữa series và trường hợp metric relabeling gây bỏ mẫu im lặng.
